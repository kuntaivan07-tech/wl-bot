from app.proxies import parse_proxy_text

samples = """
1.2.3.4:80:user123:pass456
p.webshare.io:80:myuser:mypass
user123:pass456@1.2.3.4:80
http://user123:pass456@1.2.3.4:80
1.2.3.4,80,user123,pass456
1.2.3.4:8080
Proxy Address,Port,Username,Password
"""
px = parse_proxy_text(samples)
for p in px:
    print(p.raw, "=>", p.url, "|", p.label)
print("count", len(px))
assert len(px) == 6, len(px)
assert px[0].url.startswith("http://user123:pass456@1.2.3.4:80")
assert "p.webshare.io" in px[1].url
print("ALL_OK")
