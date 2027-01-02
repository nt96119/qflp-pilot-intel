# -*- coding: utf-8 -*-
"""把本地 data/latest.json 的增量补采记录对齐到云端 pipeline/baseline/latest.json。

避免 GitHub Actions 每日按旧基线覆盖掉本地补采的历史案例。
按主键（source_id / case_id / detail_id）幂等补齐，只追加、不改动既有记录。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL = os.path.join(ROOT, "data", "latest.json")
BASELINE = os.path.join(ROOT, "pipeline", "baseline", "latest.json")
KEYS = [("sources", "source_id"), ("cases", "case_id"), ("entities", "detail_id")]


def main():
    local = json.load(open(LOCAL, encoding="utf-8"))
    base = json.load(open(BASELINE, encoding="utf-8"))
    added = {}
    for section, key in KEYS:
        seen = {r.get(key) for r in base.get(section, [])}
        n = 0
        for r in local.get(section, []):
            if r.get(key) not in seen:
                base.setdefault(section, []).append(r)
                seen.add(r.get(key))
                n += 1
        added[section] = n
    with open(BASELINE, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, indent=2)
    print(json.dumps({
        "added": added,
        "baseline_cases": len(base["cases"]),
        "baseline_sources": len(base["sources"]),
        "baseline_entities": len(base["entities"]),
        "nantong_cases": sum(1 for c in base["cases"] if c.get("city_code") == "3206"),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
