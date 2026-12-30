# -*- coding: utf-8 -*-
"""QFLP/QDLP/QDII 情报工作台基线数据构建脚本
仅使用公开政策文件、官方披露与公开报道；每条记录带 source_id / source_url / verification_status。
"""
import csv, hashlib, json, os, sys
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import historical_cities as hist
import quota_master as qm
DATA = os.path.join(ROOT, "data")
SITE = os.path.join(ROOT, "site")
for d in (DATA, os.path.join(DATA, "changes"), os.path.join(DATA, "history"),
          os.path.join(SITE, "data"), os.path.join(SITE, "data", "history")):
    os.makedirs(d, exist_ok=True)

AS_OF = "2026-12-30"
BATCH = "BATCH-20261230-0300"
FX = 6.7002
FX_DATE = "2026-12-29"
NOW = "2026-12-30 08:45:00"

def md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()

def conv(val, cur):
    """返回 (折美元亿美元, 折人民币亿元)；原值单位必须为亿美元或亿元，原文万元/万美元须先÷10000"""
    if val is None or cur is None:
        return (None, None)
    v = float(val)
    if cur == "USD":
        return (round(v, 4), round(v * FX, 4))
    return (round(v / FX, 4), round(v, 4))

sources = [
 ("SRC-20261230-0001","上海市人民政府办公厅印发《关于深化上海全球资产管理中心建设的若干意见》的通知（沪府办发〔2026〕8号）","https://www.shanghai.gov.cn/zhengce/detail?businessId=75aaea49da7a4ca3b884e2b301308c15&siteId=0001","政策文件","上海市人民政府办公厅","2026-05-28","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0002","陕西自贸试验区开展合格境外有限合伙人(QFLP)试点办法（陕金办发〔2026〕35号）","https://fsa.shaanxi.gov.cn/sy/tzgg/202604/t20260410_3628924.html","政策文件","中共陕西省委金融委员会办公室等七部门","2026-04-08","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0003","柳州市合格境外有限合伙人试点办法（柳商规〔2026〕2号）","http://swj.liuzhou.gov.cn/zwgk/fdzdgknr/zcwj/sbjswzcfg/202607/t20260716_3773838.shtml","政策文件","柳州市商务局等6部门","2026-06-30","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0004","合格境内机构投资者(QDII)投资额度审批情况表（截至2026年3月末）","http://m.safe.gov.cn/big5/big5/www.safe.gov.cn/shenzhen/file/file/20260410/3af7dc29f0454540900b921799c7e967.pdf","监管公告","国家外汇管理局","2026-04-10","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0005","QDII额度再扩容!53家证券基金机构合计新增37.2亿美元","https://wap.eastmoney.com/a/202608303859472287.html","公开报道","东方财富网","2026-08-30","B-权威转载","已核验","双源交叉"),
 ("SRC-20261230-0006","68.4亿美元新增额度落地 QDII基金申购密集调整","http://dz.jjckb.cn/www/pages/webpage2009/html/2026-09/07/content_118489.htm","公开报道","经济参考报","2026-09-07","B-权威转载","已核验","双源交叉"),
 ("SRC-20261230-0007","国家外汇管理局批复青岛市开展QDLP对外投资试点业务","http://jrb.qingdao.gov.cn/jrdt/202111/t20211108_3784340.shtml","官方披露","青岛市地方金融管理局","2021-11-08","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0008","解码前海集聚区⑱ 壮大耐心资本,赋能新质生产力","https://www.nfnews.com/content/voApz25G6R.html","公开报道","南方新闻网（来源：深圳前海）","2026-12-01","B-权威转载","待核验","机器初筛"),
 ("SRC-20261230-0009","金融业-外商投资试点支持（QFLP一次性支持100万元）","https://qfzx.szft.gov.cn/sys/project/declaration/page/detial?id=202601071040315219194200064","政策文件","深圳市福田区企业服务平台","2026-01-07","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0010","黄浦区关于推动金融服务业高质量发展的实施办法（黄投促办规〔2026〕1号）","https://www.shanghai.gov.cn/zhengce/detail?businessId=9e94a38c-55ce-4798-b9cb-6101c541f380&siteId=0071","政策文件","上海市黄浦区投资促进办公室","2026-09-30","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0011","自贸金融创新政策赋能 优质外资基金项目加速落地滨海新区","https://www.teda.gov.cn/contents/636/118751.html","官方披露","天津经济技术开发区管委会（转载津云）","2026-12-16","B-权威转载","已核验","原文比对"),
 ("SRC-20261230-0012","海外资管机构赴上海投资指南 2026","https://www.amac.org.cn/hdjl/gjjl/202611/P020261112587333742872.pdf","行业协会","中国证券投资基金业协会等","2026-11-12","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0013","中国(上海)自贸区临港新片区跨境贸易投资高水平开放外汇管理改革试点实施细则","http://m.safe.gov.cn/big5/big5/www.safe.gov.cn/shanghai/file/file/20220129/fba76b6836cd4014ada0c7c7c5aacc2c.pdf","监管公告","国家外汇管理局上海市分局","2022-01-29","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0014","外资加仓!2026年北京市首只QFLP基金落地西城","https://peking.bjd.com.cn/content/s69c73d92e4b0687a28932c23.html","公开报道","北京日报客户端","2026-04-15","B-权威转载","已核验","双源交叉"),
 ("SRC-20261230-0015","“两区”建设加速推进:多个“首次”助力企业创新发展","https://news.qq.com/rain/a/20260417A0863000","公开报道","北京商报（腾讯新闻转载）","2026-04-17","B-权威转载","已核验","双源交叉"),
 ("SRC-20261230-0016","陕西力拓信新科创基金首批资金到账","https://m.jiemian.com/article/14493072.html","公开报道","界面新闻（来源：西咸新区）","2026-05-01","B-权威转载","已核验","双源交叉"),
 ("SRC-20261230-0017","首期资金到账 陕西省第三支QFLP试点基金进入实质性运营阶段","http://xafbapp.xiancn.com/app/template/displayTemplate/news/newsDetail/50817/7430181.html?isShare=true","公开报道","西安日报","2026-05-01","B-权威转载","已核验","双源交叉"),
 ("SRC-20261230-0018","全省首个QFLP项目落地长沙经开区","https://cswbbsg.icswb.com/h/103024/20260328/971393.html","公开报道","长沙晚报","2026-03-28","C-一般媒体","待核验","机器初筛"),
 ("SRC-20261230-0019","科勒资本无锡7亿元QFLP项目签约落地无锡高新区","http://www.chinahightech.com/yuanqu/2026-07/18/content_549496.html","公开报道","中国高新技术产业导报","2026-07-18","C-一般媒体","待核验","机器初筛"),
 ("SRC-20261230-0020","上海国资 第23期（上海丰隆星河QFLP基金落地）","https://www.gzw.sh.gov.cn/shgzw_zxzx_xxjb/20261201/ab5b1a20f86b49c1b32441cacc06bde9.html","官方披露","上海市国有资产监督管理委员会","2026-12-01","A-官方原文","已核验","双源交叉"),
 ("SRC-20261230-0021","外资加码上海科创:新加坡丰隆星河5亿元QFLP基金落地","https://gov.sohu.com/a/997576223_120933031","公开报道","投资上海（搜狐转载）","2026-03-18","C-一般媒体","待核验","机器初筛"),
 ("SRC-20261230-0022","开工、开业、签约……狮山勾勒产业升级新图景（新宏睿QFLP基金签约）","https://www.snd.gov.cn/hqqrmzf/zwxw/202609/1320be18114f46c2a861e9a69f39d12f.shtml","官方披露","苏州高新区（虎丘区）宣传部","2026-09-04","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0023","汇丰中国落地首单QDLP托管业务","https://www.stcn.com/article/search.html?keyword=%E6%B1%87%E4%B8%B0%E4%B8%AD%E5%9B%BD&search_type=news&sorter=time&uncertainty=1","公开报道","证券时报","2026-06-17","B-权威转载","待核验","机器初筛"),
 ("SRC-20261230-0024","一只债基、一张牌照、一场策略会 贝莱德公募迎来三线重构","https://funds.hexun.com/2026-09-24/225056673.html","公开报道","和讯网（观点网）","2026-09-24","B-权威转载","已核验","双源交叉"),
 ("SRC-20261230-0025","嘉兴高新集团首只QFLP基金开始“发电”","https://m.toutiao.com/article/7712024548485235200","公开报道","读嘉客户端（今日头条转载）","2026-06-01","C-一般媒体","待核验","机器初筛"),
 ("SRC-20261230-0026","关于市政协十五届五次会议第393号提案的复函（市金办函〔2026〕40号）","https://jrb.xa.gov.cn/zwgk/jytabl/2113193060704292865.html","官方披露","中共西安市委金融委员会办公室","2026-06-09","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0027","人民币市场汇价(12月29日) 100美元=670.02人民币","https://www.xinhuanet.com/20261229/feac7eee03104b6db16b43cdd9dc52d6/c.html","监管公告","中国外汇交易中心（新华网发布）","2026-12-29","A-官方原文","已核验","原文比对"),
 ("SRC-20261230-0028","上半年QDII额度大扩容,境内主体出海投资空间进一步打开","https://jrj.sh.gov.cn/ZXYW178/20260702/f50daaccdc6245c79565766396179567.html","官方披露","上海市地方金融管理局转载第一财经","2026-07-02","B-权威转载","已核验","双源交叉"),
 ("SRC-20261230-0029","证券基金机构QDII额度首破千亿美元","https://www.stcn.com/article/search.html?keyword=%E6%B1%87%E4%B8%B0%E4%B8%AD%E5%9B%BD&search_type=news&sorter=time&uncertainty=1","公开报道","证券时报","2026-08-31","B-权威转载","已核验","双源交叉"),
]
sources.extend(hist.EXTRA_SOURCES)
sources.extend(qm.EXTRA_SOURCES)
src_map = {s[0]: s for s in sources}
source_cols = ["source_id","source_name","source_url","source_type","publisher","publish_date",
               "credibility_level","verification_status","verification_method","crawl_date",
               "http_status","is_demo_data","note"]
