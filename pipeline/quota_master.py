# -*- coding: utf-8 -*-
"""QDLP/QDIE 地区批复总额度主表（T10）与权威来源补充。

口径铁律（与 T06 指标字典 R1-R9 一致）：
- 仅「批复上限」+ A-官方原文 + 已核验 + 现行有效 + 非 QDII 按 quota_scope_key 去重进入合计；
- 余额管理制是额度使用方式，用布尔位表达，不是额度数值；
- 省域额度与其下市/片区不重复计入；已授予/已使用/首批/财政奖励为 display_only；
- 合计先按 USD 去重求和再乘 meta.fx_rate，禁止跨币种直接相加。
"""
from datetime import datetime, timezone, timedelta

FX = 6.7002
FX_DATE = "2026-12-29"
AS_OF = "2026-12-30"
BATCH = "BATCH-20261230-0257"
NOW = "2026-12-30 21:30:00"


def conv(val, cur):
    if val is None or cur is None:
        return (None, None)
    v = float(val)
    if cur == "USD":
        return (round(v, 4), round(v * FX, 4))
    return (round(v / FX, 4), round(v, 4))


# 新增 A 级官方原文来源（均带可追溯 URL）
EXTRA_SOURCES = [
 ("SRC-QUOTA-0001", "国家发展改革委关于政协十三届全国委员会第四次会议第0392号(财税金融类044号)提案答复的函",
  "https://www.ndrc.gov.cn/xxgk/jianyitianfuwen/qgzxwytafwgk/202112/t20211213_1307510.html",
  "政策文件", "国家发展和改革委员会", "2021-09-06", "A-官方原文", "已核验", "原文比对"),
 ("SRC-QUOTA-0002", "中国人民银行营业管理部 国家外汇管理局北京外汇管理部关于印发《关于支持北京“两区”建设提升地区跨境贸易投融资便利化水平的意见》的通知（银管发〔2022〕56号）",
  "https://www.safe.gov.cn/beijing/2022/0606/1871.html",
  "政策文件", "中国人民银行营业管理部、国家外汇管理局北京外汇管理部", "2022-05-20", "A-官方原文", "已核验", "原文比对"),
 ("SRC-QUOTA-0003", "上海合格境内有限合伙人(QDLP)试点扩容 外资资产管理行业迎来新机遇",
  "https://jrj.sh.gov.cn/QFLP185/20210427/29abf06e1f8c482c896312efd3f38785.html",
  "官方披露", "上海市地方金融管理局", "2021-04-27", "A-官方原文", "已核验", "原文比对"),
 ("SRC-QUOTA-0004", "国家外汇管理局同意在广东省开展合格境内有限合伙人(QDLP)试点",
  "https://www.safe.gov.cn/guangdong/2021/0401/1999.html",
  "监管公告", "国家外汇管理局广东省分局", "2021-04-01", "A-官方原文", "已核验", "原文比对"),
 ("SRC-QUOTA-0005", "关于《江苏省合格境内有限合伙人对外投资试点工作暂行办法》《实施细则》的政策解读",
  "https://www.jsjrb.gov.cn/art/2021/7/29/art_28_24160.html",
  "政策文件", "江苏省地方金融监督管理局", "2021-07-29", "A-官方原文", "已核验", "原文比对"),
 ("SRC-QUOTA-0006", "国新办就海南自由贸易港政策制度建立进展情况举行发布会（国家外汇管理局副局长王春英披露QDLP 50亿美元额度）",
  "https://www.customs.gov.cn/customs/xwfb34/302330/gxbjhnzymygzczdjljzqkjxfbh/index.html",
  "官方披露", "国务院新闻办公室", "2021-04-12", "A-官方原文", "已核验", "原文比对"),
 ("SRC-QUOTA-0007", "奋力书写上海国际金融中心跨境金融服务便利化新篇章（截至2025年5月末QDLP累计授予97.7亿美元、累计净汇出51.64亿美元）",
  "https://www.safe.gov.cn/shanghai/2025/0822/2315.html",
  "监管公告", "国家外汇管理局上海市分局", "2025-08-22", "A-官方原文", "已核验", "原文比对"),
 ("SRC-QUOTA-0008", "海南省地方金融监督管理局转载：海南自贸港QDLP基金合规监管若干问题（2020年12月外汇局批复50亿美元）",
  "https://jrj.hainan.gov.cn/sjrb/zxjd/202111/56362b5290164cd4bd27d5361dd52808.shtml?ddtab=true",
  "官方披露", "海南省地方金融监督管理局", "2021-11-01", "A-官方原文", "已核验", "原文比对"),
]

