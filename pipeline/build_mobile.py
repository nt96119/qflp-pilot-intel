# -*- coding: utf-8 -*-
"""生成零服务器、手机/微信可直接打开的随身版单文件 HTML"""
import json, os
ROOT = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(ROOT)
with open(os.path.join(ROOT, "mobile_template.html"), encoding="utf-8") as f:
    tpl = f.read()
with open(os.path.join(ROOT, "data", "latest.json"), encoding="utf-8") as f:
    data = json.load(f)
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
html = tpl.replace("__DATA_JSON__", payload)
out = os.path.join(WS, "全国QFLP-QDLP-QDII试点情报-随身版.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print(json.dumps({"out": out, "bytes": len(html.encode("utf-8"))}, ensure_ascii=False))
