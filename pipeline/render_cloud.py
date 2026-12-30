# -*- coding: utf-8 -*-
"""云端渲染器：由 11 键合并结果生成静态站点与 T01–T10 CSV（不依赖本地目录结构）。"""
import argparse
import csv
import json
import os

README = """# 全国 QFLP / QDLP / QDII 试点情报工作台

每日 **北京时间 02:57** 由 GitHub Actions 全云端自动更新（cron `57 18 * * *` UTC），不依赖任何本地电脑；GitHub Pages 从 main 分支根目录自动发布。

## 入口

- `index.html`：桌面版工作台（政策额度、落地案例、LP/GP/被投企业主体明细、来源证据链）
- `mobile.html`：零服务器手机/微信随身版，下载后单文件离线打开，0 外链、0 网络请求
- `data/latest.json`：结构化数据（11 个顶层键，含 `quota_master` 地区批复总额度主表）
- `data/T01..T10.csv`：十张数据表（T10 为地区批复总额度主表）

## 数据口径

- 仅收录公开政策文件、官方披露、公开报道与公开公众号文章，每条记录带来源链接与核验状态。
- 核验分级：V1/V2 → 已核验；V3 → 待核验；V4 → 存疑；V5 → 已撤回。云端新抓 V3/V4 仅进待审队列，不自动发布。
- 地区批复总额度（M-003）仅统计 A 级官方已核验、现行有效、口径为「批复上限」的 QDLP/QDIE 总额度，按 `quota_scope_key` 去重：8 地区合计 530 亿美元（≈ ¥3551.106 亿元），其中纯 QDLP 430 亿美元、深圳 QDIE 100 亿美元。
- 余额管理制仅为使用方式；年度新增额度、单只基金上限、累计授予/净汇出、财政奖励不进合计。
- QDII 额度由国家外汇管理局按机构核准，不按城市分配，绝不并入地区合计。
- 金额原值单位统一为亿美元/亿元，原文万元/万美元须先 ÷10000 再录入。
- 涨跌色遵循国内金融惯例：涨红 `#C6362F`、跌绿 `#16825A`。

## 免责声明

本工作台基于公开信息整理，不构成投资建议，具体以监管部门与官方文件为准。
"""


def dump_json(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def dump_csv(rows, cols, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r.get(c) is None else r.get(c, "")) for c in cols})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--headers", required=True)
    ap.add_argument("--templates", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report-out", default="")
    args = ap.parse_args()

    data = json.load(open(args.data, encoding="utf-8"))
    headers = json.load(open(args.headers, encoding="utf-8"))
    as_of = data["meta"]["as_of"]
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = args.out
    os.makedirs(os.path.join(out, "data", "changes"), exist_ok=True)

    for tpl, name in (("template.html", "index.html"), ("mobile_template.html", "mobile.html")):
        s = open(os.path.join(args.templates, tpl), encoding="utf-8").read()
        html = s.replace("__DATA_JSON__", payload)
        if "__DATA_JSON__" in html:
            raise RuntimeError(f"模板占位符未替换: {tpl}")
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write(html)

    dump_json(data, os.path.join(out, "data", "latest.json"))
    dump_json(data, os.path.join(out, "data", f"{as_of}.json"))
    dump_json({"as_of": as_of, "batch_id": data["meta"]["batch_id"], "changes": data.get("changes", [])},
              os.path.join(out, "data", "changes", f"{as_of}.json"))
    for fn, cols in headers.items():
        dump_csv(data.get(fn.replace(".csv", ""), []), cols, os.path.join(out, "data", fn))
    with open(os.path.join(out, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")
    with open(os.path.join(out, "README.md"), "w", encoding="utf-8") as f:
        f.write(README)

    # 当日日报 Markdown（作为 Actions artifact，不进入站点根目录）
    if args.report_out:
        os.makedirs(args.report_out, exist_ok=True)
        qm = [q for q in data.get("quota_master", []) if int(q.get("include_in_sum") or 0) == 1]
        lines = [
            f"# 全国 QFLP / QDLP / QDII 试点情报日报｜{as_of}",
            "",
            f"批次 {data['meta']['batch_id']} · 数据截至 {as_of}（北京时间 02:57 云端自动更新）",
            "", "## 今日速览",
            f"- 政策 {len(data.get('policies', []))} 条、案例 {len(data.get('cases', []))} 起、主体 {len(data.get('entities', []))} 条、来源 {len(data.get('sources', []))} 个。",
            f"- 地区批复总额度（按 quota_scope_key 去重）：{len(qm)} 地区合计 {data['meta'].get('quota_master_total_usd_100m')} 亿美元（≈ ¥{data['meta'].get('quota_master_total_cny_100m')} 亿元）；QDII 不并入。",
            f"- 待核验汇总：{data['meta'].get('pending_verification_count', 0)} 条（明细不入公开分发）。",
            "", "## 地区批复总额度",
        ]
        for q in sorted(qm, key=lambda x: -float(x.get("quota_usd_100m") or 0)):
            lines.append(f"- {q.get('city_name')} {q.get('pilot_type')}：{q.get('quota_usd_100m')} 亿美元（{q.get('quota_type')}，截至 {q.get('quota_as_of_date')}）")
        lines += ["", "## 免责声明", data["meta"].get("disclaimer", "基于公开信息整理，不构成投资建议。")]
        with open(os.path.join(args.report_out, f"{as_of}.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    print(json.dumps({"as_of": as_of, "files": len(os.listdir(os.path.join(out, "data"))) + 4,
                      "quota_regions": len(qm)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