# T01 新增权威政策记录（补齐此前缺失的地区总额度政策）
EXTRA_POLICIES = [
 dict(record_id="POL-QUOTA-3100-QDLP-20210427", city_name="上海市", city_code="3100", region="华东",
      pilot_type="QDLP", policy_title="上海QDLP试点扩容至100亿美元总额度", policy_doc_no="国家外汇管理局批复（上海市地方金融管理局披露）",
      issuing_authority="国家外汇管理局、上海市地方金融管理局", issue_date="2021-04-27", effective_date="2021-04-27",
      policy_status="现行有效", quota_original_value=100, quota_original_currency="USD", quota_type="总额度",
      quota_scope_note="2021年4月新增50亿美元、QDLP试点总额度达100亿美元；国家发改委2021-09-06答复函交叉印证；累计授予97.7亿/累计净汇出51.64亿为子口径不叠加",
      is_aggregatable=1, source_id="SRC-QUOTA-0003", verification_status="已核验", data_quality_flag="独立政策"),
 dict(record_id="POL-QUOTA-1101-QDLP-20220520", city_name="北京市", city_code="1101", region="华北",
      pilot_type="QDLP", policy_title="关于支持北京“两区”建设提升地区跨境贸易投融资便利化水平的意见（提高QDLP试点额度至100亿美元）",
      policy_doc_no="银管发〔2022〕56号", issuing_authority="中国人民银行营业管理部、国家外汇管理局北京外汇管理部",
      issue_date="2022-05-20", effective_date="2022-05-20", policy_status="现行有效",
      quota_original_value=100, quota_original_currency="USD", quota_type="试点总额度",
      quota_scope_note="原文明确「提高合格境内有限合伙人(QDLP)试点额度至100亿美元」；国家发改委2021-09-06答复函交叉印证",
      is_aggregatable=1, source_id="SRC-QUOTA-0002", verification_status="已核验", data_quality_flag="独立政策"),
 dict(record_id="POL-QUOTA-4600-QDLP-20201201", city_name="海南省", city_code="4600", region="华南",
      pilot_type="QDLP", policy_title="国家外汇管理局批复海南自由贸易港QDLP对外投资试点50亿美元额度",
      policy_doc_no="银发〔2021〕84号 / 国家外汇管理局批复", issuing_authority="国家外汇管理局、海南省地方金融监督管理局",
      issue_date="2020-12-01", effective_date="2021-04-08", policy_status="现行有效",
      quota_original_value=50, quota_original_currency="USD", quota_type="基础额度（可增发）",
      quota_scope_note="海南全省省域基础额度50亿美元，每年可按一定规则向其增发；海口/三亚/儋州同引省级办法不得重复计入",
      is_aggregatable=1, source_id="SRC-QUOTA-0006", verification_status="已核验", data_quality_flag="独立政策"),
 dict(record_id="POL-QUOTA-3200-QDLP-20210325", city_name="江苏省", city_code="3200", region="华东",
      pilot_type="QDLP", policy_title="国家外汇管理局批复江苏省开展QDLP对外投资试点（50亿美元）及《暂行办法》政策解读",
      policy_doc_no="国家外汇管理局批复（2021-03-25）", issuing_authority="国家外汇管理局、江苏省地方金融监督管理局",
      issue_date="2021-03-25", effective_date="2021-07-20", policy_status="现行有效",
      quota_original_value=50, quota_original_currency="USD", quota_type="试点总额度",
      quota_scope_note="江苏全省省域总额度50亿美元，南京/常州/扬州/泰州等市不重复计入；总量控制、余额管理",
      is_aggregatable=1, source_id="SRC-QUOTA-0005", verification_status="已核验", data_quality_flag="独立政策"),
 dict(record_id="POL-QUOTA-4400-QDLP-20210401", city_name="广东省", city_code="4400", region="华南",
      pilot_type="QDLP", policy_title="国家外汇管理局同意在广东省（不含深圳）开展QDLP对外投资试点（50亿美元）",
      policy_doc_no="国家外汇管理局广东省分局公告", issuing_authority="国家外汇管理局广东省分局、广东省人民政府",
      issue_date="2021-04-01", effective_date="2021-11-01", policy_status="现行有效",
      quota_original_value=50, quota_original_currency="USD", quota_type="试点总额度",
      quota_scope_note="官方明确「广东省（不含深圳）」总额度50亿美元；广州/珠海/横琴/南沙/佛山/东莞引用同一批复不得重复计入；深圳QDIE 100亿美元独立核算",
      is_aggregatable=1, source_id="SRC-QUOTA-0004", verification_status="已核验", data_quality_flag="独立政策"),
]

