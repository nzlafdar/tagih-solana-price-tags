# Submission prep — Tagih (Long Tail: Consumer Apps)

Status: **built + tested locally, NOT submitted.** Parent/browser agent does
repo push, demo video, and the Superteam submit. Deadline **15 Dec 2026
23:59 UTC**; results 22 Dec 2026.

Listing: https://superteam.fun/earn/listing/long-tail-consumer-apps-with-coingecko-data/
Hackathon: https://superteam.fun/earn/hackathon/long-tail

Prizes (listing): 1st $3,000 USDC + 1-yr Lite plan ($5,988 value); 2nd $2,000
+ Lite; 3rd $1,250 + Lite; 4th/5th 1-yr Analyst plan ($1,548, not cash).

## Pitch (paste-ready)

**Tagih — Solana price tags in your own currency.** A small merchant prices
in rupiah (or EUR/GBP/MYR/PHP/NGN/CAD/AUD/USD); the customer pays in SOL,
USDC, USDT, or any Solana token. Tagih pulls the live rate from CoinGecko
(simple price in fiat, onchain token price for arbitrary mints), checks the
quote against the token's largest pool reserve and warns in plain language
if it's large relative to liquidity, then produces a Solana Pay link with a
60-second expiry that the customer's own wallet opens and approves. Optional
volatility buffer is disclosed, not hidden. Read-only: no keys, no signing,
no custody, no swap promise. Python stdlib only, runs from the README, with
a labeled sample mode for offline demos and 10 offline tests.

Why it fits Consumer Apps: everyday payment flow, one form and one clear
answer, no jargon dashboard; CoinGecko data drives the quote; Solana is the
payment rail (Solana Pay + onchain pricing + read-only RPC recipient check).

Distinct from our other Long Tail entries (one project, one track): LongTail
Radar (AI Agents, token risk agent), Narrative Rotation (Analytics), SizeRight
(Trading, position sizing). Tagih is a merchant payment quoting tool.

## Checklist for parent (browser)

- [ ] Create public GitHub repo (suggested name `tagih-solana-price-tags`),
      push this folder. Confirm no `.env`/key in history (`grep -ri key` audit
      already done locally; re-check after push).
- [ ] Live smoke with the Analyst key in env only: one IDR/SOL quote, one
      custom-mint quote, screenshot both (replace/extend the labeled SVG
      previews in `docs/`; README asks 2–4 screenshots).
- [ ] Demo video ≤3 min (YouTube/Loom/X, link-viewable): problem (merchant
      thinks in rupiah) → quote SOL → quote a long-tail mint + liquidity
      warning → Solana Pay link → expiry/re-quote. Show SAMPLE label if using
      sample mode; prefer live data with "Data by CoinGecko" visible.
- [ ] Submit on the Consumer Apps listing before 15 Dec 2026 23:59 UTC:
      live/demo link (or repo), public repo URL, video URL, pitch above.
      Wallet for payout: user's fresh wallet only (never the drained one).
- [ ] Verify submission appears on the listing; record submission number in
      the run log. Do not edit the already-submitted Radar/Analytics entries.

## Local verification (10 Dec 2026)

- `python3 -m unittest discover -s tests -v` → 10 tests OK (quote math,
  buffer, Solana Pay native vs SPL, liquidity warning, custom mint, labeled
  fallback, validation, host allowlists, web render escaping/labels).
- CLI sample quote + JSON verified; web UI smoke-tested on 127.0.0.1 with
  sample mode (SAMPLE banner, amount, attribution present).
- Live CoinGecko call NOT verified in this run (no key used here); parent
  smoke-tests live before submit. Sample fallback is labeled, never silent.
