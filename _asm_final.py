import zlib,ast
from pathlib import Path
root=Path(r"robinhood-minter/_hx")
files=sorted(root.glob("*.txt"))
h="".join(f.read_text(encoding="ascii").strip() for f in files)
out=Path(r"robinhood-minter/app/gui.py")
out.write_bytes(zlib.decompress(bytes.fromhex(h)))
print("OK",out.stat().st_size,"files",len(files))
ast.parse(out.read_text(encoding="utf-8"))
t=out.read_text(encoding="utf-8")
print("SYNTAX_OK")
print("Si4enn", "Si4enn" in t)
print("Scroll", "ScrollFrame" in t)
print(t.splitlines()[0])