source_rows = [{**dict(zip(source_cols[:9], s)), "crawl_date": AS_OF, "http_status": 200,
                "is_demo_data": 0, "note": ""} for s in sources]

# T01 城市试点政策与额度
p_raw = [
 dict(record_id="POL-3100-QFLP-2026001",city_name="上海市",city_code="3100",region="华东",pilot_type="QFLP",
      policy_title="关于深化上海全球资产管理中心建设的若干意见",policy_doc_no="沪府办发〔2026〕8号",
      issuing_authority="上海市人民政府办公厅",issue_date="2026-05-28",effective_date="2026-06-01",
      policy_status="现行有效",quota_original_value=None,quota_original_currency=None,quota_type="未披露",
      quota_scope_note="持续优化QFLP试点，完善主体设立“一口受理”，提升跨境投资便利化水平；未公布新增总额度",
      is_aggregatable=0,min_fund_size="",investor_threshold="",
      investment_scope="负面清单以外的境内投资活动（不含房地产企业和地方政府融资平台），可通过股权、债权等形式开展",
      source_id="SRC-20261230-0001",verification_status="已核验"),
 dict(record_id="POL-6100-QFLP-2026001",city_name="陕西自贸试验区（西安）",city_code="6100",region="西北",pilot_type="QFLP",
      policy_title="陕西自贸试验区开展合格境外有限合伙人(QFLP)试点办法",policy_doc_no="陕金办发〔2026〕35号",
      issuing_authority="中共陕西省委金融委员会办公室等七部门",issue_date="2026-04-08",effective_date="2026-04-08",
      policy_status="现行有效",quota_original_value=None,quota_original_currency=None,quota_type="未披露",
      quota_scope_note="联合会商后书面明确试点额度；试点基金注册地须在陕西自贸试验区，管理企业不作注册地限制；实行余额管理",
      is_aggregatable=0,min_fund_size="管理企业备案管理基金规模不低于1亿元人民币或等值外币",
      investor_threshold="境外机构投资者净资产≥500万美元等值、单笔≥100万美元等值；境内机构投资者净资产≥1000万元、单笔≥100万元；境内外个人单笔≥100万元人民币",
      investment_scope="非上市公司股权；上市公司非公开发行和交易的普通股；境内私募股权/创投基金；夹层投资、私募债、不良资产",
      source_id="SRC-20261230-0002",verification_status="已核验"),
 dict(record_id="POL-4502-QFLP-2026001",city_name="柳州市",city_code="4502",region="华南",pilot_type="QFLP",
      policy_title="柳州市合格境外有限合伙人试点办法",policy_doc_no="柳商规〔2026〕2号",
      issuing_authority="柳州市商务局等6部门",issue_date="2026-06-30",effective_date="2026-07-10",expiry_date="2029-07-10",
      policy_status="现行有效",quota_original_value=None,quota_original_currency=None,quota_type="未披露",
      quota_scope_note="未设硬性注册资本/首次出资比例/出资期限条件；未公布试点总额度",
      is_aggregatable=0,min_fund_size="",investor_threshold="投资者应具备与认缴资本相匹配的出资能力",
      investment_scope="未上市公司股权；上市公司非公开发行和交易普通股；不良资产；境内私募股权/创投基金（可采用FOF形式）",
      source_id="SRC-20261230-0003",verification_status="已核验"),
 dict(record_id="POL-3702-QDLP-2021001",city_name="青岛市",city_code="3702",region="华东",pilot_type="QDLP",
      policy_title="国家外汇管理局批复青岛市开展QDLP对外投资试点业务",policy_doc_no="",
      issuing_authority="国家外汇管理局 / 青岛市地方金融监督管理局",issue_date="2021-11-08",effective_date="2021-11-08",
      policy_status="现行有效",quota_original_value=30,quota_original_currency="USD",quota_type="试点总额度",
      quota_scope_note="青岛市QDLP对外投资试点总额度30亿美元；对外投资额度实行余额管理",
      is_aggregatable=1,min_fund_size="",investor_threshold="单只试点基金认购金额不低于100万元人民币或等值外币；法人净资产≥1000万元或个人金融资产≥300万元",
      investment_scope="境外非上市股权和债权、境外证券市场及其他经批准的投资业务",
      source_id="SRC-20261230-0007",verification_status="已核验"),
 dict(record_id="POL-4403-QFLP-2026001",city_name="深圳市（前海）",city_code="4403",region="华南",pilot_type="QFLP",
      policy_title="前海QFLP总量管理试点（集聚区进展披露）",policy_doc_no="",
      issuing_authority="深圳前海",issue_date="2026-12-01",effective_date="2026-12-01",
      policy_status="现行有效",quota_original_value=9,quota_original_currency="USD",quota_type="总额度",
      quota_scope_note="首批QFLP总量管理试点9亿美元总量管理额度，使用率近五成；前海QFLP试点管理企业超90家（占全市八成），中国香港资本占比近九成。该额度为单源媒体转述，待官方原文印证",
      is_aggregatable=0,min_fund_size="",investor_threshold="面向中国香港的QFLP试点优化措施：降低准入要求、简化申办流程、拓宽投资范围",
      investment_scope="跨境双向股权投资",
      source_id="SRC-20261230-0008",verification_status="待核验",data_quality_flag="单源待核"),
 dict(record_id="POL-1200-QFLP-2025001",city_name="天津市（滨海新区）",city_code="1200",region="华北",pilot_type="QFLP",
      policy_title="天津滨海新区合格境外有限合伙人试点办法",policy_doc_no="",
      issuing_authority="天津市滨海新区",issue_date="2025-12-01",effective_date="2025-12-01",
      policy_status="现行有效",quota_original_value=None,quota_original_currency=None,quota_type="未披露",
      quota_scope_note="覆盖经开区、天津港保税区、滨海高新区、东疆综保区、中新天津生态城五大开发区；不设硬性资产规模或出资门槛；常年受理，资格认定原则上5个工作日内答复。2026年1—9月滨海新区QFLP基金实缴规模9.2亿美元，占全市实际使用外资超40%；累计落地试点基金68支、认缴规模超419亿元（实缴与认缴非额度，不计入总额度）",
      is_aggregatable=0,min_fund_size="",investor_threshold="对管理企业、基金及境外投资者不设硬性资产规模或出资门槛",
      investment_scope="正面清单：未上市企业股权、上市公司定向增发、夹层投资、私募债、不良资产；可通过FOF投资不动产私募基金等",
      source_id="SRC-20261230-0011",verification_status="已核验"),
 dict(record_id="POL-3100-QDLP-2013001",city_name="上海市",city_code="3100",region="华东",pilot_type="QDLP",
      policy_title="上海QDLP试点首批额度及2026年额度循环使用优化",policy_doc_no="",
      issuing_authority="上海市QDLP试点联席会议 / 上海市人民政府办公厅",issue_date="2013-01-01",effective_date="2013-01-01",
      policy_status="已修订",quota_original_value=3,quota_original_currency="USD",quota_type="总额度",
      quota_scope_note="2013年首批6家境外大型对冲基金公司共获3亿美元QDLP额度（每家5000万美元），属历史首批额度，非现行总额度；2026年5月沪府办发〔2026〕8号提出提高QDLP试点额度使用效率、促进试点额度循环利用",
      is_aggregatable=0,min_fund_size="",investor_threshold="境内合格有限合伙人单只基金认购≥100万元；法人净资产≥1000万元或个人金融资产≥300万元",
      investment_scope="境外公募基金、私募对冲基金、私募股权基金；主要采取联接基金结构",
      source_id="SRC-20261230-0012",verification_status="已核验"),
 dict(record_id="POL-3100-QDII-2026001",city_name="上海市",city_code="3100",region="华东",pilot_type="QDII",
      policy_title="关于深化上海全球资产管理中心建设的若干意见（QDII条款）",policy_doc_no="沪府办发〔2026〕8号",
      issuing_authority="上海市人民政府办公厅",issue_date="2026-05-28",effective_date="2026-06-01",
      policy_status="现行有效",quota_original_value=None,quota_original_currency=None,quota_type="未披露",
      quota_scope_note="支持符合条件的资产管理机构依托QDII业务有序满足投资者跨境投资需求。重要口径：QDII额度由国家外汇管理局按机构核准，不按城市分配，故不计入城市政策额度合计",
      is_aggregatable=0,min_fund_size="",investor_threshold="",investment_scope="境外证券市场",
      source_id="SRC-20261230-0001",verification_status="已核验"),
 dict(record_id="POL-3100-QFLP-2023001",city_name="上海市",city_code="3100",region="华东",pilot_type="QFLP",
      policy_title="上海市QFLP试点外汇管理新政由临港新片区扩大至全市",policy_doc_no="",
      issuing_authority="国家外汇管理局上海市分局",issue_date="2023-02-17",effective_date="2023-02-17",
      policy_status="现行有效",quota_original_value=None,quota_original_currency=None,quota_type="未披露",
      quota_scope_note="同一QFLP管理企业可在管理的各QFLP基金之间灵活调剂使用额度；取消外汇再投资登记、货币出资入账登记与结汇待支付账户要求；组织形式拓宽至公司制、合伙制、契约制",
      is_aggregatable=0,min_fund_size="",investor_threshold="",
      investment_scope="股权、债权等形式在境内开展负面清单以外各类投资（房地产企业和地方政府融资平台除外）",
      source_id="SRC-20261230-0012",verification_status="已核验"),
 dict(record_id="POL-4403-QFLP-2026002",city_name="深圳市（福田区）",city_code="4403",region="华南",pilot_type="QFLP",
      policy_title="福田区产业发展专项资金：金融业-外商投资试点支持",policy_doc_no="",
      issuing_authority="深圳市福田区企业服务平台",issue_date="2026-01-07",effective_date="2026-02-01",expiry_date="2026-03-15",
      policy_status="现行有效",quota_original_value=100,quota_original_currency="CNY",quota_type="未披露",
      quota_scope_note="对获批QFLP试点资格企业依条件给予100万元一次性财政支持（申报期2026-02-01至03-15），属财政奖励非试点额度，不计入额度合计",
      is_aggregatable=0,min_fund_size="",investor_threshold="2023年1月1日以来经深圳市地方金融管理局批复的QFLP试点企业",
      investment_scope="",
      source_id="SRC-20261230-0009",verification_status="已核验"),
 dict(record_id="POL-3100-QFLP-2026002",city_name="上海市（黄浦区）",city_code="3100",region="华东",pilot_type="QFLP",
      policy_title="黄浦区关于推动金融服务业高质量发展的实施办法（2026修订）",policy_doc_no="黄投促办规〔2026〕1号",
      issuing_authority="上海市黄浦区投资促进办公室、黄浦区发展和改革委员会",issue_date="2026-09-30",effective_date="2026-10-30",expiry_date="2027-12-31",
      policy_status="现行有效",quota_original_value=300,quota_original_currency="CNY",quota_type="未披露",
      quota_scope_note="支持QFLP、QDLP试点企业，给予不超过300万元支持，属区级财政支持非试点额度，不计入额度合计",
      is_aggregatable=0,min_fund_size="",investor_threshold="",investment_scope="QFLP投向符合国家导向产业；QDLP投向优质前沿产业和项目",
      source_id="SRC-20261230-0010",verification_status="已核验"),
 dict(record_id="POL-3100-QDLP-2022001",city_name="上海市（临港新片区）",city_code="3100",region="华东",pilot_type="QDLP",
      policy_title="临港新片区开展跨境贸易投资高水平开放外汇管理改革试点实施细则（QDLP部分）",policy_doc_no="汇发〔2021〕35号配套细则",
      issuing_authority="国家外汇管理局上海市分局",issue_date="2022-01-29",effective_date="2022-01-29",
      policy_status="现行有效",quota_original_value=None,quota_original_currency=None,quota_type="未披露",
      quota_scope_note="试点基金管理企业发起的所有试点基金对外投资资金净汇出之和不得超过其获得的投资额度；对外投资额度实行余额管理；可开展符合国家政策规定的对外股权、债权投资",
      is_aggregatable=0,min_fund_size="",investor_threshold="",investment_scope="对外股权、债权投资",
      source_id="SRC-20261230-0013",verification_status="已核验"),
]
p_raw.extend(hist.EXTRA_POLICIES)
# 统一城市名称口径：将基线中带片区后缀的 city_name 归并到所属市，片区写入口径说明
_AREA_SUFFIX = {
    "上海市（临港新片区）": ("上海市", "临港新片区"),
    "上海市（黄浦区）": ("上海市", "黄浦区"),
    "天津市（滨海新区）": ("天津市", "滨海新区"),
    "深圳市（前海）": ("深圳市", "前海"),
    "深圳市（福田区）": ("深圳市", "福田区"),
}
p_raw.extend(qm.EXTRA_POLICIES)
for _p in p_raw:
    if _p["city_name"] in _AREA_SUFFIX:
        _base, _area = _AREA_SUFFIX[_p["city_name"]]
        _p["city_name"] = _base
        _note = _p.get("quota_scope_note") or ""
        _p["quota_scope_note"] = f"【{_area}】{_note}"