# T01 既有记录的权威额度回填（不新增重复政策行）
POLICY_QUOTA_META = {
 "POL-HIST-4403-QDIE-20141201": dict(
     quota_original_value=100, quota_original_currency="USD", quota_type="总额度",
     quota_measure="批复上限", quota_scope_key="QDIE-SZ-202012-100USD", canonical_quota_id="QDIE-SZ-202012-100USD",
     quota_as_of_date="2021-09-06", region_level="城市", coverage_scope="深圳市（QDIE制度，非QDLP）",
     balance_management=0, annual_topup_allowed=0, display_only=0, exclude_reason="",
     quota_scope_note="深圳为QDIE制度；2020年底经外汇局批准扩容至100亿美元（国家发改委2021-09-06答复函、深金监函〔2021〕1254号）；与广东省不含深圳50亿美元互斥，不新增重复记录"),
 "POL-HIST-5000-QDLP-20210705": dict(
     quota_measure="批复上限", quota_scope_key="QDLP-CQ-202012-50USD", canonical_quota_id="QDLP-CQ-202012-50USD",
     quota_as_of_date="2021-09-06", region_level="城市", coverage_scope="重庆市",
     balance_management=1, annual_topup_allowed=0, display_only=0, exclude_reason=""),
 "POL-3702-QDLP-2021001": dict(
     quota_measure="批复上限", quota_scope_key="QDLP-QD-202103-30USD", canonical_quota_id="QDLP-QD-202103-30USD",
     quota_as_of_date="2021-09-06", region_level="城市", coverage_scope="青岛市",
     balance_management=1, annual_topup_allowed=0, display_only=0, exclude_reason=""),
 "POL-QUOTA-3100-QDLP-20210427": dict(
     quota_measure="批复上限", quota_scope_key="QDLP-SH-202104-100USD", canonical_quota_id="QDLP-SH-202104-100USD",
     quota_as_of_date="2021-09-06", region_level="城市", coverage_scope="上海市",
     balance_management=1, annual_topup_allowed=0, display_only=0, exclude_reason=""),
 "POL-QUOTA-1101-QDLP-20220520": dict(
     quota_measure="批复上限", quota_scope_key="QDLP-BJ-202012-100USD", canonical_quota_id="QDLP-BJ-202012-100USD",
     quota_as_of_date="2022-05-20", region_level="城市", coverage_scope="北京市",
     balance_management=1, annual_topup_allowed=0, display_only=0, exclude_reason=""),
 "POL-QUOTA-4600-QDLP-20201201": dict(
     quota_measure="批复上限", quota_scope_key="QDLP-HAINAN-PROV-202012-50USD", canonical_quota_id="QDLP-HAINAN-PROV-202012-50USD",
     quota_as_of_date="2021-09-06", region_level="省域", coverage_scope="海南全省（海口/三亚/儋州共用同一批复）",
     balance_management=1, annual_topup_allowed=1, display_only=0, exclude_reason=""),
 "POL-QUOTA-3200-QDLP-20210325": dict(
     quota_measure="批复上限", quota_scope_key="QDLP-JS-PROV-202103-50USD", canonical_quota_id="QDLP-JS-PROV-202103-50USD",
     quota_as_of_date="2021-09-06", region_level="省域", coverage_scope="江苏全省（南京/常州/扬州/泰州共用同一批复）",
     balance_management=1, annual_topup_allowed=0, display_only=0, exclude_reason=""),
 "POL-QUOTA-4400-QDLP-20210401": dict(
     quota_measure="批复上限", quota_scope_key="QDLP-GD-EXSZ-202103-50USD", canonical_quota_id="QDLP-GD-EXSZ-202103-50USD",
     quota_as_of_date="2021-09-06", region_level="省域", coverage_scope="广东省（不含深圳；广州/珠海/横琴/南沙/佛山/东莞共用同一批复）",
     balance_management=1, annual_topup_allowed=0, display_only=0, exclude_reason=""),
 "POL-3100-QDLP-2013001": dict(
     quota_type="历史首批额度", quota_measure="已授予", quota_scope_key="QDLP-SH-201306-3USD",
     canonical_quota_id="QDLP-SH-202104-100USD", quota_as_of_date="2013-06-01",
     region_level="城市", coverage_scope="上海市（2013年首批6家机构）", balance_management=0,
     annual_topup_allowed=0, display_only=1, exclude_reason="历史首批/包含于100亿批复上限"),
 "POL-4403-QFLP-2026002": dict(
     quota_type="财政奖励", quota_measure="非额度", quota_scope_key="GRANT-FT-202601-100CNY",
     canonical_quota_id="", quota_as_of_date="2026-01-07", region_level="片区",
     coverage_scope="深圳市福田区", balance_management=0, annual_topup_allowed=0,
     display_only=1, exclude_reason="财政奖励非试点额度"),
 "POL-3100-QFLP-2026002": dict(
     quota_type="财政奖励", quota_measure="非额度", quota_scope_key="GRANT-HP-202609-300CNY",
     canonical_quota_id="", quota_as_of_date="2026-09-30", region_level="片区",
     coverage_scope="上海市黄浦区", balance_management=0, annual_topup_allowed=0,
     display_only=1, exclude_reason="财政奖励非试点额度"),
}

