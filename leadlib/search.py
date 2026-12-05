"""联网获客搜索：多后端可插拔。

后端：
- ``agent``（默认）：生成多角度搜索词 + 已有公司清单，供 DSH Agent 用
  web_search / web_fetch 完成真实获客（流程见 SKILL.md）。
- ``serper``：serper.dev 的 Google 搜索 API，环境变量 ``SERPER_API_KEY``。
- ``bing``：Azure Bing Search API，环境变量 ``BING_API_KEY``。
- ``qcc``：企查查开放平台，环境变量 ``QCC_API_KEY`` + ``QCC_SECRET_KEY``。
- ``tyc``：天眼查开放平台（个人手机号注册即可，免费版每日约 500 次），
  环境变量 ``TYC_TOKEN``。
- ``linkedin``：LinkedIn 公司主页检索（经 Serper/Bing 执行
  ``site:linkedin.com/company`` 搜索），环境变量 ``SERPER_API_KEY`` 或
  ``BING_API_KEY`` 任一即可。
- ``cnbiz``：CNBizAPI 企业工商信息（数据来自国家企业信用信息公示系统，
  个人邮箱注册即可，免费 200 次/月），环境变量 ``CNBIZ_API_KEY``。
- ``amap``：高德地图 POI 关键词搜索（个人认证免费 5000 次/月，可返回
  商户电话），环境变量 ``AMAP_API_KEY``（Web 服务 key）。

仅使用标准库，无需 pip 安装第三方依赖；各第三方平台需自行申请对应 API 密钥。
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.parse
import urllib.request

DEFAULT_MAX_QUERIES = 8

# 后端注册表：name -> {label, envs(必需密钥), any_of(envs 满足其一即可)}
BACKENDS: dict[str, dict] = {
    "agent":    {"label": "Agent 模式（由 AI 执行）", "envs": [], "any_of": False},
    "serper":   {"label": "Serper (Google)", "envs": ["SERPER_API_KEY"], "any_of": False},
    "bing":     {"label": "Bing", "envs": ["BING_API_KEY"], "any_of": False},
    "qcc":      {"label": "企查查", "envs": ["QCC_API_KEY", "QCC_SECRET_KEY"], "any_of": False},
    "tyc":      {"label": "天眼查", "envs": ["TYC_TOKEN"], "any_of": False},
    "linkedin": {"label": "LinkedIn 公司主页", "envs": ["SERPER_API_KEY", "BING_API_KEY"], "any_of": True},
    "cnbiz":    {"label": "CNBizAPI 企业工商信息（免费200次/月）", "envs": ["CNBIZ_API_KEY"], "any_of": False},
    "amap":     {"label": "高德地图 POI（含电话，免费5000次/月）", "envs": ["AMAP_API_KEY"], "any_of": False},
}


def sources_status() -> list[dict]:
    """各搜索后端及其密钥配置情况（供 CLI / Web 提示）。"""
    out = []
    for name, meta in BACKENDS.items():
        envs = meta["envs"]
        present = [e for e in envs if os.environ.get(e)]
        if not envs:
            configured = True
        elif meta["any_of"]:
            configured = bool(present)
        else:
            configured = len(present) == len(envs)
        out.append({
            "name": name, "label": meta["label"], "configured": configured,
            "envs": envs, "missing": [e for e in envs if e not in present],
        })
    return out


def build_queries(
    industry: str = "",
    region: str = "",
    company_type: str = "",
    keywords: list[str] | None = None,
    max_q: int = DEFAULT_MAX_QUERIES,
) -> list[str]:
    """按行业/地域/公司类型构造多角度搜索词，去重后返回。"""
    base = " ".join(x for x in (region, industry, company_type) if x).strip()
    if not base:
        base = (industry or region or company_type or "行业").strip()

    patterns = [
        "{b} 企业名录",
        "{b} 公司名单",
        "{b} 公司 官网",
        "{b} 供应商 厂家",
        "{b} 公司 电话 联系方式",
        "{b} 排行榜 前十 排名",
    ]
    queries = [p.format(b=base) for p in patterns]

    if industry and region:
        queries.append(f"{industry} {region} site:qcc.com")
        queries.append(f"{industry} {region} site:aiqicha.baidu.com")
        queries.append(f"{industry} {region} 招聘 官网")

    if keywords:
        for kw in keywords:
            queries.append(f"{base} {kw}")

    # 去重、保序、限长
    seen: set[str] = set()
    out: list[str] = []
    for q in queries:
        if q and q not in seen:
            seen.add(q)
            out.append(q)
    return out[:max_q]


def _search_serper(query: str, api_key: str, num: int = 10) -> list[dict]:
    url = "https://google.serper.dev/search"
    payload = json.dumps({"q": query, "num": num}).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload,
        headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    results = []
    for item in data.get("organic", [])[:num]:
        results.append({
            "title": item.get("title", ""),
            "url": item.get("link", ""),
            "snippet": item.get("snippet", ""),
        })
    return results


def _search_bing(query: str, api_key: str, num: int = 10) -> list[dict]:
    endpoint = os.environ.get("BING_ENDPOINT", "https://api.bing.microsoft.com/v7.0/search")
    url = endpoint + "?" + urllib.parse.urlencode({"q": query, "count": num, "mkt": "zh-CN"})
    req = urllib.request.Request(url, headers={"Ocp-Apim-Subscription-Key": api_key})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    results = []
    for item in data.get("webPages", {}).get("value", [])[:num]:
        results.append({
            "title": item.get("name", ""),
            "url": item.get("url", ""),
            "snippet": item.get("snippet", ""),
        })
    return results


def _search_qcc(query: str, api_key: str, secret_key: str, num: int = 10) -> list[dict]:
    """企查查开放平台 ECIV4/Search：签名 md5(key+timespan+secret) 大写，Header 带 Token/Timespan/Sign。"""
    timespan = str(int(time.time()))
    sign = hashlib.md5((api_key + timespan + secret_key).encode("utf-8")).hexdigest().upper()
    params = urllib.parse.urlencode({"key": query, "searchType": 1, "pageSize": num, "pageIndex": 1})
    url = f"https://api.qichacha.com/ECIV4/Search?{params}"
    req = urllib.request.Request(url, headers={"Token": api_key, "Timespan": timespan, "Sign": sign})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    results = []
    for item in (data.get("Result") or [])[:num]:
        snippet = " ".join(str(x) for x in (item.get("OperName"), item.get("Status"), item.get("Address")) if x)
        results.append({"title": item.get("Name", ""), "url": item.get("Url", ""), "snippet": snippet})
    return results


def _normalize_site_url(value) -> str:
    """把 websiteList/website 字段规范化为第一个 http(s) URL（无则空串）。"""
    if isinstance(value, list):
        value = "; ".join(str(x).strip() for x in value if x)
    value = str(value or "").strip()
    for w in value.replace("；", ";").replace(" ", ";").split(";"):
        w = w.strip().strip(",").strip("，")
        if not w:
            continue
        if not w.lower().startswith(("http://", "https://")):
            w = "https://" + w
        return w
    return ""


def _search_tyc(query: str, token: str, num: int = 10) -> list[dict]:
    """天眼查开放平台免费版：企业搜索接口 search/2.0，Header Authorization 带 token。"""
    url = "https://open.api.tianyancha.com/services/open/search/2.0?" + urllib.parse.urlencode(
        {"keyword": query, "pageSize": num, "pageNum": 1},
    )
    req = urllib.request.Request(url, headers={"Authorization": token})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"天眼查请求失败（HTTP {e.code}）：{body[:200]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"天眼查网络错误：{e.reason}") from e

    # 兼容多种返回结构：result.items（search/2.0）或 result 直接数组
    result = data.get("result") if isinstance(data, dict) else None
    if isinstance(result, dict):
        items = result.get("items") or result.get("list") or result.get("data")
    elif isinstance(result, list):
        items = result
    else:
        items = None
    if not isinstance(items, list):
        raise RuntimeError(f"天眼查返回异常：{str(data)[:200]}")

    results = []
    for item in items[:num]:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or item.get("companyName") or ""
        if not name:
            continue
        legal = item.get("legalPersonName") or item.get("operName") or ""
        status = item.get("regStatus") or item.get("status") or ""
        capital = item.get("regCapital") or ""
        credit = item.get("creditCode") or item.get("uscc") or ""
        address = item.get("address") or item.get("regLocation") or ""
        website = item.get("websiteList") or item.get("website") or ""
        if isinstance(website, list):
            website = "; ".join(str(x).strip() for x in website if x)
        website = str(website or "").strip()
        site_url = _normalize_site_url(website)
        parts = [p for p in (f"法人 {legal}" if legal else "", status, capital, address, f"官网 {site_url}" if site_url else "") if p]
        snippet = "；".join(parts)
        results.append({
            "title": name,
            "url": site_url,
            "snippet": snippet,
            "company": name,
            "legal_person": legal,
            "reg_capital": capital,
            "credit_no": credit,
            "address": address,
            "status": status,
            "website": website,
        })
    return results


def _search_linkedin(query: str, num: int = 10) -> list[dict]:
    """LinkedIn 公司主页检索：经 Serper/Bing 执行 site:linkedin.com/company 搜索。"""
    q = f"site:linkedin.com/company {query}"
    if os.environ.get("SERPER_API_KEY"):
        return _search_serper(q, os.environ["SERPER_API_KEY"], num)
    if os.environ.get("BING_API_KEY"):
        return _search_bing(q, os.environ["BING_API_KEY"], num)
    raise RuntimeError("LinkedIn 检索需要 SERPER_API_KEY 或 BING_API_KEY 环境变量")


def _search_cnbiz(query: str, api_key: str, num: int = 10) -> list[dict]:
    """CNBizAPI 企业模糊搜索（免费 200 次/月，数据来自国家企业信用信息公示系统）。"""
    url = "https://api.cnbizapi.com/v1/company/search?" + urllib.parse.urlencode({"keyword": query})
    req = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"CNBizAPI 请求失败（HTTP {e.code}）：{body[:200]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"CNBizAPI 网络错误：{e.reason}") from e

    # 兼容多种返回结构：data 字段 / results 字段 / 顶层数组
    companies = data.get("data") if isinstance(data, dict) else data
    if companies is None and isinstance(data, dict):
        companies = data.get("results") or data.get("companies") or data.get("list") or []
    if not isinstance(companies, list):
        raise RuntimeError("CNBizAPI 返回格式异常")

    results = []
    for c in companies[:num]:
        if not isinstance(c, dict):
            continue
        name = c.get("company_name") or c.get("name") or c.get("company") or ""
        if not name:
            continue
        legal = c.get("legal_person") or c.get("legalPersonName") or ""
        status = c.get("company_status") or c.get("status") or ""
        address = c.get("company_address") or c.get("address") or ""
        scope = c.get("business_scope") or c.get("scope") or ""
        credit = c.get("credit_no") or c.get("creditCode") or c.get("uscc") or ""
        parts = [p for p in (f"法人 {legal}" if legal else "", status, address) if p]
        snippet = "；".join(parts)
        if scope:
            snippet = (snippet + "｜" if snippet else "") + scope[:100]
        results.append({
            "title": name,
            "url": "",
            "snippet": snippet,
            "company": name,
            "credit_no": credit,
            "legal_person": legal,
            "address": address,
            "business_scope": scope,
            "status": status,
        })
    return results


_AMAP_DROP = (
    "企业名录", "公司名单", "公司 官网", "公司官网", "官网",
    "供应商 厂家", "供应商", "厂家", "电话 联系方式", "联系方式",
    "公司 电话", "电话", "排行榜 前十 排名", "排行榜", "排名", "招聘",
)


def _amap_keyword(query: str) -> str:
    """把通用获客搜索词精简成适合高德 POI 的关键词。"""
    q = query.split(" site:", 1)[0]
    for w in _AMAP_DROP:
        q = q.replace(w, " ")
    return " ".join(q.split())


def _search_amap(query: str, api_key: str, num: int = 10) -> list[dict]:
    """高德地图 POI 关键词搜索：返回商户/公司名称、地址、电话（若有）、坐标、类型。"""
    keyword = _amap_keyword(query) or query
    offset = min(max(num, 1), 25)
    url = "https://restapi.amap.com/v3/place/text?" + urllib.parse.urlencode({
        "key": api_key, "keywords": keyword, "offset": offset, "page": 1,
    })
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"高德地图请求失败（HTTP {e.code}）：{body[:200]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"高德地图网络错误：{e.reason}") from e

    if str(data.get("status")) != "1":
        raise RuntimeError(f"高德地图返回错误：{data.get('info', '未知错误')}")

    results = []
    for p in (data.get("pois") or [])[:num]:
        if not isinstance(p, dict):
            continue
        name = p.get("name", "")
        if not name:
            continue
        tel = p.get("tel")
        if isinstance(tel, list):
            tel = "; ".join(str(x) for x in tel if x)
        tel = str(tel or "")
        address = p.get("address", "")
        location = p.get("location", "")
        ptype = p.get("type", "")
        district = p.get("adname", "")
        city = p.get("cityname", "")
        parts = [x for x in (district, address, f"电话 {tel}" if tel else "", ptype) if x]
        results.append({
            "title": name,
            "url": "",
            "snippet": "；".join(parts),
            "company": name,
            "phone": tel,
            "address": address,
            "location": location,
            "district": district,
            "city": city,
            "category": ptype,
        })
    return results


def _retry_on_qps(fn, retries: int = 2, delay: float = 1.2):
    """高德免费版 QPS 较低，遇到 CUQPS 超限时自动重试。"""
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            return fn()
        except RuntimeError as e:
            last = e
            if attempt < retries and "QPS" in str(e).upper():
                time.sleep(delay)
                continue
            raise
    raise last  # pragma: no cover


def run_search(backend: str, queries: list[str], num: int = 10) -> dict[str, list[dict]]:
    """对每个查询执行真实搜索，返回 {query: [结果...]}。"""
    if backend == "agent":
        raise ValueError("agent 后端不执行联网搜索")
    if backend == "serper":
        api_key = os.environ.get("SERPER_API_KEY", "")
        if not api_key:
            raise RuntimeError("缺少 SERPER_API_KEY 环境变量")
        return {q: _search_serper(q, api_key, num) for q in queries}
    if backend == "bing":
        api_key = os.environ.get("BING_API_KEY", "")
        if not api_key:
            raise RuntimeError("缺少 BING_API_KEY 环境变量")
        return {q: _search_bing(q, api_key, num) for q in queries}
    if backend == "qcc":
        api_key = os.environ.get("QCC_API_KEY", "")
        secret = os.environ.get("QCC_SECRET_KEY", "")
        if not api_key or not secret:
            raise RuntimeError("缺少 QCC_API_KEY / QCC_SECRET_KEY 环境变量")
        return {q: _search_qcc(q, api_key, secret, num) for q in queries}
    if backend == "tyc":
        token = os.environ.get("TYC_TOKEN", "")
        if not token:
            raise RuntimeError("缺少 TYC_TOKEN 环境变量")
        return {q: _search_tyc(q, token, num) for q in queries}
    if backend == "linkedin":
        return {q: _search_linkedin(q, num) for q in queries}
    if backend == "cnbiz":
        api_key = os.environ.get("CNBIZ_API_KEY", "")
        if not api_key:
            raise RuntimeError("缺少 CNBIZ_API_KEY 环境变量")
        return {q: _search_cnbiz(q, api_key, num) for q in queries}
    if backend == "amap":
        api_key = os.environ.get("AMAP_API_KEY", "")
        if not api_key:
            raise RuntimeError("缺少 AMAP_API_KEY 环境变量")
        out: dict[str, list[dict]] = {}
        seen_kw: set[str] = set()
        sent = 0
        for q in queries:
            kw = _amap_keyword(q) or q
            if kw in seen_kw:          # 精简后关键词重复，避免浪费配额
                out[q] = []
                continue
            seen_kw.add(kw)
            if sent:
                time.sleep(0.6)        # 高德免费版 QPS 较低，请求间隔 0.6s
            sent += 1
            out[q] = _retry_on_qps(lambda q=q: _search_amap(q, api_key, num))
        return out
    raise ValueError(f"不支持的搜索后端：{backend}")
