# -*- coding: utf-8 -*-
import json, os
ROOT = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(ROOT)
with open(os.path.join(ROOT, "template.html"), encoding="utf-8") as f:
    tpl = f.read()
with open(os.path.join(ROOT, "data", "latest.json"), encoding="utf-8") as f:
    data = json.load(f)
# 防止 JSON 中出现 </script>
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
html = tpl.replace("__DATA_JSON__", payload)
out_main = os.path.join(WS, "全国QFLP-QDLP-QDII试点情报-工作台.html")
out_site = os.path.join(ROOT, "site", "index.html")
for p in (out_main, out_site):
    with open(p, "w", encoding="utf-8") as f:
        f.write(html)
print(json.dumps({"main": out_main, "site": out_site, "bytes": len(html.encode("utf-8"))}, ensure_ascii=False))
