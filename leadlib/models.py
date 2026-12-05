"""数据模型：字段、状态机、可信度、时间与公司名规范化。

线索状态机（比 BigLead 多出 won/lost，构成完整销售漏斗）：
    new -> contacted -> qualified -> won / lost
                                  -> disqualified
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

# 状态机
STATUS_NEW = "new"
STATUS_CONTACTED = "contacted"
STATUS_QUALIFIED = "qualified"
STATUS_DISQUALIFIED = "disqualified"
STATUS_WON = "won"
STATUS_LOST = "lost"

STATUSES = [
    STATUS_NEW,
    STATUS_CONTACTED,
    STATUS_QUALIFIED,
    STATUS_DISQUALIFIED,
    STATUS_WON,
    STATUS_LOST,
]

STATUS_LABELS = {
    STATUS_NEW: "新线索",
    STATUS_CONTACTED: "已联系",
    STATUS_QUALIFIED: "已确认意向",
    STATUS_DISQUALIFIED: "已淘汰",
    STATUS_WON: "已成交",
    STATUS_LOST: "已流失",
}

# 可信度 0-3（3 最可信，交叉验证来源越多越高）
MAX_CREDIBILITY = 3

# 线索全部字段
LEAD_FIELDS = [
    "id", "company", "business", "industry", "region", "website",
    "phone", "email", "address", "contacts", "sources", "credibility",
    "status", "tags", "follow_up_date", "created_at", "updated_at", "notes",
]

# 联系人字段（一条线索可挂多个联系人）
CONTACT_FIELDS = ["name", "title", "phone", "email", "wechat", "linkedin"]

# 信息来源字段（交叉验证用）
SOURCE_FIELDS = ["name", "url", "trusted"]

# 用户角色
ROLE_ADMIN = "admin"
ROLE_USER = "user"
ROLES = [ROLE_ADMIN, ROLE_USER]

# 开发信语气与触达渠道
TONES = ["专业", "简洁", "热情", "幽默"]
CHANNELS = ["email", "wechat", "phone"]
CHANNEL_LABELS = {"email": "开发信邮件", "wechat": "微信打招呼", "phone": "电话开场白"}

# 东八区时区与时间工具
TZ = timezone(timedelta(hours=8))


def now_str() -> str:
    """当前时间（东八区），形如 2026-12-02T10:00:00+08:00。"""
    return datetime.now(TZ).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def credibility_icon(level: int) -> str:
    """可信度图标：3=★★★ 2=★★☆ 1=★☆☆ 0=☆☆☆。"""
    if level >= 3:
        return "★★★"
    if level == 2:
        return "★★☆"
    if level == 1:
        return "★☆☆"
    return "☆☆☆"


def normalize_company(name: str) -> str:
    """规范化公司名用于查重：去全/半角括号、去常见后缀、转小写。"""
    if not name:
        return ""
    s = name.lower().strip()
    for token in (
        "（", "）", "(", ")", " ", "\t",
        "有限责任公司", "股份有限公司", "有限公司", "公司",
    ):
        s = s.replace(token, "")
    return s.strip()


def _kw_tokens(name: str) -> list[str]:
    return [t for t in normalize_company(name).split() if t]


def find_duplicate_leads(leads: list[dict], company: str) -> list[dict]:
    """模糊查重：规范化后完全相同、英文多词重叠>=2、或规范名互为前缀（后缀变体，较短名>=6字）。

    注意：中文「分店」（如 深圳测试餐厅A vs 深圳测试餐厅B）只在尾字不同，不互为前缀，
    不会被误判为重复；而「有限公司 vs 股份有限公司」这种后缀变体会判重。
    """
    if not company:
        return []
    norm = normalize_company(company)
    kws = set(_kw_tokens(company))
    matches: list[dict] = []
    for lead in leads:
        lc = lead.get("company", "")
        lnorm = normalize_company(lc)
        if not norm or not lnorm:
            continue
        if norm == lnorm:
            matches.append(lead)
            continue
        if len(kws) >= 2 and len(kws & set(_kw_tokens(lc))) >= 2:
            matches.append(lead)
            continue
        short, long = (norm, lnorm) if len(norm) <= len(lnorm) else (lnorm, norm)
        if len(short) >= 6 and long.startswith(short):
            matches.append(lead)
    return matches
