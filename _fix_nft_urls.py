from pathlib import Path
import re, ast
p = Path("app/nft.py")
t = p.read_text(encoding="utf-8")
t = t.replace("{{https://", "https://")
t = re.sub(r"\}\}(?=[#?\"')\s,]|$)", "}", t)
p.write_text(t, encoding="utf-8")
ast.parse(t)
print("nft_ok braces", t.count("{{"))
print("sample", "https://etherscan.io" in t)
