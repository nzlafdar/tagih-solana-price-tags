import os
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tagih.core import (CoinGecko, is_solana_address, make_quote,
                        validate_cg_base, validate_rpc_url)
from tagih.server import render

RECIPIENT = "11111111111111111111111111111111"  # System Program, valid base58 shape
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


class FakeCG:
    def fiat_price(self, coin_id, currency):
        return {"solana": 2_000_000.0, "usd-coin": 16_000.0}[coin_id]

    def fiat_per_usd(self, currency):
        return 16_000.0

    def onchain_token_price_usd(self, mint):
        return 0.5

    def largest_pool_reserve_usd(self, mint):
        return 1_000.0  # small pool on purpose


class TestQuote(unittest.TestCase):
    def test_sample_quote_math_and_label(self):
        q = make_quote(50_000, "idr", "SOL", RECIPIENT, sample=True, now=1000)
        self.assertEqual(q.source, "sample")
        self.assertAlmostEqual(q.token_amount, 0.05)
        self.assertTrue(any("SAMPLE" in w for w in q.warnings))
        self.assertEqual(q.expires_at, 1060)

    def test_buffer_disclosed_in_math(self):
        q = make_quote(50_000, "idr", "SOL", RECIPIENT, buffer_pct=2, sample=True)
        self.assertAlmostEqual(q.token_amount, 0.051)

    def test_solana_pay_url_native_vs_spl(self):
        sol = make_quote(50_000, "idr", "SOL", RECIPIENT, sample=True)
        self.assertNotIn("spl-token", sol.solana_pay_url())
        usdc = make_quote(32_000, "idr", "USDC", RECIPIENT, sample=True)
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(usdc.solana_pay_url()).query)
        self.assertEqual(qs["spl-token"], [USDC])
        self.assertEqual(qs["amount"], ["2"])

    def test_live_preset_and_liquidity_warning(self):
        # 32,000,000 IDR = $2,000 at fake rate > 1% of $1,000 pool -> warning
        q = make_quote(32_000_000, "idr", "USDC", RECIPIENT, cg=FakeCG())
        self.assertEqual(q.source, "coingecko")
        self.assertTrue(any("largest pool reserve" in w for w in q.warnings))

    def test_custom_mint_via_onchain_price(self):
        q = make_quote(8_000, "idr", USDC, RECIPIENT, cg=FakeCG())
        self.assertAlmostEqual(q.price_fiat, 8_000.0)  # $0.5 * 16,000 IDR/USD
        self.assertAlmostEqual(q.token_amount, 1.0)

    def test_live_failure_falls_back_labeled(self):
        class Boom(FakeCG):
            def fiat_price(self, coin_id, currency):
                raise RuntimeError("429")
        q = make_quote(50_000, "idr", "SOL", RECIPIENT, cg=Boom())
        self.assertEqual(q.source, "sample")
        self.assertTrue(any("SAMPLE DATA" in w for w in q.warnings))

    def test_validation(self):
        for bad in [dict(amount_fiat=-1), dict(currency="xxx"),
                    dict(recipient="not an address!"), dict(buffer_pct=99)]:
            kw = dict(amount_fiat=1000, currency="idr", token="SOL",
                      recipient=RECIPIENT, sample=True)
            kw.update(bad)
            with self.assertRaises(ValueError):
                make_quote(**kw)
        self.assertTrue(is_solana_address(RECIPIENT))
        self.assertFalse(is_solana_address("0OIl" * 10))


class TestHosts(unittest.TestCase):
    def test_cg_host_allowlist_and_header_pairing(self):
        self.assertEqual(validate_cg_base("https://pro-api.coingecko.com/api/v3")[1],
                         "x-cg-pro-api-key")
        for bad in ["https://evil.example/api/v3", "http://api.coingecko.com/api/v3",
                    "https://api.coingecko.com/other"]:
            with self.assertRaises(ValueError):
                validate_cg_base(bad)
        with self.assertRaises(ValueError):
            CoinGecko(base="https://api.coingecko.com/api/v3",
                      header="x-cg-pro-api-key", api_key="")

    def test_rpc_host_allowlist(self):
        validate_rpc_url("https://api.mainnet-beta.solana.com")
        with self.assertRaises(ValueError):
            validate_rpc_url("https://evil.example")


class TestWeb(unittest.TestCase):
    def test_render_sample_escapes_and_labels(self):
        page = render({"amount": ["50000"], "currency": ["idr"], "token": ["SOL"],
                       "recipient": [RECIPIENT], "buffer": ["0"]}, sample=True)
        self.assertIn("SAMPLE DATA", page)
        self.assertIn("0.05", page)
        self.assertIn("Data by CoinGecko", page)
        page2 = render({"amount": ["1"], "recipient": ["<script>"]}, sample=True)
        self.assertNotIn("<script>", page2)


if __name__ == "__main__":
    unittest.main()
