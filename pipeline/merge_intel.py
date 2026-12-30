# -*- coding: utf-8 -*-
"""云端增量合并器：V1/V2 入基线，V3/V4 仅入待审；quota_master 仅 V1 官方新批文可 upsert。"""
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone, timedelta

CST = timezone(timedelta(hours=8))
REGION_MAP = {
    "11": "华北", "12": "华北", "13": "华北", "14": "华北", "15": "华北",
    "21": "东北", "22": "东北", "23": "东北",
    "31": "华东", "32": "华东", "33": "华东", "34": "华东", "35": "华东", "36": "华东", "37": "华东",
    "41": "华中", "42": "华中", "43": "华中",
    "44": "华南", "45": "华南", "46": "华南",
    "50": "西南", "51": "西南", "52": "西南", "53": "西南", "54": "西南",
    "61": "西北", "62": "西北", "63": "西北", "64": "西北", "65": "西北",
}


def region_of(code, cities):
    for c in cities:
        if c.get("city_code") == code:
            return c.get("region", "")
    return REGION_MAP.get(str(code)[:2], "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--cities", required=True)
    ap.add_argument("--headers", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--trigger", default="schedule")
    args = ap.parse_args()

    base = json.load(open(args.baseline, encoding="utf-8"))
    cand = json.load(open(args.candidates, encoding="utf-8"))
    cities = json.load(open(args.cities, encoding="utf-8"))["cities"]
    headers = json.load(open(args.headers, encoding="utf-8"))
    today = args.date
    batch = f"BATCH-{today.replace('-', '')}-0257"
    now = datetime.now(CST).isoformat(timespec="seconds")
    fx = float(base["meta"].get("fx_rate") or 6.7002)
    fx_date = base["meta"].get("fx_date", "")

    # 1) 先按完整基线统计待核验汇总标量（公开产物只留标量，不留新增明细）
    pending_count = sum(1 for k in ("policies", "cases", "entities")
                        for x in base.get(k, []) if x.get("verification_status") in ("待核验", "存疑"))

    existing_urls = {x.get("source_url") for x in base.get("sources", []) if x.get("source_url")}
    new_sources, new_policies, new_cases, new_changes = [], [], [], []
    quota_upserts = []
    src_counter = 0
    pol_counter = 0
    case_counter = 0

    for c in cand.get("verified", []):
        u = c.get("norm_url") or c.get("url", "")
        if u in existing_urls:
            continue
        existing_urls.add(u)
        src_counter += 1
        sid = f"SRC-{today.replace('-','')}-{hashlib.sha256(u.encode()).hexdigest()[:8].upper()}"
        new_sources.append({k: "" for k in headers["T07_source_verification.csv"]} | {
            "source_id": sid, "source_name": c["title"], "source_url": u,
            "source_type": "政策文件" if c["record_kind"] == "policy" else "公开报道",
            "publisher": c.get("source_name") or c.get("domain", ""),
            "publish_date": c.get("publish_date", ""),
            "credibility_level": c.get("credibility_level", "B-权威转载"),
            "verification_status": "已核验", "verification_method": c.get("verification_method", ""),
            "crawl_date": today, "http_status": 200, "is_demo_data": 0, "note": "GitHub Actions 云端抓取",
        })
        if c["record_kind"] == "policy":
            pol_counter += 1
            rid = f"POL-CLOUD-{c['city_code']}-{c['pilot_type']}-{today.replace('-','')}-{pol_counter:04d}"
            qval = c.get("quota_value")
            qcur = c.get("quota_currency")
            usd = round(qval, 4) if (qval and qcur == "USD") else (round(qval / fx, 4) if qval else "")
            cny = round(qval * fx, 4) if (qval and qcur == "USD") else (round(qval, 4) if qval else "")
            row = {k: "" for k in headers["T01_city_policy_quota.csv"]} | {
                "record_id": rid, "city_name": c["city_name"], "city_code": c["city_code"],
                "region": region_of(c["city_code"], cities), "pilot_type": c["pilot_type"],
                "policy_title": c["title"], "policy_status": "现行有效",
                "quota_original_value": qval if qval else "", "quota_original_currency": qcur or "",
                "quota_usd_100m": usd, "quota_cny_100m": cny,
                "fx_rate": fx if qval else "", "fx_date": fx_date if qval else "",
                "quota_type": "待人工确认口径" if qval else "未披露",
                "quota_measure": "待核验" if qval else "",
                "quota_scope_note": (c.get("quota_scope") or c.get("evidence_quote", ""))[:300],
                "is_aggregatable": 0, "display_only": 1 if qval else 0,
                "exclude_reason": "云端新抓额度待人工确认，绝不自动合计" if qval else "",
                "source_id": sid, "source_url": u, "source_name": c["title"],
                "verification_status": "已核验", "is_demo_data": 0,
                "data_quality_flag": "云端抓取", "record_status": "正常",
                "batch_id": batch, "created_at": now, "updated_at": now,
            }
            new_policies.append(row)
        else:
            case_counter += 1
            cid = f"CASE-CLOUD-{today.replace('-','')}-{case_counter:04d}"
            new_cases.append({k: "" for k in headers["T02_landing_case.csv"]} | {
                "case_id": cid, "case_name": c["title"], "case_type": "公开披露",
                "pilot_type": c["pilot_type"], "city_name": c["city_name"],
                "city_code": c["city_code"], "region": region_of(c["city_code"], cities),
                "fund_name": c["title"], "announced_date": c.get("publish_date", ""),
                "stage": "公开披露", "case_summary": c.get("evidence_quote", "")[:300],
                "source_id": sid, "source_url": u, "source_name": c["title"],
                "verification_status": "已核验", "is_demo_data": 0,
                "record_status": "正常", "batch_id": batch, "created_at": now, "updated_at": now,
            })
        # quota_master：仅 V1 官方原文 + 原文逐字含额度数值与单位才允许 upsert，且默认不进合计
        if (c.get("verification_level") == "V1" and c.get("official")
                and c.get("quota_value") and c.get("pilot_type") in ("QDLP", "QDIE")
                and c["city_code"] != "全国"
                and str(c["quota_value"]) in (c.get("evidence_quote") or "")):
            qval = float(c["quota_value"])
            qcur = c["quota_currency"]
            usd = qval if qcur == "USD" else round(qval / fx, 4)
            cny = round(qval * fx, 4) if qcur == "USD" else qval
            key = f"QDLP-{c['city_code']}-{today.replace('-','')}-{int(qval)}USD"
            existing = next((q for q in base.get("quota_master", []) if q.get("quota_scope_key") == key), None)
            if existing:
                before = float(existing.get("quota_usd_100m") or 0)
                if abs(before - usd) > 0.001:
                    existing.update({"quota_original_value": qval, "quota_original_currency": qcur,
                                     "quota_usd_100m": usd, "quota_cny_100m": cny,
                                     "quota_as_of_date": today, "source_id": sid, "source_url": u,
                                     "updated_at": now})
                    new_changes.append({k: "" for k in headers["T08_quota_change_history.csv"]} | {
                        "change_id": f"CHG-{today.replace('-','')}-{len(new_changes)+1:04d}",
                        "city_code": c["city_code"], "pilot_type": c["pilot_type"],
                        "change_type": "额度调增" if usd > before else "额度调减",
                        "before_usd_100m": before, "after_usd_100m": usd,
                        "delta_usd_100m": round(usd - before, 4),
                        "delta_cny_100m": round((usd - before) * fx, 4),
                        "change_reason": c["title"], "announcement_date": c.get("publish_date", ""),
                        "source_id": sid, "source_url": u, "verification_status": "已核验",
                        "is_demo_data": 0, "batch_id": batch, "created_at": now,
                    })
                    quota_upserts.append({"key": key, "action": "updated", "usd": usd})
            else:
                base.setdefault("quota_master", []).append({k: "" for k in headers["T10_quota_master.csv"]} | {
                    "quota_id": key, "quota_scope_key": key,
                    "city_code": c["city_code"], "city_name": c["city_name"],
                    "region": region_of(c["city_code"], cities),
                    "region_level": "省域" if c["city_name"].endswith("省") else "城市",
                    "coverage_scope": c["city_name"], "pilot_type": c["pilot_type"],
                    "quota_type": "试点总额度", "quota_measure": "批复上限",
                    "quota_original_value": qval, "quota_original_currency": qcur,
                    "quota_usd_100m": usd, "quota_cny_100m": cny,
                    "fx_rate": fx, "fx_date": fx_date, "quota_as_of_date": today,
                    "balance_management": 0, "annual_topup_allowed": 0,
                    "canonical_policy_record_id": rid if new_policies else "",
                    "source_id": sid, "source_url": u, "credibility_level": "A-官方原文",
                    "verification_status": "已核验", "verification_method": "官方原文比对",
                    "include_in_sum": 0, "display_only": 1,
                    "exclude_reason": "云端新批复待人工确认是否并入合计",
                    "note": c["title"], "record_status": "正常", "batch_id": batch,
                    "created_at": now, "updated_at": now,
                })
                quota_upserts.append({"key": key, "action": "inserted_display_only", "usd": usd})

    base["sources"].extend(new_sources)
    base["policies"].extend(new_policies)
    base["cases"].extend(new_cases)
    base["changes"].extend(new_changes)
    pending_count += len(cand.get("pending", []))

    base.setdefault("logs", []).append({k: "" for k in headers["T04_daily_update_log.csv"]} | {
        "batch_id": batch, "run_date": today, "scheduled_at": f"{today} 02:57:00",
        "start_at": now, "end_at": now, "trigger_type": args.trigger,
        "run_status": "成功", "cities_scanned": len({x.get("city_code") for x in base["policies"]}),
        "policies_added": len(new_policies), "policies_updated": 0,
        "cases_added": len(new_cases), "cases_updated": 0,
        "entities_added": 0, "entities_updated": 0,
        "records_flagged_pending": pending_count, "quota_change_count": len(new_changes),
        "source_success_count": cand["meta"]["feeds_ok"],
        "source_fail_count": cand["meta"]["feeds_total"] - cand["meta"]["feeds_ok"],
        "fx_rate_usd_cny": fx, "fx_rate_date": fx_date, "duration_seconds": 0,
        "alert_level": "正常", "error_summary": "GitHub Actions 云端自动采集；V3/V4 仅进待审队列",
        "operator": "github-actions[bot]", "is_baseline": 0, "created_at": now,
    })

    inc = [q for q in base.get("quota_master", []) if int(q.get("include_in_sum") or 0) == 1]
    total_usd = round(sum(float(q.get("quota_usd_100m") or 0) for q in inc), 4)
    base["meta"].update({
        "as_of": today, "batch_id": batch, "generated_at": now,
        "fx_rate": fx, "fx_date": fx_date,
        "pending_verification_count": pending_count,
        "quota_master_total_usd_100m": total_usd,
        "quota_master_total_cny_100m": round(total_usd * fx, 4),
        "cloud_source": "GitHub Actions daily-intel (02:57 Asia/Shanghai)",
    })

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "merged.json"), "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out, "pending_review.json"), "w", encoding="utf-8") as f:
        json.dump({"date": today, "count": len(cand.get("pending", [])), "items": cand.get("pending", [])},
                  f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out, "run_report.json"), "w", encoding="utf-8") as f:
        json.dump({"date": today, "batch_id": batch, "trigger": args.trigger,
                   "sources_added": len(new_sources), "policies_added": len(new_policies),
                   "cases_added": len(new_cases), "changes_added": len(new_changes),
                   "quota_upserts": quota_upserts, "pending_count": pending_count,
                   "feed_status": cand["meta"]}, f, ensure_ascii=False, indent=1)
    print(json.dumps({"sources_added": len(new_sources), "policies_added": len(new_policies),
                      "cases_added": len(new_cases), "changes_added": len(new_changes),
                      "quota_upserts": len(quota_upserts), "pending_count": pending_count}, ensure_ascii=False))


if __name__ == "__main__":
    main()
