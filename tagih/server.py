"""Tiny stdlib web UI: one form, one clear answer. No keys reach the page."""
from __future__ import annotations

import html
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

from .core import CURRENCIES, fmt_num, make_quote

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tagih — Solana price tags in your currency</title>
<style>body{{font-family:system-ui,sans-serif;max-width:560px;margin:2rem auto;padding:0 1rem}}
label{{display:block;margin:.8rem 0 .2rem}}input,select{{width:100%;padding:.6rem;font-size:1rem}}
button{{margin-top:1rem;padding:.7rem 1.4rem;font-size:1rem}}
.card{{border:1px solid #888;border-radius:12px;padding:1rem;margin-top:1.2rem}}
.warn{{color:#b45309}}.sample{{background:#fef3c7;padding:.5rem;border-radius:8px}}
code{{word-break:break-all}}footer{{margin-top:2rem;color:#666;font-size:.85rem}}</style>
</head><body><h1>🏷️ Tagih</h1>
<p>Price in your currency. Customer pays in a Solana token. You get a Solana Pay
link their wallet opens — Tagih never holds keys or signs anything.</p>
<form method="get">
<label>Price amount <input name="amount" type="number" step="any" min="0" required value="{amount}"></label>
<label>Currency <select name="currency">{currencies}</select></label>
<label>Customer pays with <select name="token">{tokens}</select></label>
<label>Or paste a token mint address <input name="mint" value="{mint}" placeholder="optional, overrides the dropdown"></label>
<label>Your Solana wallet address <input name="recipient" required value="{recipient}"></label>
<label>Volatility buffer % (disclosed to customer) <input name="buffer" type="number" step="any" min="0" max="20" value="{buffer}"></label>
<button type="submit">Make price tag</button></form>
{result}
<footer>Market data by CoinGecko. Quotes expire in 60 seconds; re-quote instead of
reusing an old link. This is a quoting tool, not financial advice.</footer>
</body></html>"""


def render(params: dict, sample: bool = False) -> str:
    def one(k, default=""):
        v = params.get(k, [default])
        return v[0] if isinstance(v, list) else v

    currency = one("currency", "idr").lower()
    currencies = "".join(
        f'<option value="{c}"{" selected" if c == currency else ""}>{c.upper()}</option>'
        for c in sorted(CURRENCIES))
    token = one("token", "SOL").upper()
    tokens = "".join(
        f'<option{" selected" if t == token else ""}>{t}</option>'
        for t in ("SOL", "USDC", "USDT"))
    result = ""
    if one("amount") and one("recipient"):
        try:
            q = make_quote(float(one("amount")), currency,
                           one("mint").strip() or token, one("recipient").strip(),
                           buffer_pct=float(one("buffer", "0") or 0), sample=sample)
            warns = "".join(f'<p class="warn">⚠️ {html.escape(w)}</p>' for w in q.warnings)
            banner = ('<p class="sample"><strong>SAMPLE DATA</strong> — illustrative '
                      'rates, do not accept payment on this quote.</p>'
                      if q.source == "sample" else "")
            url = html.escape(q.solana_pay_url())
            result = f"""<div class="card">{banner}
<p><strong>{q.amount_fiat:g} {q.currency.upper()}</strong> =
<strong>{q.amount_str()} {html.escape(q.token_symbol)}</strong>
(rate {fmt_num(q.price_fiat)} {q.currency.upper()}/token, buffer {q.buffer_pct:g}%)</p>
<p>Customer opens this Solana Pay link in their wallet:</p>
<p><a href="{url}"><code>{url}</code></a></p>{warns}
<p>Quote expires at unix {int(q.expires_at)} (60s). Data by CoinGecko.</p></div>"""
        except Exception as exc:
            result = f'<div class="card"><p class="warn">⚠️ {html.escape(str(exc))}</p></div>'
    return PAGE.format(amount=html.escape(one("amount")), currencies=currencies,
                       tokens=tokens, mint=html.escape(one("mint")),
                       recipient=html.escape(one("recipient")),
                       buffer=html.escape(one("buffer", "0")), result=result)


def serve(port: int = 8790, sample: bool = False) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            body = render(params, sample=sample).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    print(f"Tagih on http://127.0.0.1:{port}  (sample={sample})")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
