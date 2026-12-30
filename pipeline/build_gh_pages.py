# -*- coding: utf-8 -*-
"""组装可直接推送到 GitHub 仓库根目录的静态站点产物。

输出目录：qflp-intel/gh-pages/
- index.html            桌面版工作台（自包含）
- mobile.html           零服务器随身版（供线上下载离线单文件）
- data/latest.json      结构化数据
- data/T01..T09.csv     九张表
- .nojekyll             禁用 Jekyll 处理
- README.md             仓库说明与公开数据免责声明

部署方式：GitHub 仓库 Settings → Pages → Source: Deploy from a branch → main / root。
"""
import json
import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(ROOT)
OUT = os.path.join(ROOT, "gh-pages")

MAIN_HTML = os.path.join(WS, "全国QFLP-QDLP-QDII试点情报-工作台.html")
MOBILE_HTML = os.path.join(WS, "全国QFLP-QDLP-QDII试点情报-随身版.html")

README = """# 全国 QFLP / QDLP / QDII 试点情报工作台

每日 03:00（UTC+8）自动更新的公开情报静态站点，由 AI 工作台搭建专家团生成。

## 入口

- `index.html`：桌面版工作台（左功能、右结果，含政策额度、落地案例、LP/GP/被投企业主体明细、来源证据链）
- `mobile.html`：零服务器手机/微信随身版，下载后单文件离线打开，0 外链、0 网络请求
- `data/latest.json`：结构化数据
- `data/T01..T09.csv`：九张数据表

## 数据口径

- 仅收录公开政策文件、官方披露、公开报道与公开公众号文章，每条记录带来源链接与核验状态。
- 核验分级：V1/V2 → 已核验；V3 → 待核验；V4 → 存疑；V5 → 已撤回。V3/V4 不进入对外分发。
- 可加总城市额度仅限「总额度/试点总额度」+ 现行有效 + 已核验 + `is_aggregatable=1`。
- QDII 额度由国家外汇管理局按机构核准，不按城市分配，绝不并入城市政策额度合计。
- 金额原值单位统一为亿美元/亿元，原文万元/万美元须先 ÷10000 再录入。
- 涨跌色遵循国内金融惯例：涨红 `#C6362F`、跌绿 `#16825A`。

## 免责声明

本工作台基于公开信息整理，不构成投资建议，具体以监管部门与官方文件为准。

## 更新方式

本地每日 03:00 自动化任务执行采集 → 核验 → 结构化入库 → 重建 `gh-pages/` → 通过 GitHub Contents API 同步至本仓库 main 分支；
GitHub Pages 配置为 Deploy from a branch (main / root)，每次文件更新后自动重新发布。
"""


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)

    for src, name in ((MAIN_HTML, "index.html"), (MOBILE_HTML, "mobile.html")):
        if not os.path.exists(src):
            raise FileNotFoundError(src)
        shutil.copy2(src, os.path.join(OUT, name))

    shutil.copy2(os.path.join(ROOT, "data", "latest.json"), os.path.join(OUT, "data", "latest.json"))
    csvs = [f for f in os.listdir(os.path.join(ROOT, "data")) if f.startswith("T") and f.endswith(".csv")]
    for f in sorted(csvs):
        shutil.copy2(os.path.join(ROOT, "data", f), os.path.join(OUT, "data", f))

    with open(os.path.join(OUT, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8") as f:
        f.write(README)

    files = []
    for dirpath, _, filenames in os.walk(OUT):
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            files.append({"path": os.path.relpath(p, OUT).replace("\\", "/"), "bytes": os.path.getsize(p)})
    print(json.dumps({"out": OUT, "count": len(files), "files": sorted(files, key=lambda x: x["path"])}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