# T10 主表：8 条批复上限（合计 530 亿美元）+ 3 条 A 级子口径仅展示行
_QUOTA_ROWS = [
 dict(quota_id="QDLP-SH-202104-100USD", quota_scope_key="QDLP-SH-202104-100USD",
      city_code="3100", city_name="上海市", region="华东", region_level="城市",
      coverage_scope="上海市", pilot_type="QDLP", quota_type="总额度", quota_measure="批复上限",
      quota_original_value=100, quota_original_currency="USD", quota_as_of_date="2021-09-06",
      balance_management=1, annual_topup_allowed=0, canonical_policy_record_id="POL-QUOTA-3100-QDLP-20210427",
      source_id="SRC-QUOTA-0003", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对+发改委答复函交叉印证", include_in_sum=1, display_only=0, exclude_reason="",
      note="2021年4月新增50亿美元至总额100亿美元；累计授予97.7亿/净汇出51.64亿为子口径，不叠加"),
 dict(quota_id="QDLP-BJ-202012-100USD", quota_scope_key="QDLP-BJ-202012-100USD",
      city_code="1101", city_name="北京市", region="华北", region_level="城市",
      coverage_scope="北京市", pilot_type="QDLP", quota_type="试点总额度", quota_measure="批复上限",
      quota_original_value=100, quota_original_currency="USD", quota_as_of_date="2022-05-20",
      balance_management=1, annual_topup_allowed=0, canonical_policy_record_id="POL-QUOTA-1101-QDLP-20220520",
      source_id="SRC-QUOTA-0002", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对+发改委答复函交叉印证", include_in_sum=1, display_only=0, exclude_reason="",
      note="银管发〔2022〕56号明确提高QDLP试点额度至100亿美元"),
 dict(quota_id="QDIE-SZ-202012-100USD", quota_scope_key="QDIE-SZ-202012-100USD",
      city_code="4403", city_name="深圳市", region="华南", region_level="城市",
      coverage_scope="深圳市（QDIE制度）", pilot_type="QDIE", quota_type="总额度", quota_measure="批复上限",
      quota_original_value=100, quota_original_currency="USD", quota_as_of_date="2021-09-06",
      balance_management=0, annual_topup_allowed=0, canonical_policy_record_id="POL-HIST-4403-QDIE-20141201",
      source_id="SRC-HIST-0003", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对+发改委答复函交叉印证", include_in_sum=1, display_only=0, exclude_reason="",
      note="深圳为QDIE而非QDLP；2020年底扩容至100亿美元；纯QDLP口径须剔除本行"),
 dict(quota_id="QDLP-HAINAN-PROV-202012-50USD", quota_scope_key="QDLP-HAINAN-PROV-202012-50USD",
      city_code="4600", city_name="海南省", region="华南", region_level="省域",
      coverage_scope="海南全省（海口/三亚/儋州共用）", pilot_type="QDLP", quota_type="基础额度（可增发）",
      quota_measure="批复上限", quota_original_value=50, quota_original_currency="USD",
      quota_as_of_date="2021-09-06", balance_management=1, annual_topup_allowed=1,
      canonical_policy_record_id="POL-QUOTA-4600-QDLP-20201201",
      source_id="SRC-QUOTA-0006", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对+发改委答复函交叉印证", include_in_sum=1, display_only=0, exclude_reason="",
      note="省域基础额度，每年可按规则增发；以最近一次官方批复为准；市/片区不重复计入"),
 dict(quota_id="QDLP-CQ-202012-50USD", quota_scope_key="QDLP-CQ-202012-50USD",
      city_code="5000", city_name="重庆市", region="西南", region_level="城市",
      coverage_scope="重庆市", pilot_type="QDLP", quota_type="试点总额度", quota_measure="批复上限",
      quota_original_value=50, quota_original_currency="USD", quota_as_of_date="2021-09-06",
      balance_management=1, annual_topup_allowed=0, canonical_policy_record_id="POL-HIST-5000-QDLP-20210705",
      source_id="SRC-HIST-0019", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对+发改委答复函交叉印证", include_in_sum=1, display_only=0, exclude_reason="",
      note="2020-12-28外汇局批复50亿美元试点总额度，余额管理、可循环使用"),
 dict(quota_id="QDLP-JS-PROV-202103-50USD", quota_scope_key="QDLP-JS-PROV-202103-50USD",
      city_code="3200", city_name="江苏省", region="华东", region_level="省域",
      coverage_scope="江苏全省（南京/常州/扬州/泰州共用）", pilot_type="QDLP", quota_type="试点总额度",
      quota_measure="批复上限", quota_original_value=50, quota_original_currency="USD",
      quota_as_of_date="2021-09-06", balance_management=1, annual_topup_allowed=0,
      canonical_policy_record_id="POL-QUOTA-3200-QDLP-20210325",
      source_id="SRC-QUOTA-0005", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对+发改委答复函交叉印证", include_in_sum=1, display_only=0, exclude_reason="",
      note="2021-03-25外汇局批复省域总额度50亿美元；总量控制、余额管理"),
 dict(quota_id="QDLP-GD-EXSZ-202103-50USD", quota_scope_key="QDLP-GD-EXSZ-202103-50USD",
      city_code="4400", city_name="广东省", region="华南", region_level="省域",
      coverage_scope="广东省（不含深圳；广州/珠海/横琴/南沙/佛山/东莞共用）", pilot_type="QDLP",
      quota_type="试点总额度", quota_measure="批复上限", quota_original_value=50,
      quota_original_currency="USD", quota_as_of_date="2021-09-06",
      balance_management=1, annual_topup_allowed=0, canonical_policy_record_id="POL-QUOTA-4400-QDLP-20210401",
      source_id="SRC-QUOTA-0004", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对+发改委答复函交叉印证", include_in_sum=1, display_only=0, exclude_reason="",
      note="官方明确不含深圳；横琴在省统筹下可单独申请增发，未公开具体数额"),
 dict(quota_id="QDLP-QD-202103-30USD", quota_scope_key="QDLP-QD-202103-30USD",
      city_code="3702", city_name="青岛市", region="华东", region_level="城市",
      coverage_scope="青岛市", pilot_type="QDLP", quota_type="试点总额度", quota_measure="批复上限",
      quota_original_value=30, quota_original_currency="USD", quota_as_of_date="2021-09-06",
      balance_management=1, annual_topup_allowed=0, canonical_policy_record_id="POL-3702-QDLP-2021001",
      source_id="SRC-20261230-0007", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对+发改委答复函交叉印证", include_in_sum=1, display_only=0, exclude_reason="",
      note="外汇局批复青岛市QDLP对外投资试点总额度30亿美元，余额管理"),
 # 以下为 A 级已核验但仅展示、不进合计的子口径
 dict(quota_id="QDLP-SH-GRANTED-202505", quota_scope_key="QDLP-SH-GRANTED-202505",
      city_code="3100", city_name="上海市", region="华东", region_level="城市",
      coverage_scope="上海市", pilot_type="QDLP", quota_type="累计授予额度", quota_measure="已授予",
      quota_original_value=97.7, quota_original_currency="USD", quota_as_of_date="2025-05-31",
      balance_management=1, annual_topup_allowed=0, canonical_policy_record_id="POL-QUOTA-3100-QDLP-20210427",
      source_id="SRC-QUOTA-0007", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对", include_in_sum=0, display_only=1,
      exclude_reason="子口径重叠：已授予额度包含于100亿美元批复上限",
      note="截至2025年5月末，上海QDLP管理企业66家、累计授予额度97.7亿美元"),
 dict(quota_id="QDLP-SH-NETOUT-202505", quota_scope_key="QDLP-SH-NETOUT-202505",
      city_code="3100", city_name="上海市", region="华东", region_level="城市",
      coverage_scope="上海市", pilot_type="QDLP", quota_type="累计净汇出", quota_measure="已使用",
      quota_original_value=51.64, quota_original_currency="USD", quota_as_of_date="2025-05-31",
      balance_management=1, annual_topup_allowed=0, canonical_policy_record_id="POL-QUOTA-3100-QDLP-20210427",
      source_id="SRC-QUOTA-0007", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对", include_in_sum=0, display_only=1,
      exclude_reason="子口径重叠：累计净汇出为已授予额度的执行结果",
      note="截至2025年5月末，上海地区QDLP累计净汇出51.64亿美元；仅上海披露完整三口径，不做全国使用率推算"),
 dict(quota_id="QDLP-SH-FIRST-201306", quota_scope_key="QDLP-SH-FIRST-201306",
      city_code="3100", city_name="上海市", region="华东", region_level="城市",
      coverage_scope="上海市（2013年首批6家机构）", pilot_type="QDLP", quota_type="历史首批额度",
      quota_measure="已授予", quota_original_value=3, quota_original_currency="USD",
      quota_as_of_date="2013-06-01", balance_management=0, annual_topup_allowed=0,
      canonical_policy_record_id="POL-QUOTA-3100-QDLP-20210427",
      source_id="SRC-20261230-0012", credibility_level="A-官方原文", verification_status="已核验",
      verification_method="原文比对", include_in_sum=0, display_only=1,
      exclude_reason="历史首批/包含于100亿美元批复上限",
      note="2013年首批6家境外大型对冲基金公司共获3亿美元QDLP额度（每家5000万美元）"),
]

