# -*- coding: utf-8 -*-
"""从全国行政区划码表生成每日扫描用的全量地级市配置。

数据源：data/cities_national.json（34 省级 / 341 地级市，GB/T 2260 4 位码）。
已有 92 市的增强字段（region / pilot_types / key_districts / official_domains）原样保留，
其余地级市按所属省份补齐区域与默认试点类型。
"""
import copy
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "pipeline", "config", "cities.json")

REGION_BY_PROV = {
    "北京市": "华北", "天津市": "华北", "河北省": "华北", "山西省": "华北", "内蒙古自治区": "华北",
    "辽宁省": "东北", "吉林省": "东北", "黑龙江省": "东北",
    "上海市": "华东", "江苏省": "华东", "浙江省": "华东", "安徽省": "华东",
    "福建省": "华东", "江西省": "华东", "山东省": "华东", "中国台湾": "华东",
    "河南省": "华中", "湖北省": "华中", "湖南省": "华中",
    "广东省": "华南", "广西壮族自治区": "华南", "海南省": "华南", "中国香港": "华南", "中国澳门": "华南",
    "重庆市": "西南", "四川省": "西南", "贵州省": "西南", "云南省": "西南", "西藏自治区": "西南",
    "陕西省": "西北", "甘肃省": "西北", "青海省": "西北", "宁夏回族自治区": "西北", "新疆维吾尔自治区": "西北",
}
PROVINCE_ALIAS = {
    "台湾省": "中国台湾", "香港特别行政区": "中国香港", "澳门特别行政区": "中国澳门",
    "广西": "广西壮族自治区", "宁夏": "宁夏回族自治区", "新疆": "新疆维吾尔自治区",
    "西藏": "西藏自治区", "内蒙古": "内蒙古自治区",
}
SPECIAL_PILOT = {
    "3100": ["QFLP", "QDLP", "QDII", "QDIE"],
    "1101": ["QFLP", "QDLP", "QDII"],
    "1200": ["QFLP", "QDLP", "QDII"],
    "5000": ["QFLP", "QDLP", "QDII"],
    "4403": ["QFLP", "QDII", "QDIE"],
}


def main():
    national = json.load(open(os.path.join(ROOT, "data", "cities_national.json"), encoding="utf-8"))
    old = json.load(open(CONFIG, encoding="utf-8"))
    by_code = {str(c.get("city_code", "")): c for c in old.get("cities", [])}

    cities = []
    for prov in national["provinces"]:
        pname = PROVINCE_ALIAS.get(prov["name"], prov["name"])
        region = REGION_BY_PROV.get(pname, "全国")
        for c in prov["cities"]:
            code = str(c["code"])
            if code in by_code:
                item = copy.deepcopy(by_code[code])
                item["province"] = pname
                item["region"] = item.get("region") or region
            else:
                item = {
                    "city_code": code,
                    "city_name": c["name"],
                    "province": pname,
                    "region": region,
                    "pilot_types": SPECIAL_PILOT.get(code, ["QFLP"]),
                    "key_districts": [],
                    "official_domains": [],
                }
            cities.append(item)

    out = dict(old)
    out["version"] = "2.0"
    out["as_of"] = national.get("as_of", "2026-12-30")
    out["description"] = (
        "全国 34 省级 / 341 地级市全量扫描清单（GB/T 2260 4 位码，来源 province-city-china v8.5.8）；"
        "每日全国通用 RSS 巡检 + 地级市分片定向巡检"
    )
    out["city_table_source"] = "data/cities_national.json"
    out["cities"] = cities
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps({
        "cities": len(cities),
        "preserved_enriched": sum(1 for c in cities if c["city_code"] in by_code),
        "added": sum(1 for c in cities if c["city_code"] not in by_code),
        "regions": sorted({c["region"] for c in cities}),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
