import argparse
import json
import os
import sys

from .core import fmt_num, make_quote
from .server import serve


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tagih",
                                description="Solana price tags in your own currency (read-only).")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("quote", help="quote a fiat price in a Solana token")
    q.add_argument("--amount", type=float, required=True)
    q.add_argument("--currency", default="idr")
    q.add_argument("--token", default="SOL", help="SOL, USDC, USDT, or a mint address")
    q.add_argument("--recipient", required=True, help="merchant Solana wallet address")
    q.add_argument("--buffer", type=float, default=0.0, help="volatility buffer %% (0-20)")
    q.add_argument("--verify-recipient", action="store_true",
                   help="read-only on-chain check that the recipient account exists")
    q.add_argument("--sample", action="store_true", help="labeled sample rates, no network")
    q.add_argument("--json", action="store_true")
    s = sub.add_parser("serve", help="web UI on 127.0.0.1")
    s.add_argument("port", nargs="?", type=int, default=int(os.environ.get("PORT", "8790")))
    s.add_argument("--sample", action="store_true")
    args = p.parse_args(argv)

    if args.cmd == "serve":
        serve(args.port, sample=args.sample)
        return 0
    try:
        quote = make_quote(args.amount, args.currency, args.token, args.recipient,
                           buffer_pct=args.buffer, sample=args.sample,
                           verify_recipient=args.verify_recipient)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(quote.to_dict(), indent=2))
    else:
        if quote.source == "sample":
            print("SAMPLE DATA — illustrative rates, do not accept payment on this quote")
        print(f"{quote.amount_fiat:g} {quote.currency.upper()} = "
              f"{quote.amount_str()} {quote.token_symbol} "
              f"(rate {fmt_num(quote.price_fiat)} {quote.currency.upper()}/token, "
              f"buffer {quote.buffer_pct:g}%)")
        print(f"Solana Pay: {quote.solana_pay_url()}")
        print(f"Expires: unix {int(quote.expires_at)} (60s) · Data by CoinGecko")
        for w in quote.warnings:
            print(f"warning: {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
