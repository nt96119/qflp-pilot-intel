# -*- coding: utf-8 -*-
"""GitHub Actions 云端总编排：抓取 → 合并 → 渲染 → 校验 → 输出 Step Summary。"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta

CST = timezone(timedelta(hours=8))
ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(ROOT)


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    p = subprocess.run(cmd, cwd=REPO)
    if p.returncode != 0:
        raise SystemExit(p.returncode)


def write_summary(report, cand_meta, out_path):
    if not out_path:
        return
    qm = report.get("feed_status", {})
    cs = cand_meta.get("city_scan", {}) or {}
    city_desc = (
        f"全量 {cs.get('cities_total', 0)} 市（单日全扫）" if cs.get("full_scan")
        else f"分片 {cs.get('shard', 0) + 1}/{cs.get('shards', 7)} · {cs.get('cities_scanned', 0)}/{cs.get('cities_total', 0)} 市（{cs.get('shards', 7)} 天一轮全覆盖）"
    ) if cs.get("enabled") else "未启用"
    lines = [
        "## 全国 QFLP / QDLP / QDII 试点情报 · 云端每日闭环",
        "",
        f"- 业务日期（北京时间）：{report['date']}｜批次：`{report['batch_id']}`｜触发：`{report['trigger']}`",
        f"- 抓取通道：{qm.get('feeds_ok', 0)}/{qm.get('feeds_total', 0)} 成功，核心源失败率 {qm.get('core_feed_fail_rate', 0):.2%}",
        f"- 全国地级市定向巡检：{city_desc}",
        f"- 候选条目：V1/V2 已核验 {qm.get('candidates_verified', 0)} 条，V3/V4 待审 {qm.get('candidates_pending', 0)} 条",
        f"- 合并入库：来源 +{report['sources_added']}、政策 +{report['policies_added']}、案例 +{report['cases_added']}、额度变更 +{report['changes_added']}",
        f"- 待核验汇总标量：`pending_verification_count = {report['pending_count']}`（明细仅见 artifact，不进入公开站点）",
        f"- T10 额度 upsert：{len(report['quota_upserts'])} 条（云端新批文默认仅展示，需人工确认后并入合计）",
        "",
        "### 通道状态",
        "",
        "| 通道 | HTTP | 条数 | 错误 |",
        "|---|---:|---:|---|",
    ]
    city_rows = [s for s in cand_meta.get("feed_status", []) if str(s.get("id", "")).startswith("city_")]
    for s in cand_meta.get("feed_status", []):
        if s in city_rows:
            continue
        lines.append(f"| {s.get('name', s.get('id'))} | {s.get('http', 0)} | {s.get('count', 0)} | {s.get('error', '')[:80]} |")
    if city_rows:
        ok = sum(1 for s in city_rows if s.get("http", 0) == 200)
        cnt = sum(s.get("count", 0) for s in city_rows)
        lines.append(f"| 地级市定向巡检（{len(city_rows)} 市） | 成功 {ok} | {cnt} | 明细见 artifact |")
    with open(out_path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["full", "dry_run"], default="full")
    ap.add_argument("--trigger", default="schedule")
    ap.add_argument("--target-date", default="")
    args = ap.parse_args()
    today = args.target_date or datetime.now(CST).strftime("%Y-%m-%d")
    tmp = os.environ.get("QFLP_RUN_DIR", os.path.join(REPO, "_cloud_run"))
    os.makedirs(tmp, exist_ok=True)
    cand = os.path.join(tmp, "candidates.json")
    merged = os.path.join(tmp, "merged.json")
    stage = os.path.join(tmp, "site")
    reports = os.path.join(tmp, "reports")
    summary = os.environ.get("GITHUB_STEP_SUMMARY", "")

    py = sys.executable
    run([py, "pipeline/fetch_intel.py", "--config", "pipeline/config/sources.json",
         "--cities", "pipeline/config/cities.json", "--baseline", "pipeline/baseline/latest.json",
         "--out", cand, "--window-days", "7", "--target-date", today])
    run([py, "pipeline/merge_intel.py", "--baseline", "pipeline/baseline/latest.json",
         "--candidates", cand, "--cities", "pipeline/config/cities.json",
         "--headers", "pipeline/config/csv_headers.json", "--out", tmp,
         "--date", today, "--trigger", args.trigger])
    run([py, "pipeline/render_cloud.py", "--data", merged,
         "--headers", "pipeline/config/csv_headers.json", "--templates", "pipeline",
         "--out", stage, "--report-out", reports])
    run([py, "pipeline/validate_cloud.py", "--data", merged,
         "--previous", "pipeline/baseline/latest.json",
         "--headers", "pipeline/config/csv_headers.json", "--site", stage, "--date", today])

    report = json.load(open(os.path.join(tmp, "run_report.json"), encoding="utf-8"))
    cand_meta = json.load(open(cand, encoding="utf-8"))["meta"]
    write_summary(report, cand_meta, summary)
    if args.mode == "full":
        # 用验证通过的产物覆盖仓库根目录站点文件（保留 pipeline/ 与 .github/）
        import shutil
        for fn in ("index.html", "mobile.html", ".nojekyll", "README.md"):
            shutil.copy2(os.path.join(stage, fn), os.path.join(REPO, fn))
        for fn in os.listdir(os.path.join(stage, "data")):
            src = os.path.join(stage, "data", fn)
            dst = os.path.join(REPO, "data", fn)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
        # 用最新合并数据重建独立历史案例库页面，供次日 03:27 腾讯云同步一并发布
        run([py, "pipeline/build_cases.py"])
        # 仅在校验通过后更新云端基线
        shutil.copy2(merged, "pipeline/baseline/latest.json")
    print(json.dumps({"mode": args.mode, "date": today, "stage": stage,
                      "sources_added": report["sources_added"],
                      "policies_added": report["policies_added"],
                      "pending_count": report["pending_count"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
