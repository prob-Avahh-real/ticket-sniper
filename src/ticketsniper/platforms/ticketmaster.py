"""Ticketmaster / Live Nation 适配器（调研 2026-11-26，官方 blog + Queue-it 官方文档）。

官方机制（Smart Queue）：
- 等候室开售前 15–30 分钟开放；到点全体随机分配队列位，早到无优势
- 进入队列后禁止手动刷新（会被判 bot 踢出）
- Queue-it 官方：Ticketmaster 已拦截 130 亿+ bot；同一 IP 多队列位是主要拦截特征
→ 设计约束：单账号单会话、限频、随机人类延迟，不搞多开。
座位图 Interactive Seat Map 可指定内场/池座区（SEATMAP 逻辑在 queue 之后执行）。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class TicketmasterAdapter(PlatformAdapter):
    name = "ticketmaster"
    display_name = "Ticketmaster / Live Nation"
    regions = ("US", "CA", "UK", "EU", "AU", "NZ", "...")
    default_kind = SeatKind.QUEUE
    url_patterns = (re.compile(r"ticketmaster\.com|ticketmaster\.co\.uk|livenation\.com"),)
    known_anti_bot = ("queue-it 等候室（无法跳过，官方确认）", "Akamai 指纹", "单账号单队列位")
    notes = "选择器为 queue-it/页面结构占位，需 M2 实测校准。"
    selectors = {
        "queue_waiting_room": "#MainPart_divProgressbar, .queue-progress",  # queue-it 占位
        "queue_number": ".queue-eta, #queue_remaining",
        "event_title": "h1, [data-tracking='event-title']",
        "onsale_status": ".onsale-status, .event-status",
        "tier_buttons": "[data-price-level], .price-option",
        "seat_map": "#seatmap, canvas, [data-widget='seat-map']",
        "seat_node": "[data-seat-id]:not(.unavailable)",
        "checkout": "text=Checkout, text=Continue",
        "confirm_requires_human": True,
        "profile_dir": "~/.ticket-sniper/profiles/ticketmaster",
    }
