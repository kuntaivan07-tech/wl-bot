import base64, zlib, ast
from pathlib import Path

def restore(folder, dest):
    root = Path(folder)
    b = "".join(p.read_text(encoding="ascii").strip() for p in sorted(root.glob("*.b64")))
    data = zlib.decompress(base64.b64decode(b))
    Path(dest).write_bytes(data)
    ast.parse(data.decode("utf-8"))
    t = data.decode("utf-8")
    print(dest, "OK", len(data), "exchange" if "BinanceClient" in t else "", "Si4enn" if "Si4enn" in t else "", "ex_page" if "_build_exchange_page" in t else "")

restore(r"robinhood-minter/_dep_ex", r"robinhood-minter/app/exchange.py")
restore(r"robinhood-minter/_dep_gui", r"robinhood-minter/app/gui.py")
print("ALL_OK")