quota_master_cols = [
 "quota_id", "quota_scope_key", "city_code", "city_name", "region", "region_level", "coverage_scope",
 "pilot_type", "quota_type", "quota_measure", "quota_original_value", "quota_original_currency",
 "quota_usd_100m", "quota_cny_100m", "fx_rate", "fx_date", "quota_as_of_date",
 "balance_management", "annual_topup_allowed", "canonical_policy_record_id",
 "source_id", "source_url", "credibility_level", "verification_status", "verification_method",
 "include_in_sum", "display_only", "exclude_reason", "note", "record_status", "batch_id",
 "created_at", "updated_at",
]

EXTRA_METRICS = [
 ("M-018", "纯QDLP批复总额度", "pure_qdlp_approved_quota_usd_100m", "额度与规模",
  "A级已核验、批复上限、按quota_scope_key去重的QDLP地区总额度，不含深圳QDIE 100亿美元",
  "SUM(DISTINCT quota_scope_key → quota_usd_100m) WHERE pilot_type='QDLP' AND include_in_sum=1",
  "T10", "每日02:57", "亿美元", "USD", "KPI副值"),
 ("M-019", "仅展示不合计额度条目数", "display_only_quota_count", "额度与规模",
  "有额度数值但因口径/层级/核验原因不进合计的A级去重条目数",
  "COUNT(*) WHERE display_only=1", "T10;T01", "每日02:57", "条", "无", "明细清单卡"),
 ("M-020", "QDLP额度使用率（仅上海披露）", "shanghai_qdlp_utilization_rate", "额度与规模",
  "仅对同时披露批复上限/累计授予/累计净汇出的地区计算，当前仅上海，不做全国合计",
  "累计净汇出 ÷ 批复总额度", "T10", "按披露日", "%", "无", "三段漏斗条"),
]

