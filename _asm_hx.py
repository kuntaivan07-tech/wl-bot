import zlib,ast
from pathlib import Path
root=Path(r"robinhood-minter/_hx")
h="".join(p.read_text(encoding="ascii").strip() for p in sorted(root.glob("*.txt")))
out=Path(r"robinhood-minter/app/gui.py")
out.write_bytes(zlib.decompress(bytes.fromhex(h)))
print("OK", out.stat().st_size)
ast.parse(out.read_text(encoding="utf-8"))
t=out.read_text(encoding="utf-8")
print("SYNTAX_OK")
print("Si4enn", "Si4enn" in t)
print("Scroll", "ScrollFrame" in t)
print(t.splitlines()[0])
