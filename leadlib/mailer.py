"""SMTP 邮件发送：把生成的开发信真正发送出去（仅标准库）。

配置来自环境变量（config.smtp_config）：
    LEADRADAR_SMTP_HOST        必填，如 smtp.qq.com
    LEADRADAR_SMTP_PORT        默认 465
    LEADRADAR_SMTP_USER        必填，登录账号（通常是邮箱地址）
    LEADRADAR_SMTP_PASSWORD    必填，SMTP 授权码（不是登录密码）
    LEADRADAR_SMTP_FROM        可选，发件人地址（缺省 = USER）
    LEADRADAR_SMTP_SSL         默认 true（465 端口 SSL）；用 587 时设 false
    LEADRADAR_SMTP_STARTTLS    默认 false；用 587 时设 true
"""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from . import config


def send_email(to: str, subject: str, body: str, html: str | None = None) -> None:
    """通过 SMTP 发送一封邮件。失败时抛异常，由调用方兜底。"""
    cfg = config.smtp_config()
    host = cfg["host"]
    user = cfg["user"]
    password = cfg["password"]
    if not host:
        raise ValueError("未配置 SMTP 服务器（LEADRADAR_SMTP_HOST）")
    if not user:
        raise ValueError("未配置 SMTP 账号（LEADRADAR_SMTP_USER）")
    if not password:
        raise ValueError("未配置 SMTP 密码 / 授权码（LEADRADAR_SMTP_PASSWORD）")

    from_addr = cfg["from"] or user
    to_addrs = [a.strip() for a in to.replace("；", ",").replace(";", ",").split(",") if a.strip()]
    if not to_addrs:
        raise ValueError("收件人为空")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = ", ".join(to_addrs)
    if html:
        msg.set_content(body)
        msg.add_alternative(html, subtype="html")
    else:
        msg.set_content(body)

    if cfg["ssl"]:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, cfg["port"], timeout=30, context=context) as server:
            server.login(user, password)
            server.send_message(msg)
    else:
        with smtplib.SMTP(host, cfg["port"], timeout=30) as server:
            server.ehlo()
            if cfg["starttls"]:
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            server.login(user, password)
            server.send_message(msg)
