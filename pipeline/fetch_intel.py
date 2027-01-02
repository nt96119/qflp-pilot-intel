# -*- coding: utf-8 -*-
"""云端公开情报抓取器（纯 Python 标准库，零第三方依赖）。

- 仅抓公开 RSS / GDELT / 官方列表页，不登录、不绕过反爬、不采自然人隐私；
- 时间窗口按北京时间 T-7 00:00 ~ T 现在；URL 规范化 + 标题指纹去重；
- 核验分级 V1（官方白名单域）/ V2（≥2 独立注册域且核心事实一致）/ V3（单源待核）/ V4（冲突冻结）；
- 仅 V1/V2 允许进入自动合并；V3/V4 进待审队列，绝不自动对外发布。
"""
import argparse
import concurrent.futures
import gzip
import hashlib
import html as _htmllib
import io
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

# GitHub Actions runner 无 IPv6 出口：部分政府网站（青岛/重庆等）为双栈域名，
# DNS 返回 AAAA 优先时 connect 报 Network is unreachable。统一强制 IPv4 解析。
_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)


socket.getaddrinfo = _ipv4_getaddrinfo

CST = timezone(timedelta(hours=8))
UA = "qflp-intel-bot/1.0 (+public-data; GitHub Actions)"
TRACKING = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
            "spm", "from", "ref", "share_token", "fbclid", "gclid"}
OFFICIAL_SUFFIX = (".gov.cn", ".safe.gov.cn", ".ndrc.gov.cn", ".pbc.gov.cn",
                   ".csrc.gov.cn", ".amac.org.cn", ".gov.hk", ".gov.mo")
KEYWORDS = ("QFLP", "QDLP", "QDIE", "QDII", "QFII", "RQFII", "合格境外有限合伙人", "合格境内有限合伙人",
            "合格境内机构投资者", "合格境内投资企业", "境外上市", "境外放款", "境外贷款",
            "跨境投融资", "离岸金融", "外债", "境外投资", "境外发债")
POLICY_WORDS = ("办法", "试点", "通知", "批复", "细则", "政策", "额度", "意见",
                "指引", "公告", "管理", "实施方案", "扩容", "增发")
CASE_WORDS = ("落地", "设立", "备案", "首单", "签约", "基金", "投资", "获批")
QUOTA_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(亿|万)?\s*(美元|人民币|元)")
DATE_RE = re.compile(r"(20\d{2})[-/年.](\d{1,2})[-/月.](\d{1,2})")


def now_cst():
    return datetime.now(CST)


def norm_url(url):
    try:
        p = urllib.parse.urlsplit(url.strip())
        q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query) if k.lower() not in TRACKING]
        host = p.netloc.lower()
        path = p.path.rstrip("/") or "/"
        return urllib.parse.urlunsplit((p.scheme.lower(), host, path,
                                        urllib.parse.urlencode(q), ""))
    except Exception:
        return url.strip()


def norm_title(title):
    s = re.sub(r"[\s\W_]+", "", (title or "").lower())
    return s


def fingerprint(title, date, url):
    host = urllib.parse.urlsplit(url).netloc.lower()
    raw = f"{norm_title(title)}|{date}|{host}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


def reg_domain(url):
    host = urllib.parse.urlsplit(url).netloc.lower().split(":")[0]
    parts = host.split(".")
    return ".".join(parts[-3:]) if len(parts) >= 3 and parts[-2] in ("com", "gov", "org", "net") else ".".join(parts[-2:])


def is_official(url):
    host = urllib.parse.urlsplit(url).netloc.lower()
    return any(host.endswith(s) or host == s.lstrip(".") for s in OFFICIAL_SUFFIX)


def is_gnews(url):
    """Google News RSS 聚合跳转链接（news.google.com/rss/articles/...）。"""
    p = urllib.parse.urlsplit(url)
    host = p.netloc.lower()
    return host.endswith("news.google.com") and "/rss/articles/" in p.path


