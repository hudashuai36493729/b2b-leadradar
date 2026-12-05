"""AI 触达：为一条线索自动生成开发信 / 微信话术 / 电话开场白。

优先调用 OpenAI 兼容的 LLM 接口（默认 DeepSeek，需 ``LEADRADAR_LLM_KEY``）；
未配置或调用失败时，回退到内置模板（纯本地、零依赖，永远可用）。
"""
from __future__ import annotations

import json
import urllib.request

from . import config, models


def _company(lead: dict) -> str:
    return (lead.get("company") or "").strip() or "贵公司"


def _contact(lead: dict) -> dict:
    for c in lead.get("contacts") or []:
        if c.get("name"):
            return c
    return {}


def _tone_meta(tone: str) -> tuple[str, str]:
    """返回 (开头问候, 收尾)。"""
    table = {
        "专业": ("您好", "顺祝商祺"),
        "简洁": ("您好", "盼复"),
        "热情": ("您好！", "期待与您携手合作！"),
        "幽默": ("您好呀～", "期待您的回复，随时可聊～"),
    }
    return table.get(tone, table["专业"])


def generate_pitch(lead: dict, tone: str = "专业", channel: str = "email", use_llm: bool = True) -> dict:
    """生成触达文案。返回 ``{subject, body}``（email）或 ``{title, content}``（wechat/phone）。"""
    if tone not in models.TONES:
        tone = "专业"
    if channel not in models.CHANNELS:
        channel = "email"
    if use_llm:
        try:
            return _via_llm(lead, tone, channel)
        except Exception:
            pass  # 回退模板
    return _via_template(lead, tone, channel)


def _via_template(lead: dict, tone: str, channel: str) -> dict:
    company = _company(lead)
    contact = _contact(lead)
    name = contact.get("name") or "负责人"
    title = contact.get("title") or ""
    call = f"{name}·{title}" if title else name
    business = (lead.get("business") or "").strip()
    industry = (lead.get("industry") or "").strip()
    region = (lead.get("region") or "").strip()
    opening, closing = _tone_meta(tone)
    what = business or industry or "贵司业务"

    if channel == "email":
        subject = f"关于与{company}的合作沟通"
        body = (
            f"{call}，{opening}\n\n"
            f"冒昧来信。我司长期关注{industry or '贵司所在行业'}领域，"
            f"了解到贵司在{what}方面的积累，很希望有机会与贵司建立合作。\n\n"
            f"不知近期是否方便，我想简单介绍一下我们能提供的支持，并约一个简短沟通？\n\n"
            f"{closing}，\n（您的署名）"
        )
        return {"subject": subject, "body": body}

    if channel == "wechat":
        title = f"添加 {company} · {call}"
        content = (
            f"{call}，{opening}\n"
            f"我是做{industry or '行业'}服务的，看到{company}在{region or '本地'}做得不错，"
            f"想认识一下、看看有没有合作机会～"
        )
        return {"title": title, "content": content}

    # phone
    title = f"致电 {company} · {call}"
    content = (
        f"{opening}，我是XX公司的，之前关注到{company}在{what}方面的情况，"
        f"想跟{call}简单聊两句，看有没有合作空间。现在方便吗？"
    )
    return {"title": title, "content": content}


def _via_llm(lead: dict, tone: str, channel: str) -> dict:
    cfg = config.llm_config()
    if not cfg["key"]:
        raise RuntimeError("未配置 LEADRADAR_LLM_KEY")
    contact = _contact(lead)
    profile = {
        "公司": _company(lead),
        "主营业务": lead.get("business", ""),
        "行业": lead.get("industry", ""),
        "地域": lead.get("region", ""),
        "联系人": contact.get("name") or "负责人",
        "联系人职位": contact.get("title", ""),
        "官网": lead.get("website", ""),
    }
    channel_label = models.CHANNEL_LABELS.get(channel, channel)
    out_json = '{"subject": "邮件主题", "body": "正文"}' if channel == "email" else '{"title": "标题", "content": "正文"}'
    prompt = (
        f"你是 B2B 获客专家。请为下面这家潜在客户写一份{channel_label}（语气：{tone}）。\n"
        f"客户信息：{json.dumps(profile, ensure_ascii=False)}\n"
        f"要求：个性化、真诚、不油腻，突出合作价值，控制在 120 字以内。只输出 JSON：{out_json}"
    )
    url = cfg["base"] + "/chat/completions"
    payload = json.dumps({
        "model": cfg["model"],
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload,
        headers={"Authorization": f"Bearer {cfg['key']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = data["choices"][0]["message"]["content"].strip()
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        text = text[start:end + 1]
    return json.loads(text)
