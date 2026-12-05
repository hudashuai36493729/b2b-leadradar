"""配置与数据目录解析。

数据目录优先级（从高到低）：
1. 环境变量 ``LEADRADAR_DATA_DIR`` —— 显式指定，最强优先；
2. ``DSH_WORKSPACE`` / ``OPENCLAW_WORKSPACE`` 下的 ``memory/lead-data/`` —— 跑在 DSH 里时自动接入；
3. ``~/.dsh/workspace/memory/lead-data/`` —— DSH 用户目录兜底；
4. 当前工作目录下的 ``data/`` —— 独立运行时的默认位置。

数据以 SQLite 单文件 ``leadradar.db`` 持久化；旧版 ``leads.json`` 首次启动时自动迁移。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _dotenv_candidates() -> list[Path]:
    """可能存放 .env 的位置（按优先级）：项目根 / exe 所在目录 / 当前工作目录。"""
    files: list[Path] = [Path(__file__).resolve().parent.parent / ".env"]
    if getattr(sys, "frozen", False):
        files.append(Path(sys.executable).resolve().parent / ".env")
    files.append(Path.cwd() / ".env")
    return files


def load_dotenv() -> None:
    """从 .env 读取 KEY=VALUE 并注入 os.environ（已存在的环境变量不覆盖）。"""
    seen: set[Path] = set()
    for f in _dotenv_candidates():
        try:
            f = f.resolve()
        except OSError:
            continue
        if f in seen or not f.is_file():
            continue
        seen.add(f)
        try:
            lines = f.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


load_dotenv()

DATA_DIR_ENV = "LEADRADAR_DATA_DIR"
DB_FILENAME = "leadradar.db"
LEADS_FILENAME = "leads.json"   # 旧版 JSON，仅用于首次迁移
EXPORT_DIRNAME = "export"

HOST_ENV = "LEADRADAR_HOST"
PORT_ENV = "LEADRADAR_PORT"

# 登录 / 多用户
AUTH_ENV = "LEADRADAR_AUTH"                    # 设 1/true/yes/on 开启登录鉴权
ADMIN_PASSWORD_ENV = "LEADRADAR_ADMIN_PASSWORD"  # 首次启动 admin 的初始密码（默认 admin123）

# AI 触达（OpenAI 兼容接口，默认指向 DeepSeek）
LLM_KEY_ENV = "LEADRADAR_LLM_KEY"
LLM_BASE_ENV = "LEADRADAR_LLM_BASE"
LLM_MODEL_ENV = "LEADRADAR_LLM_MODEL"

# 定时提醒
REMIND_INTERVAL_ENV = "LEADRADAR_REMIND_INTERVAL_MINUTES"  # >0 时后台定时提醒

# SMTP 邮件发送
SMTP_HOST_ENV = "LEADRADAR_SMTP_HOST"
SMTP_PORT_ENV = "LEADRADAR_SMTP_PORT"
SMTP_USER_ENV = "LEADRADAR_SMTP_USER"
SMTP_PASSWORD_ENV = "LEADRADAR_SMTP_PASSWORD"
SMTP_FROM_ENV = "LEADRADAR_SMTP_FROM"
SMTP_SSL_ENV = "LEADRADAR_SMTP_SSL"
SMTP_STARTTLS_ENV = "LEADRADAR_SMTP_STARTTLS"


def _workspace_lead_dir() -> Path | None:
    """解析 DSH / OpenClaw 工作区下的线索数据目录。"""
    ws = os.environ.get("DSH_WORKSPACE") or os.environ.get("OPENCLAW_WORKSPACE")
    if ws:
        return Path(ws) / "memory" / "lead-data"
    # OpenClaw 服务环境
    if os.environ.get("OPENCLAW_GATEWAY_PORT") or os.environ.get("OPENCLAW_SERVICE_KIND"):
        return Path.home() / ".openclaw" / "workspace" / "memory" / "lead-data"
    # DSH 用户目录
    dsh_ws = Path.home() / ".dsh" / "workspace"
    if dsh_ws.is_dir():
        return dsh_ws / "memory" / "lead-data"
    return None


def data_dir() -> Path:
    """返回线索数据目录（不保证存在，写入时再 mkdir）。"""
    env = os.environ.get(DATA_DIR_ENV)
    if env:
        return Path(env).expanduser()
    ws = _workspace_lead_dir()
    if ws:
        return ws
    return Path.cwd() / "data"


def db_file() -> Path:
    """SQLite 数据库文件路径。"""
    return data_dir() / DB_FILENAME


def leads_file() -> Path:
    """旧版 JSON 线索文件路径（仅迁移用）。"""
    return data_dir() / LEADS_FILENAME


def export_dir() -> Path:
    return data_dir() / EXPORT_DIRNAME


def app_root() -> Path:
    """应用根目录：源码模式为包父目录，打包成 exe 后为解压临时目录（含 web/、examples/ 资源）。"""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent


def web_dir() -> Path:
    """Web 管理界面静态资源目录。"""
    return app_root() / "web"


def server_host() -> str:
    return os.environ.get(HOST_ENV, "127.0.0.1")


def server_port() -> int:
    try:
        return int(os.environ.get(PORT_ENV, "8000"))
    except ValueError:
        return 8000


def auth_enabled() -> bool:
    """是否开启登录鉴权（默认关闭，向后兼容）。"""
    return os.environ.get(AUTH_ENV, "").strip().lower() in ("1", "true", "yes", "on")


def admin_password() -> str:
    """首次启动创建 admin 用户时的初始密码。"""
    return os.environ.get(ADMIN_PASSWORD_ENV, "").strip() or "admin123"


def llm_config() -> dict:
    """AI 触达的 LLM 配置（OpenAI 兼容 chat.completions 接口）。"""
    key = os.environ.get(LLM_KEY_ENV, "").strip() or os.environ.get("DEEPSEEK_API_KEY", "").strip()
    base = os.environ.get(LLM_BASE_ENV, "https://api.deepseek.com").rstrip("/")
    model = os.environ.get(LLM_MODEL_ENV, "deepseek-chat")
    return {"key": key, "base": base, "model": model}


def remind_interval_minutes() -> int:
    """后台定时提醒间隔（分钟）；<=0 表示关闭。"""
    try:
        return int(os.environ.get(REMIND_INTERVAL_ENV, "0") or 0)
    except ValueError:
        return 0


def smtp_config() -> dict:
    """SMTP 邮件发送配置（来自环境变量）。默认 465 端口 + SSL（QQ/163 等常见）。"""
    def _flag(env: str, default: bool) -> bool:
        v = os.environ.get(env, "").strip().lower()
        if not v:
            return default
        return v in ("1", "true", "yes", "on")

    try:
        port = int(os.environ.get(SMTP_PORT_ENV, "465") or 465)
    except ValueError:
        port = 465
    return {
        "host": os.environ.get(SMTP_HOST_ENV, "").strip(),
        "port": port,
        "user": os.environ.get(SMTP_USER_ENV, "").strip(),
        "password": os.environ.get(SMTP_PASSWORD_ENV, "").strip(),
        "from": os.environ.get(SMTP_FROM_ENV, "").strip(),
        "ssl": _flag(SMTP_SSL_ENV, True),
        "starttls": _flag(SMTP_STARTTLS_ENV, False),
    }


def env_file() -> Path:
    """可写的 .env 文件路径：源码模式为项目根，打包后为 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / ".env"
    return Path(__file__).resolve().parent.parent / ".env"


def save_env(updates: dict[str, str]) -> Path:
    """把 KEY=VALUE 写进 .env（保留其他行、覆盖同名键），并立即注入当前进程环境变量。

    空值会被忽略（避免把已有密钥清空）。返回写入的 .env 路径。
    """
    clean = {str(k).strip(): str(v).strip() for k, v in updates.items()
             if str(k).strip() and str(v).strip()}
    path = env_file()
    if not clean:
        return path
    lines: list[str] = []
    if path.is_file():
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            lines = []
    pending = dict(clean)
    out: list[str] = []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line else ""
        if key in pending:
            out.append(f"{key}={pending.pop(key)}")
        else:
            out.append(line)
    for key, value in pending.items():
        out.append(f"{key}={value}")
    try:
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
    except OSError:
        pass
    for key, value in clean.items():
        os.environ[key] = value
    return path