policy_cols = ["record_id","city_name","city_code","region","pilot_type","policy_title","policy_doc_no",
 "issuing_authority","issue_date","effective_date","expiry_date","policy_status","quota_original_value",
 "quota_original_currency","quota_usd_100m","quota_cny_100m","fx_rate","fx_date","quota_type",
 "quota_scope_note","is_aggregatable","min_fund_size","investor_threshold","investment_scope",
 "source_id","source_url","source_name","verification_status","is_demo_data","data_quality_flag",
 "record_status","batch_id","created_at","updated_at"]
policies = []
for p in p_raw:
    usd, cny = conv(p.get("quota_original_value"), p.get("quota_original_currency"))
    s = src_map[p["source_id"]]
    policies.append({**{k: "" for k in policy_cols}, **p,
        "expiry_date": p.get("expiry_date",""), "quota_usd_100m": usd if usd is not None else "",
        "quota_cny_100m": cny if cny is not None else "",
        "fx_rate": FX if usd is not None or cny is not None else "",
        "fx_date": FX_DATE if usd is not None or cny is not None else "",
        "source_url": s[2], "source_name": s[1], "is_demo_data": 0,
        "data_quality_flag": p.get("data_quality_flag",""), "record_status":"正常",
        "batch_id":BATCH,"created_at":NOW,"updated_at":NOW})