def resolve_gnews(url, timeout=12):
    """跟随 Google News 跳转链接取最终媒体原文 URL；失败返回空串（保留聚合链接，不阻断入库）。"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            final = resp.geturl()
        host = urllib.parse.urlsplit(final).netloc.lower()
        if not host or "google.com" in host or "gstatic.com" in host:
            return ""
        return final
    except Exception:
        return ""


def http_get(url, timeout=15, retries=1):
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "application/xml,application/json,text/html,*/*",
                "Accept-Encoding": "gzip",
            })
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                return resp.status, raw
        except Exception as e:
            last = e
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise last


def parse_date(s):
    if not s:
        return None
    try:
        dt = parsedate_to_datetime(s)
        return dt.astimezone(CST).date().isoformat() if dt.tzinfo else dt.date().isoformat()
    except Exception:
        pass
    m = DATE_RE.search(s)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return None


def clean_text(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


# 官网静态列表页结构：外汇局政策法规/要闻发布（li > dt > a[title=完整标题] + <dd>YYYY-MM-DD</dd>）
SAFE_LIST_RE = re.compile(
    r'<dt\s*>\s*<a\s+href="([^"]+)"[^>]*?title="([^"]{4,200})"[^>]*>.*?</dt>\s*<dd>\s*(20\d{2}-\d{2}-\d{2})\s*</dd>',
    re.S)


def extract_html_list(feed, html, base):
    """官网静态列表页直采（非核心通道，解析失败不影响主链路）。"""
    items = []
    for href, title, pub in SAFE_LIST_RE.findall(html):
        t = clean_text(title)
        u = urllib.parse.urljoin(base, href)
        if t and u:
            items.append({"title": t, "url": u, "publish_date": pub,
                          "summary": "", "source_name": feed["name"], "publisher_url": "",
                          "channel": feed["id"]})
    return items


def _clean_attr(s):
    """属性值清洗：反转义实体 + 去标签 + 压缩空白。"""
    return clean_text(_htmllib.unescape(s or ""))


def extract_html_list_generic(feed, html, base):
    """地方金融局列表页通用直采，兼容三种常见静态结构：
    1) TRS 型：北京/重庆/青岛  <li><a href title>..</a><span>2026-12-25</span></li>
    2) 上海型：<li><a title href>..<div class="ejfzggxwright"> [2026-12-31] </div></li>
    3) 广州型：<li> <span>2026-12-24</span> <a href title>..</a> </li>
    仅取「同一 li 块内含链接且含日期」的条目；标题取 title 属性（回退锚文本），
    短于 8 字符视为导航噪声丢弃；后续仍需过关键词分类与时间窗口过滤。"""
    items = []
    seen = set()
    for block in re.findall(r"<li[^>]*>.*?</li>", html, re.S):
        if "<a" not in block.lower():
            continue
        dm = DATE_RE.search(block)
        if not dm:
            continue
        m = re.search(r'<a\s[^>]*?href=["\']([^"\']+)["\']', block, re.I)
        if not m:
            continue
        href = _htmllib.unescape(m.group(1)).strip()
        if href.startswith(("javascript", "#", "mailto")):
            continue
        tm = (re.search(r'title="([^"]{8,300})"', block, re.S)
              or re.search(r"title='([^']{8,300})'", block, re.S))
        if tm:
            title = _clean_attr(tm.group(1))
        else:
            am = re.search(r"<a\s[^>]*?>(.*?)</a>", block, re.I | re.S)
            title = _clean_attr(am.group(1)) if am else ""
        if len(title) < 8:
            continue
        u = urllib.parse.urljoin(base, href)
        if not u.lower().startswith("http") or u in seen:
            continue
        try:
            if urllib.parse.urlsplit(u).path.rstrip("/") in ("", "/index.html"):
                continue  # 指向站点首页/栏目壳的链接，非文章页
        except Exception:
            continue
        seen.add(u)
        pub = f"{int(dm.group(1)):04d}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}"
        items.append({"title": title, "url": u, "publish_date": pub,
                      "summary": "", "source_name": feed["name"], "publisher_url": "",
                      "channel": feed["id"]})
    return items


def extract_json_list(feed, raw):
    """官网 JSON 数据接口直采：证监会 /searchList/{channelid}（title/url/publishedTimeStr）。"""
    items = []
    obj = json.loads(raw.decode("utf-8"))
    for it in (obj.get("data") or {}).get("results") or []:
        t = clean_text(it.get("title") or "")
        u = (it.get("url") or "").strip()
        if u.startswith("//"):
            u = "https:" + u
        pub = parse_date((it.get("publishedTimeStr") or "").strip())
        if t and u:
            items.append({"title": t, "url": u, "publish_date": pub or "",
                          "summary": "", "source_name": feed["name"], "publisher_url": "",
                          "channel": feed["id"]})
    return items


def fetch_feed(feed, cfg):
    url = feed["url"]
    if "{query}" in url:
        url = url.replace("{query}", urllib.parse.quote_plus(feed.get("query", "QFLP")))
    status, raw = http_get(url, timeout=cfg.get("timeout", 15), retries=cfg.get("retries", 1))
    items = []
    kind = feed.get("kind", "rss")
    if kind == "rss":
        root = ET.fromstring(raw)
        for it in root.findall(".//item"):
            title = clean_text(it.findtext("title"))
            link = (it.findtext("link") or "").strip()
            pub = parse_date(it.findtext("pubDate"))
            desc = clean_text(it.findtext("description"))[:500]
            src_el = it.find("source")
            src_name = clean_text(src_el.text) if src_el is not None else ""
            src_url = (src_el.get("url") or "").strip() if src_el is not None else ""
            if title and link:
                items.append({"title": title, "url": link, "publish_date": pub or "",
                              "summary": desc, "source_name": src_name, "publisher_url": src_url,
                              "channel": feed["id"]})
    elif kind == "html_list":
        text = raw.decode("utf-8", "replace")
        items = extract_html_list(feed, text, url)
        if not items:
            items = extract_html_list_generic(feed, text, url)
    elif kind == "json_api":
        items = extract_json_list(feed, raw)
    elif kind == "gdelt":
        obj = json.loads(raw.decode("utf-8"))
        for a in obj.get("articles", []):
            title = clean_text(a.get("title"))
            link = (a.get("url") or "").strip()
            sd = a.get("seendate") or ""
            pub = parse_date(sd[:8]) if len(sd) >= 8 else ""
            if title and link:
                items.append({"title": title, "url": link, "publish_date": pub or "",
                              "summary": "", "source_name": a.get("domain", ""), "channel": feed["id"]})
    return {"id": feed["id"], "name": feed["name"], "core": bool(feed.get("core", False)),
            "http": status, "count": len(items), "items": items}


def classify(item):
    text = f"{item['title']} {item.get('summary','')}"
    up = text.upper()
    if not any(k.upper() in up for k in KEYWORDS):
        return None
    if "QDII" in up:
        ptype = "QDII"
    elif "QDIE" in up:
        ptype = "QDIE"
    elif "QDLP" in up or "合格境内有限合伙人" in text:
        ptype = "QDLP"
    elif "QFLP" in up or "合格境外有限合伙人" in text:
        ptype = "QFLP"
    else:
        ptype = "综合"
    kind = "policy" if any(w in text for w in POLICY_WORDS) else ("case" if any(w in text for w in CASE_WORDS) else "policy")
    # 额度仅做保守抽取，绝不自动进入合计
    quota_val, quota_cur, quota_scope = None, None, ""
    m = QUOTA_RE.search(text)
    if m and any(w in text for w in ("总额度", "试点额度", "额度增至", "额度扩容", "获批额度", "核定额度")):
        val = float(m.group(1))
        if m.group(2) == "万":
            val /= 10000.0
        quota_val = round(val, 4)
        quota_cur = "USD" if m.group(3) == "美元" else "CNY"
        quota_scope = "媒体转述额度（待核验，不合计）"
    return {"pilot_type": ptype, "record_kind": kind,
            "quota_value": quota_val, "quota_currency": quota_cur, "quota_scope": quota_scope,
            "evidence_quote": text[:300]}


def build_city_index(cities):
    """按名称长度降序建立匹配索引，避免短名子串抢占长名（如「吉林」误命中「吉林省」）。"""
    terms = []
    for c in cities:
        name = c.get("city_name", "")
        if not name:
            continue
        terms.append((name, name, c.get("city_code", "")))
        base = name[:-1] if name.endswith("市") else name
        if len(base) >= 2 and base != name:
            terms.append((base, name, c.get("city_code", "")))
    terms.sort(key=lambda x: -len(x[0]))
    return terms


def match_city(text, cities=None, city_index=None):
    idx = city_index or build_city_index(cities or [])
    for term, name, code in idx:
        pos = text.find(term)
        while pos >= 0:
            after = text[pos + len(term):pos + len(term) + 1]
            # 简称不得紧贴「省」，避免「吉林省」被误判为「吉林市」
            if not (term != name and after == "省"):
                return name, code
            pos = text.find(term, pos + 1)
    return "全国", "全国"


def build_city_feeds(cities, today, cfg):
    """生成全国地级市分片定向巡检 feed；默认 7 天覆盖全部 341 市，可一键全量。"""
    cs = cfg.get("city_scan") or {}
    if not cs.get("enabled"):
        return [], {"enabled": False}
    full = os.environ.get("QFLP_FULL_CITY_SCAN", "").strip() == "1"
    shards = max(1, int(cs.get("shards", 7)))
    shard = datetime.strptime(today, "%Y-%m-%d").toordinal() % shards
    selected = cities if full else [c for i, c in enumerate(cities) if i % shards == shard]
    feeds = []
    for c in selected:
        name = c.get("city_name", "")
        base = name[:-1] if name.endswith("市") else name
        if not base:
            continue
        q = cs.get("query_template", '"{city}" QFLP').replace("{city}", base)
        feeds.append({
            "id": f"city_{c.get('city_code', name)}",
            "name": f"地级市定向 · {name}",
            "kind": cs.get("kind", "rss"),
            "core": bool(cs.get("core", False)),
            "query": q,
            "url": cs.get("url", "https://news.google.com/rss/search?q={query}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"),
        })
    return feeds, {
        "enabled": True, "full_scan": full, "shards": shards,
        "shard": None if full else shard, "cities_total": len(cities),
        "cities_scanned": len(feeds),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--cities", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--window-days", type=int, default=7)
    ap.add_argument("--target-date", default="")
    args = ap.parse_args()

    cfg = json.load(open(args.config, encoding="utf-8"))
    cities = json.load(open(args.cities, encoding="utf-8"))["cities"]
    city_index = build_city_index(cities)
    base = json.load(open(args.baseline, encoding="utf-8"))
    today = args.target_date or now_cst().strftime("%Y-%m-%d")
    start = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=args.window_days)).date().isoformat()

    known_urls = {norm_url(s.get("source_url", "")) for s in base.get("sources", []) if s.get("source_url")}
    known_fp = set()
    for s in base.get("sources", []):
        known_fp.add(fingerprint(s.get("source_name", ""), s.get("publish_date", ""), s.get("source_url", "")))
    fp_file = os.path.join(os.path.dirname(args.baseline), "fingerprints.json")
    if os.path.exists(fp_file):
        known_fp.update(json.load(open(fp_file, encoding="utf-8")))

    city_feeds, city_scan_meta = build_city_feeds(cities, today, cfg)
    feeds = cfg["feeds"] + city_feeds
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=cfg.get("max_workers", 8)) as ex:
        futs = {ex.submit(fetch_feed, f, cfg): f for f in feeds}
        for fut in concurrent.futures.as_completed(futs):
            f = futs[fut]
            try:
                results.append(fut.result())
            except Exception as e:
                results.append({"id": f["id"], "name": f["name"], "core": bool(f.get("core", False)),
                                "http": 0, "count": 0, "items": [], "error": f"{type(e).__name__}: {str(e)[:160]}"})

    core = [r for r in results if r["core"]]
    core_fail = sum(1 for r in core if r.get("http", 0) >= 400 or r.get("http", 0) == 0) / max(1, len(core))
    abort = core_fail > 0.5

    # 汇总与去重（第一遍：窗口 / 已知去重 / 分类过滤）
    staged = []
    for r in results:
        for it in r.get("items", []):
            if it.get("publish_date") and not (start <= it["publish_date"] <= today):
                continue
            if not it.get("publish_date"):
                continue  # 无日期不自动发布
            raw_u = norm_url(it["url"])
            if not raw_u or raw_u in known_urls:
                continue
            if fingerprint(it["title"], it["publish_date"], raw_u) in known_fp:
                continue
            cls = classify(it)
            if not cls:
                continue
            staged.append((it, raw_u, cls))

    # 解析 Google News 聚合跳转链接，还原真实媒体原文域（保住 V1 官方域 / V2 双源核验能力）
    gnews_urls = sorted({raw_u for _, raw_u, _ in staged if is_gnews(raw_u)})
    resolved = {}
    if gnews_urls:
        res_timeout = int(cfg.get("resolve_timeout", 12))
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, cfg.get("max_workers", 6))) as ex:
            futs = {ex.submit(resolve_gnews, u, res_timeout): u for u in gnews_urls}
            for fut in concurrent.futures.as_completed(futs):
                u = futs[fut]
                try:
                    resolved[u] = fut.result() or ""
                except Exception:
                    resolved[u] = ""

    pool = {}
    for it, raw_u, cls in staged:
        u = raw_u
        real = resolved.get(raw_u) or ""
        if real:
            ru = norm_url(real)
            if ru and ru not in known_urls:
                u = ru
        if u in known_urls:
            continue
        fp = fingerprint(it["title"], it["publish_date"], u)
        if fp in known_fp:
            continue
        if u != raw_u and fingerprint(it["title"], it["publish_date"], raw_u) in known_fp:
            continue  # 聚合域名下的旧指纹也视为已知，避免切换链接后重复入库
        city, code = match_city(f"{it['title']} {it.get('summary','')}", city_index=city_index)
        # 真实媒体域判定：优先用跳转解析结果，其次用 RSS <source url> 给出的发布方官址
        ref_u = u
        if is_gnews(u):
            pu = (it.get("publisher_url") or "").strip()
            if pu.startswith("http"):
                ref_u = pu
        rec = {**it, "url": u, "norm_url": u, "fingerprint": fp, "city_name": city, "city_code": code,
               **cls, "official": is_official(u) or is_official(ref_u), "domain": reg_domain(ref_u)}
        key = it["title"].strip().lower()
        if key not in pool:
            pool[key] = rec
            pool[key]["domains"] = {rec["domain"]}
            pool[key]["channels"] = {rec["channel"]}
        else:
            pool[key]["domains"].add(rec["domain"])
            pool[key]["channels"].add(rec["channel"])
            if rec["official"]:
                pool[key]["url"] = rec["url"]
                pool[key]["norm_url"] = rec["norm_url"]
                pool[key]["official"] = True

    verified, pending = [], []
    for rec in pool.values():
        rec["domains"] = sorted(rec["domains"])
        rec["channels"] = sorted(rec["channels"])
        # V4 冲突：同城市同类型同窗口出现不同明确额度数值
        conflicts = [x for x in pool.values()
                     if x is not rec and x["city_name"] == rec["city_name"]
                     and x["pilot_type"] == rec["pilot_type"]
                     and x["quota_value"] and rec["quota_value"]
                     and abs(x["quota_value"] - rec["quota_value"]) > 0.001]
        if conflicts:
            rec["verification_status"] = "存疑"
            rec["verification_level"] = "V4"
            rec["verification_method"] = "同地区同类型额度冲突冻结"
            pending.append(rec)
        elif rec["official"]:
            rec["verification_status"] = "已核验"
            rec["verification_level"] = "V1"
            rec["verification_method"] = "官方白名单域原文比对"
            rec["credibility_level"] = "A-官方原文"
            verified.append(rec)
        elif len(rec["domains"]) >= 2:
            rec["verification_status"] = "已核验"
            rec["verification_level"] = "V2"
            rec["verification_method"] = "双源交叉（独立注册域）"
            rec["credibility_level"] = "B-权威转载"
            verified.append(rec)
        else:
            rec["verification_status"] = "待核验"
            rec["verification_level"] = "V3"
            rec["verification_method"] = "单源待核"
            rec["credibility_level"] = "C-一般媒体"
            pending.append(rec)

    out = {
        "meta": {"target_date": today, "window_start": start, "window_days": args.window_days,
                 "generated_at": now_cst().isoformat(timespec="seconds"),
                 "core_feed_fail_rate": round(core_fail, 4), "abort": abort,
                 "feeds_total": len(results), "feeds_ok": sum(1 for r in results if r.get("http", 0) == 200),
                 "candidates_verified": len(verified), "candidates_pending": len(pending),
                 "city_scan": city_scan_meta},
        "feed_status": [{k: v for k, v in r.items() if k != "items"} for r in results],
        "verified": verified, "pending": pending,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    known_fp.update(r["fingerprint"] for r in verified + pending)
    with open(fp_file, "w", encoding="utf-8") as f:
        json.dump(sorted(known_fp), f, ensure_ascii=False)
    print(json.dumps(out["meta"], ensure_ascii=False))
    if abort:
        sys.exit(3)


if __name__ == "__main__":
    main()