EXTRA_DIMS = [
 ("额度属性", "批复上限", "批复上限", "quota_measure", 1, "", "唯一可进合计的额度属性"),
 ("额度属性", "已授予", "已授予", "quota_measure", 2, "", "批复额度的分配结果，不进合计"),
 ("额度属性", "已使用", "已使用", "quota_measure", 3, "", "批复额度的执行结果，不进合计"),
 ("额度属性", "单只上限", "单只上限", "quota_measure", 4, "", "单只基金或单个投资者上限，不进合计"),
 ("额度属性", "年度增量", "年度增量", "quota_measure", 5, "", "某年度新增额度，可能与总额度重叠"),
 ("额度属性", "非额度", "非额度", "quota_measure", 6, "", "财政奖励等非试点额度"),
 ("统计层级", "省域", "省域", "", 1, "", "省域基础/总额度，下辖市片区不重复计"),
 ("统计层级", "城市", "城市", "", 2, "", "地市级批复额度"),
 ("统计层级", "片区", "片区", "", 3, "", "片区口径，包含于所属市/省域"),
 ("统计层级", "全国机构", "全国机构", "", 4, "", "QDII按机构核准，永不并入地区合计"),
]


def build_quota_master(src_map):
    rows = []
    for q in _QUOTA_ROWS:
        s = src_map[q["source_id"]]
        usd, cny = conv(q["quota_original_value"], q["quota_original_currency"])
        rows.append({**{k: "" for k in quota_master_cols}, **q,
                     "quota_usd_100m": usd, "quota_cny_100m": cny,
                     "fx_rate": FX, "fx_date": FX_DATE,
                     "source_url": s[2], "record_status": "正常", "batch_id": BATCH,
                     "created_at": NOW, "updated_at": NOW})
    return rows


