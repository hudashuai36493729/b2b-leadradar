"""AI 客户端：OpenAI 兼容 chat.completions（用于线索智能筛选等）。

配置来自 ``config.llm_config()``（环境变量 ``LEADRADAR_LLM_KEY`` /
``LEADRADAR_LLM_BASE`` / ``LEADRADAR_LLM_MODEL``，Key 回退 ``DEEPSEEK_API_KEY``）。
仅使用标准库，无需第三方依赖。默认指向 DeepSeek，也兼容 OpenAI / 其它
OpenAI 兼容接口。
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from . import config


def configured() -> bool:
    """是否已配置 AI Key。"""
    return bool((config.llm_config().get("key") or "").strip())


def chat(messages: list[dict], *, temperature: float = 0.2, max_tokens: int = 1500, timeout: int = 60) -> str:
    """调用 OpenAI 兼容的 /chat/completions，返回首个 choice 的文本。"""
    cfg = config.llm_config()
    key = (cfg.get("key") or "").strip()
    if not key:
        raise RuntimeError("未配置 AI API Key（请先在「⚙️ 设置」里填写）")
    base = (cfg.get("base") or "https://api.deepseek.com").rstrip("/")
    url = base + "/chat/completions"
    payload = json.dumps({
        "model": cfg.get("model") or "deepseek-chat",
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"AI 接口调用失败（HTTP {e.code}）：{detail}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"AI 接口连接失败：{e.reason}") from e
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError(f"AI 返回格式异常：{str(data)[:300]}") from e


def extract_json(text: str):
    """从模型输出中提取第一个 JSON 对象或数组；失败返回 ``None``。"""
    text = (text or "").strip()
    if not text:
        return None
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = text.find(open_ch)
        end = text.rfind(close_ch)
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                continue
    return None
