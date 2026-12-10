# 🏷️ Tagih — Solana price tags in your own currency

A merchant prices in the currency they think in (IDR, EUR, GBP, MYR, PHP, NGN,
CAD, AUD, USD). The customer pays with SOL, USDC, USDT, or any Solana token
mint. Tagih quotes the token amount from live CoinGecko data, warns when the
quote is large relative to the token's largest pool, and hands over a
**Solana Pay** transfer-request link that the customer's own wallet opens.

Built for the Superteam Earn hackathon **"Long Tail: Consumer Apps with
Coingecko Data"** (CoinGecko). One project, one track. Built during the
hackathon window (from 1 Dec 2026).

> Read-only by design: Tagih never holds keys, never signs, and never sends a
> transaction. Settlement is the customer's wallet paying the merchant
> directly — Tagih does not swap, custody, or guarantee the fiat value after
> the 60-second quote expires.

## Quick start (no installs — Python 3.10+ stdlib only)

```bash
cp .env.example .env        # optional: add your CoinGecko API key
set -a; . ./.env; set +a    # load it (or export the vars yourself)

python3 -m tagih quote --amount 50000 --currency idr --token SOL \
    --recipient <MERCHANT_SOLANA_ADDRESS>
python3 -m tagih quote --amount 50000 --currency idr --token USDC \
    --recipient <MERCHANT_SOLANA_ADDRESS> --buffer 1 --json
python3 -m tagih quote --amount 50000 --currency idr \
    --token <ANY_SOLANA_MINT> --recipient <MERCHANT_SOLANA_ADDRESS> \
    --verify-recipient
python3 -m tagih serve 8790            # web UI → http://127.0.0.1:8790
python3 -m unittest discover -s tests -v
```

Deterministic offline demo (labeled sample rates, no network):

```bash
python3 -m tagih quote --amount 50000 --currency idr --token SOL \
    --recipient 11111111111111111111111111111111 --sample
# SAMPLE DATA — illustrative rates, do not accept payment on this quote
# 50000 IDR = 0.05 SOL (rate 1,000,000 IDR/token, buffer 0%)
# Solana Pay: solana:111...?amount=0.05&label=Tagih&message=...&memo=tagih:...
```

Without a key, Tagih tries the public CoinGecko endpoints; if a live price
fails for SOL/USDC/USDT in IDR it falls back to **clearly labeled sample
data** (`source: "sample"`, SAMPLE banner, "do not accept payment" warning).
It never presents sample numbers as live.

## How it works

1. Merchant enters a fiat price, currency, the token the customer pays with,
   and their Solana wallet address (web form or CLI).
2. Tagih fetches the live rate from CoinGecko (below) and computes
   `token_amount = fiat × (1 + buffer%) / price`. The optional volatility
   buffer (0–20%) is disclosed in the quote, not hidden.
3. For SPL tokens it checks the largest pool reserve; a quote above 1% of
   that reserve (or unverifiable liquidity) produces a plain-language warning
   before the merchant accepts a long-tail token.
4. Output is a Solana Pay URL (`solana:<recipient>?amount=…&spl-token=…&
   label=Tagih&message=…&memo=tagih:<unix>`) plus a 60-second expiry.
   Re-quote instead of reusing an old link.

## How CoinGecko API is used

CoinGecko is the pricing core — every quote is computed from it:

| Endpoint | Used for |
|---|---|
| `GET /simple/price?ids=solana\|usd-coin\|tether&vs_currencies=<fiat>,usd` | SOL/USDC/USDT price directly in the merchant's currency |
| `GET /simple/price?ids=solana&vs_currencies=<fiat>,usd` | fiat-per-USD rate derived from SOL quotes, to convert onchain USD prices |
| `GET /onchain/simple/networks/solana/token_price/{mint}` | USD price of any Solana token mint the customer wants to pay with |
| `GET /onchain/networks/solana/tokens/{mint}?include=top_pools` | largest pool reserve (USD) for the liquidity warning |

Auth: `COINGECKO_API_KEY` from the environment only, sent as
`x-cg-demo-api-key` (Demo, `https://api.coingecko.com/api/v3`) or
`x-cg-pro-api-key` (Analyst/Pro, `https://pro-api.coingecko.com/api/v3`).
Base URL and header are validated as a pair and the host is allowlisted —
a key is never sent to a non-CoinGecko host. Data is attributed
("Data by CoinGecko") in the CLI, JSON, and web UI.

## How Solana is used

- **Solana Pay transfer requests**: the deliverable is a `solana:` URL with
  amount, `spl-token` mint (omitted for native SOL), label, message, and a
  memo carrying the quote timestamp, for the customer's wallet to approve.
- **Onchain token pricing/liquidity** via CoinGecko's Solana (`solana`
  network) onchain endpoints for arbitrary mints.
- **Read-only recipient check** (`--verify-recipient`): Solana JSON-RPC
  `getAccountInfo` against an allowlisted public endpoint
  (`api.mainnet-beta.solana.com` / `api.devnet.solana.com`) warns if the
  merchant address has no on-chain account yet. No signing, no sending.

## Screenshots

Sample-data previews (labeled as such; replace with live captures before
submitting if desired):

![Price tag quote preview](docs/preview-quote.svg)
![Liquidity warning preview](docs/preview-liquidity-warning.svg)

## Honest limits

- Tagih quotes; it does not swap the received token into USDC/fiat, and the
  merchant bears price movement after the quote expires or after payment.
- The liquidity warning uses the largest top-pool reserve CoinGecko returns;
  "unverified" means exactly that, not "safe".
- Sample mode is IDR + SOL/USDC/USDT only, with illustrative round rates.
- Not financial advice. Double-check the recipient address before sharing a
  payment link — Solana transfers are irreversible.

## License

MIT — see `LICENSE`.