# T01 权威额度回填 + 决定论 is_aggregatable（防重复/防误加总）
_extras = ["quota_measure","quota_scope_key","canonical_quota_id","quota_as_of_date",
           "region_level","coverage_scope","balance_management","annual_topup_allowed",
           "display_only","exclude_reason"]
policy_cols.extend(_extras)
for _p in policies:
    for _k in _extras:
        _p[_k] = ""
    _m = qm.POLICY_QUOTA_META.get(_p["record_id"])
    if _m:
        for _k, _v in _m.items():
            _p[_k] = _v
        if _p.get("quota_original_value") is not None:
            _usd, _cny = qm.conv(_p["quota_original_value"], _p["quota_original_currency"])
            _p["quota_usd_100m"] = _usd if _usd is not None else ""
            _p["quota_cny_100m"] = _cny if _cny is not None else ""
            _p["fx_rate"] = FX if _usd is not None or _cny is not None else ""
            _p["fx_date"] = FX_DATE if _usd is not None or _cny is not None else ""
    _cred = src_map[_p["source_id"]][6]
    _p["is_aggregatable"] = int(
        _p.get("record_status") == "正常"
        and _p.get("policy_status") == "现行有效"
        and _p.get("verification_status") == "已核验"
        and str(_cred).startswith("A-")
        and _p.get("quota_type") in ("试点总额度", "总额度", "基础额度（可增发）")
        and _p.get("quota_measure") == "批复上限"
        and _p.get("pilot_type") in ("QDLP", "QDIE")
        and _p.get("city_code") != "全国"
        and int(_p.get("display_only") or 0) == 0
        and bool(_p.get("canonical_quota_id"))
        and _p.get("canonical_quota_id") == _p.get("quota_scope_key")
        and float(_p.get("quota_original_value") or 0) > 0)

