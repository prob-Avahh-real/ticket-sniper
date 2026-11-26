"""AXS 适配器（调研 2026-11-26，官网 + 第三方对比文）。

美国场馆主流票务（LA28 官方供应商），英国 O2 等也在用；waiting room + 座位图。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class AxsAdapter(PlatformAdapter):
    name = "axs"
    display_name = "AXS"
    regions = ("US", "UK")
    default_kind = SeatKind.QUEUE
    url_patterns = (re.compile(r"axs\.com"),)
    known_anti_bot = ("waiting room", "指纹检测")
    notes = "机制与 Ticketmaster 类似（等候室→座位图）；选择器占位，需 M2 实测。"
    selectors = {
        "queue_waiting_room": ".waiting-room, #waiting-room",
        "event_title": "h1",
        "onsale_status": ".onsale-status",
        "tier_buttons": "[data-price-level]",
        "seat_map": "#seatmap, .seat-map",
        "seat_node": "[data-seat-id]:not(.unavailable)",
        "checkout": "text=Checkout, text=Continue",
        "confirm_requires_human": True,
        "profile_dir": "~/.ticket-sniper/profiles/axs",
    }
