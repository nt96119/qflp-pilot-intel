# -*- coding: utf-8 -*-
import json, os
ROOT = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(ROOT,"data","latest.json"), encoding="utf-8"))
m=D["meta"]; S={s["source_id"]:s for s in D["sources"]}
pol, cas, ent, chg = D["policies"], D["cases"], D["entities"], D["changes"]
vp=[x for x in pol if x["verification_status"]=="已核验"]
vc=[x for x in cas if x["verification_status"]=="已核验"]
pend=[x for x in pol+cas+ent if x["verification_status"]!="已核验"]
agg=sum(float(x["quota_cny_100m"]) for x in pol if str(x["is_aggregatable"])=="1" and x["quota_cny_100m"]!="")
aggu=sum(float(x["quota_usd_100m"]) for x in pol if str(x["is_aggregatable"])=="1" and x["quota_usd_100m"]!="")
disclosed=[x for x in cas if x["fund_size_cny_100m"]!=""]
dsum=sum(float(x["fund_size_cny_100m"]) for x in disclosed)
src=lambda sid: S.get(sid,{}).get("source_url","")
cityc=len(set(x["city_code"] for x in pol if x["policy_status"]=="现行有效"))

lines=[
 f"# 全国 QFLP / QDLP / QDII 试点情报日报｜{m['as_of']}",
 "",
 f"> 数据截止 {m['generated_at']}（首次基线建库，批次 {m['batch_id']}）｜核验图例：V1/V2 已核验 / V3 待核验 / V4 存疑 / V5 已撤回",
 f"> 汇率 1 USD = {m['fx_rate']} CNY（{m['fx_date']}，中国外汇交易中心中间价）",
 "",
 "## 今日速览",
 f"- 现行有效政策 {len([x for x in pol if x['policy_status']=='现行有效'])} 条，覆盖 {cityc} 个试点城市；可加总城市额度 **¥ {agg:.2f} 亿元**（≈ USD {aggu:.2f} 亿，仅青岛 QDLP 30 亿美元试点总额度满足可加总口径）。",
 f"- 落地案例 {len(cas)} 起（已核验 {len(vc)} 起，待核验 {len(cas)-len(vc)} 起）；已披露规模合计 **¥ {dsum:.2f} 亿元**（{len(cas)-len(disclosed)} 起未披露规模，未计入）。",
 f"- 主体明细 {len(ent)} 条：GP 管理人 {len(set(x['entity_name'] for x in ent if x['role']=='GP管理人'))} 家、LP/基石 LP {len(set(x['entity_name'] for x in ent if x['role'].startswith('LP')))} 家、被投企业/标的 {len(set(x['entity_name'] for x in ent if x['role']=='被投企业'))} 家；待核验 {len(pend)} 条。",
 "",
 "## 一、政策与规则变更",
]
for x in vp:
    if x["issue_date"] >= "2026-04-01":
        lines.append(f"- **{x['city_name']} · {x['pilot_type']}** {x['policy_title']}{('（'+x['policy_doc_no']+'）') if x['policy_doc_no'] else ''}，{x['issue_date']} 发布，{x['policy_status']}。{x['quota_scope_note'][:160]}{'…' if len(x['quota_scope_note'])>160 else ''} [来源]({x['source_url']})")
lines += ["", "## 二、额度变动", ""]
for x in chg:
    lines.append(f"- **{x['announcement_date']} · {x['pilot_type']} · {x['change_type']}**：{x['change_reason']} [来源]({x['source_url']})")
lines += ["", "## 三、新增落地案例与主体明细", ""]
for x in vc:
    es = [e for e in ent if e["case_id"]==x["case_id"]]
    size_txt = ((x['fund_size_original_currency'] or '') + ' ' + str(x['fund_size_original_value']) + ' 亿') if x['fund_size_original_value'] not in ('', None) else '规模未披露'
    lines.append(f"- **{x['announced_date']} · {x['city_name']} · {x['pilot_type']}** {x['case_name']}｜{size_txt}｜{x['stage']} [来源]({x['source_url']})")
    ent_txt = '、'.join(e['entity_name'] + '（' + e['role'] + '）' for e in es) if es else '公开披露未列明'
    lines.append("  - 主体：" + ent_txt)
lines += ["", "## 四、待核观察（内部参考，不对外分发）", ""]
for x in pend:
    lines.append(f"- [{x['verification_status']}] {x.get('policy_title') or x.get('case_name') or x.get('entity_name')}（{x.get('city_name','')}） [来源]({x['source_url']})")
lines += ["", "## 五、异常与来源说明",
 f"共登记 {len(D['sources'])} 个公开来源：A-官方原文 {len([s for s in D['sources'] if s['credibility_level'].startswith('A')])} 个、B-权威转载 {len([s for s in D['sources'] if s['credibility_level'].startswith('B')])} 个、C-一般媒体 {len([s for s in D['sources'] if s['credibility_level'].startswith('C')])} 个。首次基线由公开渠道人工核验建库；次日起每日 03:00 自动采集、去重核验并生成当日快照与日报。",
 "", f"免责声明：{m['disclaimer']}", ""]