# T02 落地案例
case_raw = [
 dict(case_id="CASE-20260326-1101-0001",case_name="北京安博股权投资基金落地西城区（2026年北京首只QFLP）",
      case_type="基金备案",pilot_type="QFLP",city_name="北京市",city_code="1101",district="西城区",
      fund_name="北京安博股权投资基金",fund_size_original_value=20,fund_size_original_currency="CNY",
      announced_date="2026-04-15",landing_date="2026-03-26",stage="协会备案",industry_focus="物流基础设施",
      policy_ref_id="",is_key_case=1,
      summary="由安博(Prologis)发起，2026年3月26日完成中基协备案，QFLP试点额度20亿元；2025年3月安博(北京)私募基金管理有限公司成立并完成管理人登记；从启动注册到备案用时40个工作日。基金重点投向中国优质物流基础设施。",
      source_id="SRC-20261230-0014",verification_status="已核验"),
 dict(case_id="CASE-20260201-6100-0001",case_name="陕西力拓信新科创基金落地西咸新区（陕西第3只QFLP）",
      case_type="基金设立",pilot_type="QFLP",city_name="陕西自贸试验区（西安）",city_code="6100",district="西咸新区空港新城",
      fund_name="陕西力拓信新科创基金",fund_size_original_value=0.25,fund_size_original_currency="USD",
      announced_date="2026-05-01",landing_date="2026-02-01",stage="已投资",industry_focus="新能源与新材料",
      policy_ref_id="POL-6100-QFLP-2026001",is_key_case=1,
      summary="由力拓集团与中信投资控股联合设立，2026年2月完成设立，外资总规模2500万美元，首批资金已到账。采用联接基金架构，投向中信私募基金管理有限公司管理、陕投集团等产业方合作的下层主基金，主要投向矿业技术、数字化与自动化、新能源、资源循环领域科创企业。",
      source_id="SRC-20261230-0016",verification_status="已核验"),
 dict(case_id="CASE-20260314-3100-0001",case_name="新加坡丰隆星河5亿元QFLP注资上海科创中心股权投资基金",
      case_type="首笔投资",pilot_type="QFLP",city_name="上海市",city_code="3100",district="",
      fund_name="上海丰隆星河创业投资合伙企业(有限合伙)",fund_size_original_value=5,fund_size_original_currency="CNY",
      announced_date="2026-03-17",landing_date="2026-03-14",stage="已投资",industry_focus="新一代信息技术",
      policy_ref_id="POL-3100-QFLP-2023001",is_key_case=1,
      summary="新加坡丰隆星河私人有限公司(Hong Leong Star River Pte. Ltd.)通过设立5亿元规模QFLP基金，向上海科创中心股权投资基金（上海科创三期基金）注资5亿元人民币，由新加坡丰隆集团执行主席郭令明推动，重点投向集成电路、生物医药、人工智能等赛道。",
      source_id="SRC-20261230-0020",verification_status="已核验"),
 dict(case_id="CASE-20260904-3205-0001",case_name="新宏睿QFLP产业基金签约落地苏州狮山商务创新区",
      case_type="基金签约",pilot_type="QFLP",city_name="苏州市",city_code="3205",district="狮山商务创新区",
      fund_name="新宏睿QFLP产业基金",fund_size_original_value=1,fund_size_original_currency="USD",
      announced_date="2026-09-04",landing_date="",stage="签约",industry_focus="高端装备制造",
      policy_ref_id="",is_key_case=0,
      summary="管理人新宏睿投资管理公司总部位于英国伦敦，在英国金融行为监管局注册。基金目标规模超1亿美元（此处按1亿美元下限录入，原文为“超1亿美元”），聚焦人工智能基础设施、智能机器人、半导体、汽车照明等领域拟上市企业。",
      source_id="SRC-20261230-0022",verification_status="已核验"),
 dict(case_id="CASE-20261216-1200-0001",case_name="天津拾象投资合伙企业(有限合伙)落地东疆综保区",
      case_type="基金设立",pilot_type="QFLP",city_name="天津市",city_code="1200",district="东疆综保区",
      fund_name="天津拾象投资合伙企业(有限合伙)",fund_size_original_value=15.1,fund_size_original_currency="CNY",
      announced_date="2026-12-16",landing_date="",stage="已投资",industry_focus="新一代信息技术",
      policy_ref_id="POL-1200-QFLP-2025001",is_key_case=1,
      summary="认缴15.1亿元并已全额实缴，重点投向人工智能大模型领域。境外资本来源地拓展至英国、中国香港及开曼群岛等国家和地区。",
      source_id="SRC-20261230-0011",verification_status="已核验"),
 dict(case_id="CASE-20261216-1200-0002",case_name="天津砺思星域投资合伙企业(有限合伙)落地天津港保税区",
      case_type="基金设立",pilot_type="QFLP",city_name="天津市",city_code="1200",district="天津港保税区",
      fund_name="天津砺思星域投资合伙企业(有限合伙)",fund_size_original_value=50,fund_size_original_currency="CNY",
      announced_date="2026-12-16",landing_date="",stage="工商登记",industry_focus="高端装备制造",
      policy_ref_id="POL-1200-QFLP-2025001",is_key_case=1,
      summary="认缴50亿元，重点投向高科技领域。",
      source_id="SRC-20261230-0011",verification_status="已核验"),
 dict(case_id="CASE-20261216-1200-0003",case_name="天津赤道绿洲投资合伙企业(有限合伙)落地东疆综保区",
      case_type="基金设立",pilot_type="QFLP",city_name="天津市",city_code="1200",district="东疆综保区",
      fund_name="天津赤道绿洲投资合伙企业(有限合伙)",fund_size_original_value=0.15,fund_size_original_currency="USD",
      announced_date="2026-12-16",landing_date="",stage="工商登记",industry_focus="高端装备制造",
      policy_ref_id="POL-1200-QFLP-2025001",is_key_case=0,
      summary="认缴1500万美元，聚焦航运产业、现代航运服务和海洋科技，服务港产城融合发展。",
      source_id="SRC-20261230-0011",verification_status="已核验"),
 dict(case_id="CASE-20261216-1200-0004",case_name="天津飞启股权投资合伙企业(有限合伙)落地滨海高新区",
      case_type="基金设立",pilot_type="QFLP",city_name="天津市",city_code="1200",district="滨海高新区",
      fund_name="天津飞启股权投资合伙企业(有限合伙)",fund_size_original_value=3,fund_size_original_currency="CNY",
      announced_date="2026-12-16",landing_date="",stage="工商登记",industry_focus="新一代信息技术",
      policy_ref_id="POL-1200-QFLP-2025001",is_key_case=0,
      summary="认缴超3亿元（按3亿元下限录入），聚焦人工智能、自动驾驶、芯片等核心领域。",
      source_id="SRC-20261230-0011",verification_status="已核验"),
 dict(case_id="CASE-20261216-1200-0005",case_name="天津钲灿投资合伙企业(有限合伙)落地滨海高新区",
      case_type="基金设立",pilot_type="QFLP",city_name="天津市",city_code="1200",district="滨海高新区",
      fund_name="天津钲灿投资合伙企业(有限合伙)",fund_size_original_value=3,fund_size_original_currency="CNY",
      announced_date="2026-12-16",landing_date="",stage="工商登记",industry_focus="生物医药",
      policy_ref_id="POL-1200-QFLP-2025001",is_key_case=0,
      summary="认缴超3亿元（按3亿元下限录入），投向硬科技、医疗健康、消费及企业服务。",
      source_id="SRC-20261230-0011",verification_status="已核验"),
 dict(case_id="CASE-20260918-3100-0001",case_name="贝莱德基金获批QDII资格（首家新设外资公募）",
      case_type="试点资格获批",pilot_type="QDII",city_name="上海市",city_code="3100",district="",
      fund_name="贝莱德基金管理有限公司（QDII资格）",fund_size_original_value=None,fund_size_original_currency=None,
      announced_date="2026-09-24",landing_date="2026-09-18",stage="协会备案",industry_focus="金融",
      policy_ref_id="",is_key_case=1,
      summary="2026年9月18日贝莱德基金获批QDII资格，成为首家获批该资格的新设外资公募；此前贝莱德海外投资基金管理(上海)有限公司为上海QDLP试点机构。额度由国家外汇管理局按机构核准。",
      source_id="SRC-20261230-0024",verification_status="已核验"),
 dict(case_id="CASE-20260617-3100-0001",case_name="汇丰中国落地首单QDLP基金托管业务",
      case_type="其他",pilot_type="QDLP",city_name="上海市",city_code="3100",district="",
      fund_name="国内某基金公司发行的QDLP产品（未披露名称）",fund_size_original_value=None,fund_size_original_currency=None,
      announced_date="2026-06-17",landing_date="2026-06-17",stage="已投资",industry_focus="金融",
      policy_ref_id="POL-3100-QDLP-2022001",is_key_case=0,
      summary="汇丰银行(中国)有限公司为国内一基金公司发行的QDLP产品提供托管服务，成为首家落地QDLP基金托管业务的外资银行。发行机构与产品规模未公开披露。",
      source_id="SRC-20261230-0023",verification_status="待核验"),
 dict(case_id="CASE-20260327-4301-0001",case_name="长沙蓝海启航壹号投资合伙企业落地长沙经开区（湖南全省首个QFLP）",
      case_type="基金设立",pilot_type="QFLP",city_name="长沙市",city_code="4301",district="长沙经开区",
      fund_name="长沙蓝海启航壹号投资合伙企业(有限合伙)",fund_size_original_value=0.5,fund_size_original_currency="CNY",
      announced_date="2026-03-28",landing_date="2026-03-27",stage="工商登记",industry_focus="新能源与新材料",
      policy_ref_id="",is_key_case=0,
      summary="《湖南省外商投资股权投资类企业管理办法》出台后全省首个QFLP项目，注册资本5000万元人民币，由湖南蓝海私募基金管理有限公司作为普通合伙人发起，专项投资于园区内某新材料生产企业（企业名称未公开披露）。",
      source_id="SRC-20261230-0018",verification_status="待核验"),
 dict(case_id="CASE-20260717-3202-0001",case_name="科勒资本无锡7亿元QFLP项目签约落地无锡高新区",
      case_type="基金签约",pilot_type="QFLP",city_name="无锡市",city_code="3202",district="无锡高新区",
      fund_name="科勒资本无锡QFLP项目",fund_size_original_value=7,fund_size_original_currency="CNY",
      announced_date="2026-07-18",landing_date="2026-07-17",stage="签约",industry_focus="企业服务",
      policy_ref_id="",is_key_case=0,
      summary="2026年7月17日签约。另据同篇报道，科勒资本在无锡高新区设立无锡科勒一期人民币S基金，认缴规模约12亿元（已全额实缴），尚贤湖数字经济母基金实缴2亿元为基石LP，主要投向私募股权基金二手份额或投资项目组合。",
      source_id="SRC-20261230-0019",verification_status="待核验"),
 dict(case_id="CASE-20260601-3304-0001",case_name="信嘉(嘉兴)股权投资基金收购广西东兴熠阳新能源光伏资产",
      case_type="首笔投资",pilot_type="QFLP",city_name="嘉兴市",city_code="3304",district="嘉兴国家高新区",
      fund_name="信嘉(嘉兴)股权投资基金",fund_size_original_value=7,fund_size_original_currency="CNY",
      announced_date="2026-06-01",landing_date="",stage="已投资",industry_focus="新能源与新材料",
      policy_ref_id="",is_key_case=0,
      summary="嘉兴国家高新区首只QFLP试点基金，首轮募资7亿元人民币，其中外资出资2.2亿元，由中信私募基金管理有限公司担任管理人；下设项目公司完成对广西东兴市熠阳新能源有限公司的股权收购并接收百兆瓦级集中式光伏资产。",
      source_id="SRC-20261230-0025",verification_status="待核验"),
]
case_raw.extend(hist.EXTRA_CASES)
case_cols = ["case_id","case_name","case_type","pilot_type","city_name","city_code","district",
 "fund_name","fund_size_original_value","fund_size_original_currency","fund_size_usd_100m",
 "fund_size_cny_100m","fx_rate","fx_date","announced_date","landing_date","stage","industry_focus",
 "policy_ref_id","is_key_case","summary","dedup_key","source_id","source_url","source_name",
 "verification_status","is_demo_data","record_status","batch_id","created_at","updated_at"]