def validate_quota_master(rows, policies, fx_rate=FX):
    """R1-R9 构建期硬校验；不通过直接抛错，防止误加总。"""
    errs = []
    # R7 全表 A 级已核验
    for r in rows:
        if not str(r.get("credibility_level", "")).startswith("A-") or r.get("verification_status") != "已核验":
            errs.append(f"R7 非A级已核验: {r['quota_id']}")
        if not r.get("source_url"):
            errs.append(f"R7 缺来源URL: {r['quota_id']}")
    # R4 口径决定论 + R3 QDII 排除
    for r in rows:
        ok = (r.get("quota_measure") == "批复上限"
              and r.get("quota_type") in ("试点总额度", "总额度", "基础额度（可增发）")
              and r.get("pilot_type") in ("QDLP", "QDIE")
              and r.get("pilot_type") != "QDII"
              and int(r.get("display_only") or 0) == 0
              and float(r.get("quota_original_value") or 0) > 0)
        if int(r.get("include_in_sum") or 0) != int(ok):
            errs.append(f"R4 include_in_sum 与口径不一致: {r['quota_id']}")
    # R1 唯一额度键动态不变量
    inc = [r for r in rows if int(r.get("include_in_sum") or 0) == 1]
    keys = [r["quota_scope_key"] for r in inc]
    if len(keys) != len(set(keys)):
        errs.append("R1 quota_scope_key 在进合计行中重复")
    p_canonical = [p for p in policies if int(p.get("is_aggregatable") or 0) == 1]
    if len({p["record_id"] for p in p_canonical}) != len(p_canonical):
        errs.append("R1 T01 存在重复可加总政策")
    if len(keys) != len(p_canonical):
        errs.append(f"R1 T10 进合计数 {len(keys)} 与 T01 is_aggregatable=1 数 {len(p_canonical)} 不一致")
    if {r["canonical_policy_record_id"] for r in inc} != {p["record_id"] for p in p_canonical}:
        errs.append("R1 T10 canonical_policy_record_id 与 T01 权威记录集合不一致")
    # R5 汇率与换算一致
    for r in rows:
        exp = round(float(r["quota_original_value"]) * fx_rate, 4) if r["quota_original_currency"] == "USD" else round(float(r["quota_original_value"]) / fx_rate, 4)
        if abs(float(r["quota_cny_100m"]) - exp) > 0.0002:
            errs.append(f"R5 换算不一致: {r['quota_id']}")
        if abs(float(r["fx_rate"]) - fx_rate) > 1e-6:
            errs.append(f"R5 fx_rate 不一致: {r['quota_id']}")
    if errs:
        raise ValueError("T10 quota_master 校验失败:\n" + "\n".join(errs))
    total_usd = round(sum(float(r["quota_usd_100m"]) for r in inc), 4)
    total_cny = round(total_usd * fx_rate, 4)
    p_total = round(sum(float(p["quota_cny_100m"]) for p in p_canonical), 4)
    if abs(total_cny - p_total) > 0.01:
        raise ValueError(f"R9 T10 合计 ¥{total_cny} 与 T01 合计 ¥{p_total} 不一致")
    return {"regions": len(inc), "total_usd_100m": total_usd, "total_cny_100m": total_cny,
            "qdlp_usd_100m": round(sum(float(r["quota_usd_100m"]) for r in inc if r["pilot_type"] == "QDLP"), 4),
            "qdie_usd_100m": round(sum(float(r["quota_usd_100m"]) for r in inc if r["pilot_type"] == "QDIE"), 4),
            "display_only": sum(1 for r in rows if int(r.get("display_only") or 0) == 1)}


def beijing_today():
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
