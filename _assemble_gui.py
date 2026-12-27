import base64, zlib, ast
from pathlib import Path
root = Path(r"robinhood-minter/_gz")
parts = sorted(root.glob("*.txt"), key=lambda p: p.name)
b = "".join(p.read_text(encoding="ascii").strip() for p in parts)
out = Path(r"robinhood-minter/app/gui.py")
out.write_bytes(zlib.decompress(base64.b64decode(b)))
print("OK", out.stat().st_size, "parts", len(parts))
ast.parse(out.read_text(encoding="utf-8"))
print("SYNTAX_OK")
print(out.read_text(encoding="utf-8")[:80])