cases = []
for c in case_raw:
    usd, cny = conv(c.get("fund_size_original_value"), c.get("fund_size_original_currency"))
    s = src_map[c["source_id"]]
    cases.append({**{k:"" for k in case_cols}, **c,
        "landing_date": c.get("landing_date",""),
        "fund_size_usd_100m": usd if usd is not None else "", "fund_size_cny_100m": cny if cny is not None else "",
        "fx_rate": FX if usd is not None else "", "fx_date": FX_DATE if usd is not None else "",
        "dedup_key": md5("；".join([c["city_code"],c["pilot_type"],c.get("fund_name") or c["case_name"],c["announced_date"]])),
        "source_url": s[2], "source_name": s[1], "is_demo_data":0, "record_status":"正常",
        "batch_id":BATCH,"created_at":NOW,"updated_at":NOW})

# T03 主体明细（仅录入公开明确披露的主体与角色）
e_raw = [
 ("CASE-20260326-1101-0001","安博(北京)私募基金管理有限公司","GP管理人","外商投资企业","北京市","中国内地","金融",None,None,"","",0,"SRC-20261230-0014","已核验","2025年3月成立，注册资本1亿元，同月完成中基协私募基金管理人登记"),
 ("CASE-20260326-1101-0001","安博(Prologis)","LP","境外机构","境外","境外","金融",None,None,"","",1,"SRC-20261230-0015","已核验","全球物流基础设施投资管理平台，基金发起方"),
 ("CASE-20260201-6100-0001","力拓集团(Rio Tinto)","LP","境外机构","境外","境外","新能源与新材料",None,None,"","",1,"SRC-20261230-0016","已核验","全球矿业企业，基金出资方之一，提供产业技术视角"),
 ("CASE-20260201-6100-0001","中信投资控股","LP","国有企业","北京市","中国内地","金融",None,None,"","",0,"SRC-20261230-0016","已核验","中信集团战略投资平台，与力拓集团联合设立基金"),
 ("CASE-20260201-6100-0001","中信私募基金管理有限公司","GP管理人","国有企业","北京市","中国内地","金融",None,None,"","",0,"SRC-20261230-0016","已核验","下层主基金管理人"),
 ("CASE-20260201-6100-0001","陕投集团","LP","国有企业","陕西自贸试验区（西安）","中国内地","金融",None,None,"","",0,"SRC-20261230-0016","已核验","下层主基金产业合作方"),
 ("CASE-20260314-3100-0001","新加坡丰隆星河私人有限公司(Hong Leong Star River Pte. Ltd.)","LP","境外机构","境外","境外","金融",5,"CNY","认缴出资额","",1,"SRC-20261230-0020","已核验","由新加坡丰隆集团执行主席郭令明推动，设立5亿元QFLP基金"),
 ("CASE-20260314-3100-0001","上海科创中心股权投资基金","被投企业","政府引导基金","上海市","中国内地","金融",5,"CNY","投资金额","",0,"SRC-20261230-0021","待核验","上海国际集团旗下上海科创基金管理，上海科创三期基金投向集成电路/生物医药/AI"),
 ("CASE-20260904-3205-0001","新宏睿投资管理公司","GP管理人","境外机构","境外","英国","金融",None,None,"","",1,"SRC-20261230-0022","已核验","总部位于英国伦敦，在英国金融行为监管局注册"),
 ("CASE-20260717-3202-0001","科勒资本(Coller Capital)","GP管理人","境外机构","境外","境外","金融",7,"CNY","目标规模","",1,"SRC-20261230-0019","待核验","全球S基金市场机构，2026年1月与EQT签约将于Q3加入EQT"),
 ("CASE-20260717-3202-0001","尚贤湖数字经济母基金","基石LP","政府引导基金","无锡市","中国内地","金融",2,"CNY","实缴出资额","",0,"SRC-20261230-0019","待核验","未来科创公司旗下，为无锡科勒一期人民币S基金基石LP（实缴2亿元）"),
 ("CASE-20260601-3304-0001","中信私募基金管理有限公司","GP管理人","国有企业","北京市","中国内地","金融",2.2,"CNY","外资出资额","",0,"SRC-20261230-0025","待核验","信嘉基金首轮募资7亿元，其中外资出资2.2亿元"),
 ("CASE-20260601-3304-0001","广西东兴市熠阳新能源有限公司","被投企业","内资企业","东兴市","中国内地","新能源与新材料",None,None,"","",0,"SRC-20261230-0025","待核验","信嘉基金下设项目公司对其实施股权收购，百兆瓦级渔光互补光伏项目"),
 ("CASE-20260327-4301-0001","湖南蓝海私募基金管理有限公司","GP管理人","内资企业","长沙市","中国内地","金融",None,None,"","",0,"SRC-20261230-0018","待核验","长沙蓝海启航壹号普通合伙人"),
 ("CASE-20260617-3100-0001","汇丰银行(中国)有限公司","托管人","金融机构","上海市","中国内地","金融",None,None,"","",0,"SRC-20261230-0023","待核验","首家落地QDLP基金托管业务的外资银行"),
 ("CASE-20260918-3100-0001","贝莱德基金管理有限公司","QDII机构","外商投资企业","上海市","中国内地","金融",None,None,"","",0,"SRC-20261230-0024","已核验","2026年9月18日获批QDII资格，首家新设外资公募"),
]
entity_cols = ["detail_id","case_id","entity_name","entity_name_alias","role","entity_type","registered_city",
 "country_region","industry_level1","industry_level2","commitment_original_value","commitment_currency",
 "commitment_usd_100m","commitment_cny_100m","commit_basis","equity_ratio","qdii_quota_usd_100m",
 "qdii_quota_date","is_foreign","unified_social_credit_code","dedup_key","source_id","source_url",
 "source_name","verification_status","is_demo_data","record_status","batch_id","created_at","updated_at","note"]
entities = []
for i,(cid,name,role,etype,rcity,creg,ind,amt,cur,basis,ratio,is_foreign,sid,vs,note) in enumerate(e_raw,1):
    usd, cny = conv(amt,cur)
    s = src_map[sid]
    entities.append({**{k:"" for k in entity_cols},
        "detail_id":f"ENT-{cid}-{role}-{i:03d}","case_id":cid,"entity_name":name,
        "role":role,"entity_type":etype,"registered_city":rcity,"country_region":creg,
        "industry_level1":ind,"commitment_original_value":amt if amt is not None else "",
        "commitment_currency":cur or "",
        "commitment_usd_100m":usd if usd is not None else "",
        "commitment_cny_100m":cny if cny is not None else "",
        "commit_basis":basis,"equity_ratio":ratio,"is_foreign":is_foreign,
        "dedup_key":md5("；".join([cid,role,name])),"source_id":sid,
        "source_url":s[2],"source_name":s[1],"verification_status":vs,"is_demo_data":0,
        "record_status":"正常","batch_id":BATCH,"created_at":NOW,"updated_at":NOW,"note":note})

