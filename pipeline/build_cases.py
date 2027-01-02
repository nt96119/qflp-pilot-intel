# -*- coding: utf-8 -*-
"""生成自包含的「历史落地案例库」页面 qflp-intel/cases.html。

数据来源：data/latest.json（cases + entities）、data/cities_national.json（全国 34 省 / 341 地级市 4 位 GB/T 2260 码表）、
cases/public_config.json（CloudBase 公共前端配置，仅含 anon publishable key）。
合作意向仅通过 POST 写入腾讯云 PG 私有表 intent_leads（RLS：anon 仅 INSERT、无 SELECT），不进入任何公开产物。
"""
import json
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE) if os.path.basename(_HERE) == "pipeline" else _HERE
CASES_DIR = os.path.join(ROOT, "cases") if os.path.isdir(os.path.join(ROOT, "cases")) else os.path.join(ROOT, "pipeline")

CITY_ALIAS = {"6100": "6101"}  # 陕西自贸试验区（西安）归入 6101 西安市
DIRECTIONS = [
    {"code": "qflp_landing", "label": "QFLP/QDLP 落地咨询"},
    {"code": "gp_coop", "label": "GP / 管理人合作"},
    {"code": "fund_share", "label": "基金份额 / 子基金对接"},
    {"code": "lp_invest", "label": "LP 出资对接"},
    {"code": "policy_consult", "label": "政策与额度咨询"},
    {"code": "other", "label": "其他合作方向"},
]


def norm_gp(s):
    s = re.sub(r"[（）()]", "", str(s or ""))
    s = re.sub(r"[\s·.,，、\-—_]", "", s)
    return s.lower()


def main():
    data = json.load(open(os.path.join(ROOT, "data", "latest.json"), encoding="utf-8"))
    nat_path = os.path.join(ROOT, "data", "cities_national.json")
    if not os.path.exists(nat_path):
        nat_path = os.path.join(ROOT, "pipeline", "cities_national.json")
    national = json.load(open(nat_path, encoding="utf-8"))
    cfg = json.load(open(os.path.join(CASES_DIR, "public_config.json"), encoding="utf-8"))
    tpl = open(os.path.join(CASES_DIR, "cases_template.html"), encoding="utf-8").read()

    entities = [e for e in data.get("entities", []) if e.get("record_status", "正常") == "正常"]
    by_case = {}
    for e in entities:
        by_case.setdefault(e.get("case_id", ""), []).append({
            "role": e.get("role", ""),
            "entity_name": e.get("entity_name", ""),
            "registered_city": e.get("registered_city", ""),
            "note": e.get("note", ""),
        })

    gp_groups = {}
    for e in entities:
        if "GP" not in e.get("role", ""):
            continue
        name = e.get("entity_name", "").strip()
        if not name:
            continue
        key = norm_gp(name)
        alias = ""
        m = re.search(r"[（(]([^）)]+)[）)]", name)
        if m:
            alias = m.group(1)
        item = gp_groups.setdefault(key, {"key": key, "name": name, "alias": alias, "count": 0})
        if len(name) < len(item["name"]):
            item["name"] = name
        item["count"] += 1
    gp_list = sorted(gp_groups.values(), key=lambda x: (-x["count"], x["name"]))

    cases = []
    for c in data.get("cases", []):
        if c.get("record_status", "正常") != "正常" or c.get("is_demo_data") == "1":
            continue
        code = str(c.get("city_code", ""))
        map_code = CITY_ALIAS.get(code, code)
        gps = []
        for e in by_case.get(c.get("case_id", ""), []):
            if "GP" in e["role"]:
                key = norm_gp(e["entity_name"])
                g = gp_groups.get(key, {"name": e["entity_name"], "alias": ""})
                gps.append({"name": g["name"], "alias": g.get("alias", ""), "key": key})
        cases.append({
            "case_id": c.get("case_id", ""),
            "case_name": c.get("case_name", ""),
            "case_type": c.get("case_type", ""),
            "pilot_type": c.get("pilot_type", ""),
            "city_name": c.get("city_name", ""),
            "city_code": code,
            "map_code": map_code,
            "district": c.get("district", ""),
            "fund_name": c.get("fund_name", ""),
            "fund_size_original_value": c.get("fund_size_original_value", ""),
            "fund_size_original_currency": c.get("fund_size_original_currency", ""),
            "fund_size_usd_100m": c.get("fund_size_usd_100m", ""),
            "fund_size_cny_100m": c.get("fund_size_cny_100m", ""),
            "announced_date": c.get("announced_date", ""),
            "landing_date": c.get("landing_date", ""),
            "stage": c.get("stage", ""),
            "industry_focus": c.get("industry_focus", ""),
            "policy_ref_id": c.get("policy_ref_id", ""),
            "is_key_case": c.get("is_key_case", ""),
            "summary": c.get("summary") or c.get("case_summary", ""),
            "source_url": c.get("source_url", ""),
            "source_name": c.get("source_name", ""),
            "verification_status": c.get("verification_status", ""),
            "gp_names": gps,
        })

    payload = {
        "as_of": data["meta"]["as_of"],
        "cases": cases,
        "entities": [e for items in by_case.values() for e in items],
        "gpGroups": gp_list,
        "provinces": national["provinces"],
    }
    public_cfg = {
        "endpoint": cfg["endpoint"],
        "directions": DIRECTIONS,
    }

    html = tpl.replace("/*__DATA__*/", "window.QFLP_CASES_DATA=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";")
    html = html.replace("/*__CONFIG__*/", "window.QFLP_INTENT_CONFIG=" + json.dumps(public_cfg, ensure_ascii=False, separators=(",", ":")) + ";")
    html = html.replace("数据加载中…", "数据截至 " + payload["as_of"] + " · 覆盖全国 34 省级 / 341 地级市码表 · 案例 " + str(len(cases)) + " 起")
    out = os.path.join(ROOT, "cases.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(json.dumps({
        "out": out, "bytes": os.path.getsize(out), "cases": len(cases),
        "gp_groups": len(gp_list), "provinces": len(national["provinces"]),
        "cities": sum(len(p["cities"]) for p in national["provinces"]),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
