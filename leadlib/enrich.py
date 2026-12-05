"""联系方式提取：抓取公司官网，正则提取电话 / 邮箱，回填线索。

仅标准库（urllib + re），无第三方依赖；对 UTF-8 / GBK 网页自适应解码。
"""
from __future__ import annotations

import os
import re
import urllib.error
import urllib.request
from html import unescape

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_MAILTO_RE = re.compile(r"""mailto:([^"'\s>?]+)""", re.I)
_TEL_RE = re.compile(r"""tel:([^"'\s>]+)""", re.I)

_PHONE_PATTERNS = [
    re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),           # 手机号
    re.compile(r"(?<!\d)0\d{2,3}[- ]?\d{7,8}(?!\d)"),  # 座机
    re.compile(r"(?<!\d)(?:400|800)[- ]?\d{3}[- ]?\d{4}(?!\d)"),  # 400/800
]

# 过滤掉明显不是真实邮箱的（图片/资源/占位符）
_BAD_EMAIL_SUFFIX = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js", ".woff", ".woff2", ".ico")
_BAD_EMAIL_HINTS = ("example.com", "yourdomain", "sentry", "wixpress", "email.com", "test.com")


def normalize_url(url: str) -> str:
    """补全协议头，返回可访问的 URL；空则返回空串。"""
    url = (url or "").strip()
    if not url:
        return ""
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    return url


def _decode(body: bytes, charset: str | None = None) -> str:
    """自适应解码：优先 UTF-8，其次 Content-Type 声明的 charset，再 GB18030 兜底。"""
    candidates = ["utf-8"]
    if charset and charset.lower() not in ("utf-8", "utf8"):
        candidates.append(charset)
    candidates.append("gb18030")
    for enc in candidates:
        try:
            return body.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return body.decode("latin-1", errors="replace")


def fetch_html(url: str, timeout: int = 12) -> str:
    """抓取网页 HTML 文本（前 2MB），自动识别编码。"""
    url = normalize_url(url)
    if not url:
        raise ValueError("官网地址为空")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,text/plain"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read(2_000_000)
        charset = None
        m = re.search(r"charset=([\w-]+)", resp.headers.get("Content-Type", ""), re.I)
        if m:
            charset = m.group(1)
        return _decode(body, charset)


def _clean_digits(p: str) -> str:
    return re.sub(r"\D", "", p)


def _valid_phone(p: str) -> bool:
    digits = _clean_digits(p)
    if not (7 <= len(digits) <= 13):
        return False
    if len(set(digits)) <= 2:  # 全同 / 只有两种数字的假号码
        return False
    return True


def extract_emails(text: str) -> list[str]:
    """从文本提取邮箱（去重、过滤图片/占位符）。"""
    seen: set[str] = set()
    out: list[str] = []
    for m in _EMAIL_RE.findall(text):
        e = m.strip(".").lower()
        if e.endswith(_BAD_EMAIL_SUFFIX):
            continue
        if any(h in e for h in _BAD_EMAIL_HINTS):
            continue
        if e in seen:
            continue
        seen.add(e)
        out.append(e)
    return out


def extract_phones(text: str) -> list[str]:
    """从文本提取电话（手机 / 座机 / 400-800，去重）。"""
    seen: set[str] = set()
    out: list[str] = []
    for pat in _PHONE_PATTERNS:
        for m in pat.findall(text):
            if not _valid_phone(m):
                continue
            key = _clean_digits(m)
            if key in seen:
                continue
            seen.add(key)
            out.append(m.strip(" -"))
    return out


def extract_contacts(html: str) -> dict:
    """从 HTML 提取电话与邮箱，返回 {phones:[], emails:[]}（各最多 5 个）。"""
    emails = extract_emails(html)
    for m in _MAILTO_RE.findall(html):
        e = unescape(m).strip().lower().split("?")[0]
        if e and not e.endswith(_BAD_EMAIL_SUFFIX) and e not in emails:
            emails.append(e)

    phones = extract_phones(html)
    for m in _TEL_RE.findall(html):
        p = unescape(m).strip()
        if not _valid_phone(p):
            continue
        key = _clean_digits(p)
        if not any(_clean_digits(x) == key for x in phones):
            phones.append(p)

    return {"phones": phones[:5], "emails": emails[:5]}


def find_website(company: str, num: int = 5) -> str:
    """无官网时，用 Serper/Bing 搜「公司名 官网」返回第一个真实官网 URL（无则空串）。

    仅当配置了 SERPER_API_KEY 或 BING_API_KEY 时生效；用于打通
    「搜索 → 存线索 → 抓官网电话」闭环（天眼查/高德等不返回官网时兜底）。
    """
    from . import search  # 延迟导入，避免循环依赖
    company = (company or "").strip()
    if not company:
        return ""
    hits: list[dict] = []
    try:
        if os.environ.get("SERPER_API_KEY"):
            hits = search._search_serper(f"{company} 官网", os.environ["SERPER_API_KEY"], num)
        elif os.environ.get("BING_API_KEY"):
            hits = search._search_bing(f"{company} 官网", os.environ["BING_API_KEY"], num)
    except Exception:  # noqa: BLE001
        return ""
    for h in hits:
        u = str(h.get("url") or "").strip()
        if not re.match(r"^https?://", u):
            continue
        low = u.lower()
        if any(k in low for k in ("linkedin.com", "facebook.com", "twitter.com", "weibo.com",
                                  "amap.com", "dianping.com", "tianyancha.com", "qcc.com",
                                  "aiqicha.baidu.com", "map.baidu.com", "maps.google",
                                  "zhihu.com", "weixin")):
            continue
        return u
    return ""


def enrich_lead(lead: dict, timeout: int = 12) -> dict:
    """抓取线索官网提取联系方式。返回 {phones, emails, url, error?}。"""
    url = normalize_url(lead.get("website") or "")
    if not url:
        # 无官网：尝试用 Serper/Bing 自动补全官网（走通「搜→存→抓官网」闭环）
        url = find_website(lead.get("company") or "")
        if not url:
            return {"phones": [], "emails": [], "url": "",
                    "error": "线索没有官网地址，且未配置 Serper/Bing 无法自动补全官网"}
    try:
        html = fetch_html(url, timeout)
    except urllib.error.URLError as e:
        return {"phones": [], "emails": [], "url": url, "error": f"无法访问官网：{e.reason}"}
    except Exception as e:  # noqa: BLE001
        return {"phones": [], "emails": [], "url": url, "error": f"抓取失败：{e}"}
    result = extract_contacts(html)
    result["url"] = url
    return result
