import base64,zlib
from pathlib import Path
root=Path(r"robinhood-minter/_merge_parts")
b="".join(p.read_text(encoding="ascii").strip() for p in sorted(root.glob("*.b64")))
code=zlib.decompress(base64.b64decode(b))
Path(r"robinhood-minter/_merge_ex_gui.py").write_bytes(code)
print("wrote", len(code))
exec(compile(code, "merge", "exec"))
