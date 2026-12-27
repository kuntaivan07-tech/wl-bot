import base64, zlib, ast
from pathlib import Path
root = Path(r"robinhood-minter/_dep_ex")
b = "".join(p.read_text(encoding="ascii").strip() for p in sorted(root.glob("*.b64")))
out = Path(r"robinhood-minter/app/exchange.py")
out.write_bytes(zlib.decompress(base64.b64decode(b)))
ast.parse(out.read_text(encoding="utf-8"))
t = out.read_text(encoding="utf-8")
print("OK", out.stat().st_size, "Binance", "BinanceClient" in t, "withdraw", "withdraw_to_wallets" in t)
