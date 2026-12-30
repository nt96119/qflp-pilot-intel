# -*- coding: utf-8 -*-
"""云端发布前硬闸门校验：契约、非递减、T10 防重复防误加总、HTML 完整性。"""
import argparse
import json
import os
import sys

REQUIRED_KEYS = ["meta", "sources", "policies", "cases", "entities", "changes",
                 "logs", "distributions", "metrics", "dims", "quota_master"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--previous", required=True)
    ap.add_argument("--headers", required=True)
    ap.add_argument("--site", required=True)
    ap.add_argument("--date", required=True)
    args = ap.parse_args()

    d = json.load(open(args.data, encoding="utf-8"))
    prev = json.load(open(args.previous, encoding="utf-8"))
    headers = json.load(open(args.headers, encoding="utf-8"))
    errs = []

    for k in REQUIRED_KEYS:
        if k not in d:
            errs.append(f"缺少顶层键 {k}")
    if d.get("meta", {}).get("as_of") != args.date:
        errs.append(f"meta.as_of 与业务日期不一致: {d.get('meta',{}).get('as_of')} != {args.date}")

    for k in ("sources", "policies", "cases", "entities", "metrics", "dims", "quota_master"):
        if len(d.get(k, [])) < len(prev.get(k, [])):
            errs.append(f"基线非递减校验失败: {k} {len(d.get(k, []))} < {len(prev.get(k, []))}")

    for r in d.get("sources", []):
        if not r.get("source_url"):
            errs.append(f"来源缺 URL: {r.get('source_id')}")

    qm = d.get("quota_master", [])
    fx = float(d["meta"].get("fx_rate") or 6.7002)
    for q in qm:
        if not str(q.get("credibility_level", "")).startswith("A-") or q.get("verification_status") != "已核验":
            errs.append(f"R7 非A级已核验: {q.get('quota_id')}")
        if not q.get("source_url"):
            errs.append(f"R7 缺来源URL: {q.get('quota_id')}")
        if q.get("pilot_type") == "QDII" or q.get("city_code") == "全国":
            errs.append(f"R3 QDII 不得入 T10: {q.get('quota_id')}")
        ok = (q.get("quota_measure") == "批复上限"
              and q.get("quota_type") in ("试点总额度", "总额度", "基础额度（可增发）")
              and q.get("pilot_type") in ("QDLP", "QDIE")
              and int(q.get("display_only") or 0) == 0
              and float(q.get("quota_original_value") or 0) > 0)
        if int(q.get("include_in_sum") or 0) != int(ok):
            errs.append(f"R4 口径不一致: {q.get('quota_id')}")
        exp = round(float(q.get("quota_original_value") or 0) * fx, 4) if q.get("quota_original_currency") == "USD" else round(float(q.get("quota_original_value") or 0) / fx, 4)
        if abs(float(q.get("quota_cny_100m") or 0) - exp) > 0.0002:
            errs.append(f"R5 换算不一致: {q.get('quota_id')}")

    inc = [q for q in qm if int(q.get("include_in_sum") or 0) == 1]
    keys = [q["quota_scope_key"] for q in inc]
    if len(keys) != len(set(keys)):
        errs.append("R1 quota_scope_key 重复")
    p_can = [p for p in d.get("policies", []) if int(p.get("is_aggregatable") or 0) == 1]
    if {q["canonical_policy_record_id"] for q in inc} != {p["record_id"] for p in p_can}:
        errs.append("R1 T10 canonical_policy_record_id 与 T01 权威记录集合不一致")
    total_usd = round(sum(float(q.get("quota_usd_100m") or 0) for q in inc), 4)
    total_cny = round(total_usd * fx, 4)
    if abs(total_cny - sum(float(p.get("quota_cny_100m") or 0) for p in p_can)) > 0.01:
        errs.append("R9 T10 与 T01 合计不一致")
    if abs(total_cny - float(d["meta"].get("quota_master_total_cny_100m") or 0)) > 0.01:
        errs.append("R9 meta 合计与 T10 不一致")

    for fn in ("index.html", "mobile.html", "README.md", ".nojekyll"):
        p = os.path.join(args.site, fn)
        if not os.path.isfile(p) or (fn != ".nojekyll" and os.path.getsize(p) == 0):
            errs.append(f"缺站点文件: {fn}")
    for fn in ("index.html", "mobile.html"):
        s = open(os.path.join(args.site, fn), encoding="utf-8").read()
        if "__DATA_JSON__" in s:
            errs.append(f"模板占位符未替换: {fn}")
    for fn in headers:
        p = os.path.join(args.site, "data", fn)
        if not os.path.isfile(p):
            errs.append(f"缺 CSV: {fn}")

    if errs:
        print("VALIDATE FAILED:\n" + "\n".join(errs), file=sys.stderr)
        sys.exit(2)
    print(json.dumps({"ok": True, "quota_regions": len(inc), "total_usd_100m": total_usd,
                      "total_cny_100m": total_cny, "policies": len(d["policies"]),
                      "sources": len(d["sources"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