# T08 额度变更流水（QDII 全国机构额度变化，仅作变动展示，不并入城市额度合计）
changes = [
 dict(change_id="QCH-20260828-0001",policy_record_id="POL-3100-QDII-2026001",city_code="全国",pilot_type="QDII",
      change_type="额度上调",before_usd_100m=1761.69,after_usd_100m=1830.09,delta_usd_100m=68.40,
      change_pct=3.88,delta_cny_100m=round(68.40*FX,4),
      change_reason="国家外汇管理局2026年8月28日更新QDII投资额度审批情况表：196家机构累计获批1830.09亿美元，较3月末1761.69亿美元新增68.4亿美元，其中53家证券基金类机构合计新增37.2亿美元。（全国机构额度，不并入城市政策额度合计）",
      announcement_date="2026-08-28",source_id="SRC-20261230-0005",source_url=src_map["SRC-20261230-0005"][2],
      source_name=src_map["SRC-20261230-0005"][1],verification_status="已核验",is_demo_data=0,
      batch_id=BATCH,created_at=NOW),
 dict(change_id="QCH-20260630-0002",policy_record_id="POL-4502-QFLP-2026001",city_code="4502",pilot_type="QFLP",
      change_type="新增试点",before_usd_100m="",after_usd_100m="",delta_usd_100m=0,change_pct="",delta_cny_100m=0,
      change_reason="柳州市印发《合格境外有限合伙人试点办法》（柳商规〔2026〕2号），2026年7月10日起施行，有效期三年；未披露试点总额度",
      announcement_date="2026-06-30",source_id="SRC-20261230-0003",source_url=src_map["SRC-20261230-0003"][2],
      source_name=src_map["SRC-20261230-0003"][1],verification_status="已核验",is_demo_data=0,
      batch_id=BATCH,created_at=NOW),
 dict(change_id="QCH-20260408-0003",policy_record_id="POL-6100-QFLP-2026001",city_code="6100",pilot_type="QFLP",
      change_type="新增试点",before_usd_100m="",after_usd_100m="",delta_usd_100m=0,change_pct="",delta_cny_100m=0,
      change_reason="陕西自贸试验区印发QFLP试点办法（陕金办发〔2026〕35号），扩大QFLP试点范围，额度由联合会商逐家明确",
      announcement_date="2026-04-08",source_id="SRC-20261230-0002",source_url=src_map["SRC-20261230-0002"][2],
      source_name=src_map["SRC-20261230-0002"][1],verification_status="已核验",is_demo_data=0,
      batch_id=BATCH,created_at=NOW),
]
change_cols = ["change_id","policy_record_id","city_code","pilot_type","change_type","before_usd_100m",
 "after_usd_100m","delta_usd_100m","change_pct","delta_cny_100m","change_reason","announcement_date",
 "source_id","source_url","source_name","verification_status","is_demo_data","batch_id","created_at"]

logs = [dict(batch_id=BATCH,run_date=AS_OF,scheduled_at="2026-12-30 02:57:00",start_at="2026-12-30 08:40:00",
 end_at=NOW,trigger_type="手动触发",run_status="成功",cities_scanned=len({x["city_code"] for x in policies+cases if x["city_code"]!="全国"}),policies_added=len(policies),
 policies_updated=0,cases_added=len(cases),cases_updated=0,entities_added=len(entities),entities_updated=0,
 records_flagged_pending=sum(1 for x in policies+cases+entities if x["verification_status"]!="已核验"),
 quota_change_count=len(changes),source_success_count=len(sources),source_fail_count=0,
 fx_rate_usd_cny=FX,fx_rate_date=FX_DATE,duration_seconds=300,alert_level="正常",
 error_summary="首次基线建库并完成历史全量试点城市补录与QDLP/QDIE地区批复总额度主表（T10，8地区530亿美元）；自明日起 02:57 由 GitHub Actions 全云端自动更新。",operator="baseline@manual",
 is_baseline=1,created_at=NOW)]
log_cols = ["batch_id","run_date","scheduled_at","start_at","end_at","trigger_type","run_status",
 "cities_scanned","policies_added","policies_updated","cases_added","cases_updated","entities_added",
 "entities_updated","records_flagged_pending","quota_change_count","source_success_count",
 "source_fail_count","fx_rate_usd_cny","fx_rate_date","duration_seconds","alert_level","error_summary",
 "operator","is_baseline","created_at"]

metrics = [
 ("M-001","试点城市覆盖数","pilot_city_count","覆盖与政策","至少有一条现行有效且已核验政策的城市数","COUNT(DISTINCT city_code)","T01","每日03:00","个","CNY","KPI卡"),
 ("M-002","有效政策文件数","active_policy_count","覆盖与政策","现行有效的政策文件版本数","COUNT(DISTINCT record_id)","T01","每日03:00","条","无","KPI卡"),
 ("M-003","地区批复总额度（可加总口径）","total_aggregatable_quota_cny_100m","额度与规模","A级官方已核验、现行有效、口径=批复上限、按quota_scope_key去重的QDLP/QDIE地区总额度之和（含深圳QDIE，不含QDII）","SUM(DISTINCT quota_scope_key → quota_usd_100m) × fx_rate","T10;T01","每日02:57","亿元","CNY","KPI卡+横向条形图"),
 ("M-004","本月额度净变动","quota_net_change_cny_100m","额度与规模","本月已核验额度上调与下调净额，正红负绿","SUM(delta_cny_100m)","T08","每日03:00","亿元","CNY","瀑布图"),
 ("M-005","当月新增落地案例数","cases_added_mtd","案例与活跃度","按披露日期落在本月的已核验案例数","COUNT(DISTINCT case_id)","T02","每日03:00","个","无","月度柱状图"),
 ("M-006","累计落地案例数","cases_total","案例与活跃度","截至数据日的全部已核验正常案例数","COUNT(DISTINCT case_id)","T02","每日03:00","个","无","KPI卡"),
 ("M-007","已披露基金规模合计","disclosed_fund_size_cny_100m","案例与活跃度","仅统计原文披露了规模的案例，脚注未披露条数","SUM(fund_size_cny_100m)","T02","每日03:00","亿元","CNY","KPI卡"),
 ("M-008","活跃GP数","active_gp_count","主体与生态","近90天参与≥1个已核验案例的GP/GP管理人去重主体数","COUNT(DISTINCT 归一entity_name)","T03;T02","每日03:00","家","无","KPI卡+横向条形图"),
 ("M-009","LP参与机构数","unique_lp_count","主体与生态","近12个月参与已核验案例的LP/基石LP去重主体数","COUNT(DISTINCT 归一entity_name)","T03;T02","每日03:00","家","无","KPI卡"),
 ("M-010","外资LP占比","foreign_lp_ratio","主体与生态","近12个月外资LP主体数/全部LP主体数×100%","COUNT(is_foreign=1)/COUNT(*)×100","T03;T02","每日03:00","%","无","环形图"),
 ("M-011","被投企业行业Top3集中度","industry_top3_share","主体与生态","被投企业数前3一级行业占比","SUM(TOP3行业企业数)/总数×100","T03;T02","每日03:00","%","无","KPI卡"),
 ("M-012","被投企业行业分布","industry_distribution","主体与生态","按一级行业统计去重被投企业数及占比","GROUP BY industry_level1","T03;T02","每日03:00","家/%","无","横向条形图"),
 ("M-013","城市试点活跃度","city_activity_score","案例与活跃度","0.4×当月案例+0.3×近12月案例+0.3×有效政策，各自min-max归一","ROUND(100×(0.4N1+0.3N2+0.3N3),1)","T01;T02","每日03:00","分","无","热力矩阵"),
 ("M-014","核验覆盖率","verification_coverage_rate","数据质量","已核验记录数/全部非示例记录数×100%","已核验数/总数×100","T01;T02;T03","每日03:00","%","无","进度条+KPI卡"),
 ("M-015","待核验/存疑记录数","pending_verification_count","数据质量","需人工复核的记录条数","COUNT(*) WHERE verification_status IN ('待核验','存疑')","T01;T02;T03","每日03:00","条","无","KPI卡+待办列表"),
 ("M-016","分发成功率","distribution_success_rate","分发运营","近7天发布成功次数/(已推送+成功+失败)次数×100%","见口径定义","T05","每日03:00","%","无","KPI卡+柱状图"),
 ("M-017","定时更新准点率","scheduler_on_time_rate","分发运营","近30天非失败且开始≤计划+5min占比","见口径定义","T04","每日02:57","%","无","KPI卡"),
]
metrics.extend(qm.EXTRA_METRICS)
metric_cols = ["metric_id","metric_name","metric_code","category","definition","formula","source_tables",
 "update_frequency","display_unit","default_currency","chart_type","status","effective_from"]
