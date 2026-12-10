"""Tagih core: quote a fiat price tag in a Solana token.

Read-only by design. Tagih never holds keys, never signs, and never sends a
transaction. It produces a Solana Pay transfer-request URL that the customer's
own wallet opens and approves.
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

BASE58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")
CURRENCIES = {"idr", "usd", "eur", "gbp", "cad", "aud", "myr", "ngn", "php"}
CG_HOSTS = {"api.coingecko.com": "x-cg-demo-api-key",
            "pro-api.coingecko.com": "x-cg-pro-api-key"}
RPC_HOSTS = {"api.mainnet-beta.solana.com", "api.devnet.solana.com"}

# symbol -> (CoinGecko coin id or None, mint or None for native SOL)
PRESETS = {
    "SOL": ("solana", None),
    "USDC": ("usd-coin", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"),
    "USDT": ("tether", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"),
}
WSOL = "So11111111111111111111111111111111111111112"
QUOTE_TTL_SECONDS = 60


def fmt_num(x: float) -> str:
    return f"{x:,.6f}".rstrip("0").rstrip(".")


def is_solana_address(s: str) -> bool:
    return isinstance(s, str) and 32 <= len(s) <= 44 and all(c in BASE58 for c in s)


def validate_cg_base(url: str) -> tuple[str, str]:
    """Return (base, expected key header). Reject anything but CoinGecko hosts."""
    p = urllib.parse.urlparse(url)
    if p.scheme != "https" or p.hostname not in CG_HOSTS:
        raise ValueError(f"CoinGecko base URL host not allowed: {p.hostname!r}")
    if p.path.rstrip("/") != "/api/v3":
        raise ValueError("CoinGecko base URL path must be /api/v3")
    return url.rstrip("/"), CG_HOSTS[p.hostname]


def validate_rpc_url(url: str) -> str:
    p = urllib.parse.urlparse(url)
    if p.scheme != "https" or p.hostname not in RPC_HOSTS:
        raise ValueError(f"Solana RPC host not allowed: {p.hostname!r}")
    return url


class CoinGecko:
    """Minimal CoinGecko client. Key comes from the environment only."""

    def __init__(self, base=None, api_key=None, header=None, opener=None):
        self.base, expected = validate_cg_base(
            base or os.environ.get("COINGECKO_BASE_URL", "https://api.coingecko.com/api/v3"))
        self.api_key = api_key if api_key is not None else os.environ.get("COINGECKO_API_KEY", "")
        self.header = header or os.environ.get("COINGECKO_API_KEY_HEADER", expected)
        if self.header != expected:
            raise ValueError(
                f"key header {self.header!r} does not match host (expected {expected!r}); "
                "Demo pairs with api.coingecko.com, Analyst/Pro with pro-api.coingecko.com")
        self._opener = opener or urllib.request.urlopen

    def get(self, path: str, params: dict | None = None):
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                    **({self.header: self.api_key} if self.api_key else {})})
        with self._opener(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))

    def fiat_price(self, coin_id: str, currency: str) -> float:
        data = self.get("/simple/price", {"ids": coin_id, "vs_currencies": f"{currency},usd"})
        row = data.get(coin_id) or {}
        price = row.get(currency)
        if not price:
            raise LookupError(f"no {currency} price for {coin_id}")
        return float(price)

    def fiat_per_usd(self, currency: str) -> float:
        if currency == "usd":
            return 1.0
        data = self.get("/simple/price", {"ids": "solana", "vs_currencies": f"{currency},usd"})
        row = data.get("solana") or {}
        if not row.get(currency) or not row.get("usd"):
            raise LookupError("cannot derive fiat/USD rate")
        return float(row[currency]) / float(row["usd"])

    def onchain_token_price_usd(self, mint: str) -> float:
        data = self.get(f"/onchain/simple/networks/solana/token_price/{mint}")
        attrs = (data.get("data") or {}).get("attributes") or {}
        prices = attrs.get("token_prices") or {}
        price = prices.get(mint) or prices.get(mint.lower())
        if not price:
            raise LookupError(f"no onchain price for mint {mint}")
        return float(price)

    def largest_pool_reserve_usd(self, mint: str) -> float | None:
        """Largest top-pool reserve (USD) for a mint, or None if unverifiable."""
        try:
            data = self.get(f"/onchain/networks/solana/tokens/{mint}",
                            {"include": "top_pools"})
        except Exception:
            return None
        reserves = []
        for item in data.get("included") or []:
            attrs = item.get("attributes") or {}
            for key in ("reserve_in_usd", "liquidity_usd"):
                if attrs.get(key):
                    reserves.append(float(attrs[key]))
                    break
        return max(reserves) if reserves else None


def rpc_account_exists(address: str, rpc_url=None, opener=None) -> bool | None:
    """Read-only getAccountInfo. True/False, or None when the check fails."""
    url = validate_rpc_url(rpc_url or os.environ.get(
        "SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com"))
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                       "params": [address, {"encoding": "base64"}]}).encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception:
        return None
    if "result" not in data:
        return None
    return data["result"].get("value") is not None


@dataclass
class Quote:
    amount_fiat: float
    currency: str
    token_symbol: str
    mint: str | None
    recipient: str
    price_fiat: float          # fiat per 1 token
    buffer_pct: float
    token_amount: float
    source: str                # "coingecko" or "sample"
    created_at: float = field(default_factory=time.time)
    warnings: list = field(default_factory=list)

    @property
    def expires_at(self) -> float:
        return self.created_at + QUOTE_TTL_SECONDS

    def amount_str(self) -> str:
        return f"{self.token_amount:.9f}".rstrip("0").rstrip(".") or "0"

    def solana_pay_url(self, label="Tagih", message="") -> str:
        q = {"amount": self.amount_str(), "label": label,
             "message": message or f"{self.amount_fiat:g} {self.currency.upper()} "
                                    f"price tag via Tagih",
             "memo": f"tagih:{int(self.created_at)}"}
        if self.mint:
            q["spl-token"] = self.mint
        return f"solana:{self.recipient}?" + urllib.parse.urlencode(q)

    def to_dict(self) -> dict:
        return {"amount_fiat": self.amount_fiat, "currency": self.currency,
                "token": self.token_symbol, "mint": self.mint,
                "recipient": self.recipient, "price_fiat_per_token": self.price_fiat,
                "buffer_pct": self.buffer_pct, "token_amount": float(self.amount_str()),
                "source": self.source, "created_at": int(self.created_at),
                "expires_at": int(self.expires_at), "warnings": self.warnings,
                "solana_pay_url": self.solana_pay_url(),
                "attribution": "Data by CoinGecko" if self.source == "coingecko"
                               else "SAMPLE DATA — not live prices"}


SAMPLE_PRICES_IDR = {"SOL": 1_000_000.0, "USDC": 16_000.0, "USDT": 16_000.0}


def make_quote(amount_fiat, currency, token, recipient, buffer_pct=0.0,
               sample=False, cg=None, verify_recipient=False, now=None) -> Quote:
    currency = currency.lower()
    if currency not in CURRENCIES:
        raise ValueError(f"unsupported currency {currency!r}; use one of {sorted(CURRENCIES)}")
    if not (amount_fiat > 0):
        raise ValueError("amount must be positive")
    if not (0 <= buffer_pct <= 20):
        raise ValueError("buffer_pct must be between 0 and 20")
    if not is_solana_address(recipient):
        raise ValueError("recipient is not a valid Solana address")

    token = token.strip()
    symbol = token.upper()
    if symbol in PRESETS:
        coin_id, mint = PRESETS[symbol]
    elif is_solana_address(token):
        coin_id, mint, symbol = None, token, token[:4] + "…" + token[-4:]
    else:
        raise ValueError("token must be SOL, USDC, USDT, or a Solana mint address")

    warnings, source = [], "coingecko"
    if sample:
        source = "sample"
        if symbol not in SAMPLE_PRICES_IDR:
            raise ValueError("sample mode supports SOL/USDC/USDT in IDR only")
        if currency != "idr":
            raise ValueError("sample mode is IDR only (labeled sample rates)")
        price_fiat = SAMPLE_PRICES_IDR[symbol]
        warnings.append("SAMPLE DATA — illustrative rates, do not accept payment on this quote")
    else:
        cg = cg or CoinGecko()
        try:
            if coin_id:
                price_fiat = cg.fiat_price(coin_id, currency)
            else:
                price_fiat = cg.onchain_token_price_usd(mint) * cg.fiat_per_usd(currency)
        except Exception as exc:  # labeled fallback, never silent
            if symbol in SAMPLE_PRICES_IDR and currency == "idr":
                source, price_fiat = "sample", SAMPLE_PRICES_IDR[symbol]
                warnings.append(f"live CoinGecko price unavailable ({type(exc).__name__}); "
                                "showing SAMPLE DATA — do not accept payment on this quote")
            else:
                raise
        # Liquidity sanity check for SPL tokens (native SOL needs none).
        if source == "coingecko" and mint:
            reserve = cg.largest_pool_reserve_usd(mint)
            try:
                quote_usd = (amount_fiat / cg.fiat_per_usd(currency)
                             if currency != "usd" else amount_fiat)
            except Exception:
                quote_usd = None
            if reserve is None or quote_usd is None:
                warnings.append("pool liquidity unverified — check the token before accepting it")
            elif quote_usd > 0.01 * reserve:
                warnings.append(
                    f"quote is {quote_usd / reserve:.1%} of the largest pool reserve "
                    f"(${reserve:,.0f}) — price may move when you swap out")

    token_amount = amount_fiat * (1 + buffer_pct / 100.0) / price_fiat
    if verify_recipient and not sample:
        exists = rpc_account_exists(recipient)
        if exists is False:
            warnings.append("recipient account not found on-chain yet (new wallet?) — "
                            "double-check the address")
        elif exists is None:
            warnings.append("recipient on-chain check failed — double-check the address")

    return Quote(amount_fiat=amount_fiat, currency=currency, token_symbol=symbol,
                 mint=mint, recipient=recipient, price_fiat=price_fiat,
                 buffer_pct=buffer_pct, token_amount=token_amount, source=source,
                 created_at=now if now is not None else time.time(), warnings=warnings)