open(os.path.join(ROOT,"report",f"{m['as_of']}.md"),"w",encoding="utf-8").write("\n".join(lines))

wx=[
 "# 公众号排版稿｜全国 QFLP / QDLP / QDII 试点情报日报（2026-12-30）",
 "",
 "## 标题候选（≤32字）",
 "1. 全国QFLP/QDLP/QDII试点速览：12条政策、14起落地案例",
 "2. 跨境基金试点周度观察：前海9亿美元总量管理与QDII再扩容",
 "3. QFLP落地谁在出资？从安博、力拓到丰隆星河的公开案例透视",
 "",
 "## 摘要（≤120字）",
 "基于政府/监管官网与公开披露整理全国QFLP、QDLP、QDII试点政策、额度与落地案例，逐条标注来源与核验状态，附GP/LP/被投企业公开明细。",
 "",
 "## 正文（仅已核验内容）",
 "",
 "### 一句话速览",
 f"截至 {m['as_of']}，已核验现行有效政策 {len(vp)} 条、落地案例 {len(vc)} 起，可加总城市额度 ¥ {agg:.2f} 亿元（QDII 机构额度不计入城市合计）。",
 "",
 "### 政策与额度要点",
 "- 上海：沪府办发〔2026〕8号提出持续优化QFLP试点、完善主体设立「一口受理」，提高QDLP试点额度使用效率、促进额度循环利用。",
 "- 陕西自贸试验区：陕金办发〔2026〕35号明确联合会商逐家核定试点额度、境外机构投资者净资产不低于500万美元等值且单笔不低于100万美元等值。",
 "- 青岛：QDLP对外投资试点总额度30亿美元，实行余额管理（当前唯一进入城市可加总口径的已核验额度）。",
 "- 天津滨海新区：试点覆盖五大开发区，不设硬性资产规模或出资门槛，资格认定原则上5个工作日内答复；2026年1—9月QFLP基金实缴规模9.2亿美元。",
 "- QDII：国家外汇管理局2026年8月末累计批准额度1830.09亿美元，196家机构，较3月末新增68.4亿美元（按机构核准，非城市额度）。",
 "",
 "### 代表落地案例与主体",
 "- 北京安博股权投资基金：2026年3月26日中基协备案，QFLP试点额度20亿元；GP 安博(北京)私募基金管理有限公司，发起方安博(Prologis)，投向物流基础设施。",
 "- 陕西力拓信新科创基金：外资总规模2500万美元，力拓集团与中信投资控股联合设立，下层主基金由中信私募基金管理有限公司管理，产业方含陕投集团。",
 "- 上海丰隆星河5亿元QFLP：注资上海科创中心股权投资基金，重点投向集成电路、生物医药、人工智能。",
 "- 天津拾象投资合伙企业：认缴15.1亿元并全额实缴，投向人工智能大模型；天津砺思星域认缴50亿元投向高科技。",
 "",
 "### 需人工复核的敏感表述清单",
 "1. 前海「9亿美元总量管理额度、使用率近五成」为单源权威媒体转述，待官方原文印证，本期稿件不采纳为正式数字。",
 "2. 单源报道的长沙蓝海启航壹号、科勒资本无锡项目、信嘉(嘉兴)基金、汇丰中国QDLP托管均标「待核验」，不写入对外稿。",
 "3. 不出现「唯一/首家/最大/首批获批」等绝对化表述，除非官方原文明确；本文「北京2026年首只QFLP」及「首家新设外资公募获批QDII资格」均有官方或多家权威来源支持，发布前请再次核对。",
 "4. 不写收益承诺、不荐基；引用公开报道须保留原文链接与署名。",
 "",
 "## 发布流程",
 "AI 起草 → 内容编辑复核 → 发布负责人确认 → 人工在公众号后台发布；系统不自动群发。",
 "",
 f"免责声明：{m['disclaimer']}", ""
]
open(os.path.join(ROOT,"wechat",f"{m['as_of']}.md"),"w",encoding="utf-8").write("\n".join(wx))
log=f"""[{m['generated_at']}] INFO batch={m['batch_id']} trigger=manual_baseline status=success
  policies={len(pol)} cases={len(cas)} entities={len(ent)} sources={len(D['sources'])} changes={len(chg)}
  pending_verification={len(pend)} fx_rate={m['fx_rate']} fx_date={m['fx_date']}
  distribution=generate_only_no_auto_publish (G1-G6 gates active)
  note=首次基线建库；自 2026-12-31 03:00 起由定时任务自动更新
"""
open(os.path.join(ROOT,"logs",f"{m['as_of']}.log"),"w",encoding="utf-8").write(log)
print("reports generated")