metric_rows = [dict(zip(metric_cols, m+("启用",AS_OF))) for m in metrics]

dims = [
 ("城市","3100","上海市","上海;前海除外;临港;浦东;黄浦",1,"","上海市"),
 ("城市","1101","北京市","北京;西城",2,"","北京市"),
 ("城市","4403","深圳市","深圳;前海;蛇口;福田",3,"","深圳市"),
 ("城市","1200","天津市","天津;滨海新区;东疆;天津港保税区;中新天津生态城",4,"","天津市"),
 ("城市","6100","陕西自贸试验区（西安）","陕西;西安;西咸新区;杨凌",5,"","陕西自贸试验区（西安）"),
 ("城市","3702","青岛市","青岛;上合示范区",6,"","青岛市"),
 ("城市","3205","苏州市","苏州;狮山;高新区",7,"","苏州市"),
 ("城市","3202","无锡市","无锡;无锡高新区;新吴区",8,"","无锡市"),
 ("城市","4301","长沙市","长沙;长沙经开区",9,"","长沙市"),
 ("城市","3304","嘉兴市","嘉兴;嘉兴国家高新区",10,"","嘉兴市"),
 ("城市","4502","柳州市","柳州",11,"","柳州市"),
 ("城市","全国","全国","全国;QDII机构额度",12,"","全国机构额度，非城市额度"),
 ("区域","华东","华东","",1,"",""),("区域","华北","华北","",2,"",""),("区域","华南","华南","",3,"",""),
 ("区域","华中","华中","",4,"",""),("区域","西南","西南","",5,"",""),("区域","西北","西北","",6,"",""),
 ("区域","东北","东北","",7,"",""),
 ("试点类型","QFLP","合格境外有限合伙人","",1,"","入境"),
 ("试点类型","QDLP","合格境内有限合伙人","",2,"","出境"),
 ("试点类型","QDII","合格境内机构投资者","",3,"","出境；额度按机构核准"),
 ("主体角色","GP管理人","GP/管理人","GP",1,"",""),("主体角色","LP","LP/出资人","",2,"",""),
 ("主体角色","基石LP","基石LP","",3,"",""),("主体角色","被投企业","被投企业","",4,"",""),
 ("主体角色","托管人","托管人","",5,"",""),("主体角色","QDII机构","QDII机构","",6,"",""),
 ("核验状态","已核验","已核验","V1;V2",1,"","官方原文或多源交叉"),
 ("核验状态","待核验","待核验","V3",2,"","单源或口径待确认"),
 ("核验状态","存疑","存疑","V4",3,"","多源冲突冻结"),
 ("核验状态","已撤回","已撤回","V5",4,"","废止或更正"),
 ("额度口径","试点总额度","试点总额度","",1,"","可加总"),
 ("额度口径","总额度","总额度","",2,"","可加总"),
 ("额度口径","年度新增额度","年度新增额度","",3,"","不可加总"),
 ("额度口径","单只基金上限","单只基金上限","",4,"","不可加总"),
 ("额度口径","未披露","未披露","",5,"","不可加总"),
]
dims.extend(hist.extra_dims())
dims.extend(qm.EXTRA_DIMS)
dim_cols = ["dim_id","dim_type","code","name_zh","aliases","sort_order","parent_code","is_active","note"]
dim_rows = [dict(zip(["dim_type","code","name_zh","aliases","sort_order","parent_code","note"], d[:7]),
                **{"dim_id":f"DIM-{d[0]}-{d[1]}","is_active":1}) for d in dims]

quota_master = qm.build_quota_master(src_map)
quota_check = qm.validate_quota_master(quota_master, policies, FX)

data = {
 "meta": {"as_of": AS_OF, "batch_id": BATCH, "fx_rate": FX, "fx_date": FX_DATE,
          "generated_at": NOW, "fx_source": "中国外汇交易中心2026-12-29人民币汇率中间价（新华网）",
          "pending_verification_count": sum(1 for x in policies+cases+entities if x["verification_status"] in ("待核验","存疑")),
          "quota_master_total_usd_100m": quota_check["total_usd_100m"],
          "quota_master_total_cny_100m": quota_check["total_cny_100m"],
          "disclaimer": "本工作台基于公开政策文件、官方披露与公开报道整理，不构成投资建议；具体以监管部门与官方文件为准。"},
 "sources": source_rows, "policies": policies, "cases": cases, "entities": entities,
 "changes": changes, "logs": logs, "distributions": [], "metrics": metric_rows, "dims": dim_rows,
 "quota_master": quota_master
}

def dump_json(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)

def dump_csv(rows, cols, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r.get(c) is None else r.get(c,"")) for c in cols})

dump_json(data, os.path.join(DATA, "latest.json"))
dump_json(data, os.path.join(DATA, f"{AS_OF}.json"))
dump_json({"as_of":AS_OF,"batch_id":BATCH,"changes":changes}, os.path.join(DATA, "changes", f"{AS_OF}.json"))
dump_json(data, os.path.join(SITE, "data", "latest.json"))
dump_json(data, os.path.join(SITE, "data", "history", f"{AS_OF}.json"))

tables = [
 ("T01_city_policy_quota.csv", policies, policy_cols),
 ("T02_landing_case.csv", cases, case_cols),
 ("T03_entity_detail.csv", entities, entity_cols),
 ("T04_daily_update_log.csv", logs, log_cols),
 ("T05_distribution_log.csv", [], ["distribution_id","batch_id","run_date","channel","content_type",
    "content_title","payload_format","file_count","file_size_kb","record_count","data_scope",
    "target_address","verification_status_scope","publish_status","published_at","operator","error_message","created_at"]),
 ("T06_metric_dict.csv", metric_rows, metric_cols),
 ("T07_source_verification.csv", source_rows, source_cols),
 ("T08_quota_change_history.csv", changes, change_cols),
 ("T09_dim_code.csv", dim_rows, dim_cols),
 ("T10_quota_master.csv", quota_master, qm.quota_master_cols),
]
for fn, rows, cols in tables:
    dump_csv(rows, cols, os.path.join(DATA, fn))

print(json.dumps({"policies":len(policies),"cases":len(cases),"entities":len(entities),
                  "sources":len(sources),"changes":len(changes),"metrics":len(metric_rows),
                  "dims":len(dim_rows),"quota_master":len(quota_master),"quota_check":quota_check,
                  "csv_files":len(tables)}, ensure_ascii=False))
