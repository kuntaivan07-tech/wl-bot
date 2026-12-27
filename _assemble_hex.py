import zlib, ast
from pathlib import Path
root = Path(r"robinhood-minter/_hex")
parts = sorted(root.glob("*.hex"), key=lambda p: p.name)
h = "".join(p.read_text(encoding="ascii").strip() for p in parts)
out = Path(r"robinhood-minter/app/gui.py")
out.write_bytes(zlib.decompress(bytes.fromhex(h)))
print("OK", out.stat().st_size, "parts", len(parts))
ast.parse(out.read_text(encoding="utf-8"))
t = out.read_text(encoding="utf-8")
print("SYNTAX_OK")
print("Si4enn" in t, "ScrollFrame" in t, "APP_NAME" in t)
print(t[:60])
