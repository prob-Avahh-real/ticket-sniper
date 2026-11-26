"""See Tickets 适配器（结构性判断，2026-11-26，待实测）。

英国主流票务渠道之一；部分场馆有选座（classify_kind 按 has_seatmap 升级）。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class SeeticketsAdapter(PlatformAdapter):
    name = "seetickets"
    display_name = "See Tickets"
    regions = ("UK", "EU")
    default_kind = SeatKind.TIER_ONLY
    url_patterns = (re.compile(r"seetickets\.com"),)
    known_anti_bot = ("结账限频",)
    notes = "结构性判断，待实测；有座位图的场次自动升级 SEATMAP 流程。"
    selectors = {
        "event_title": "h1",
        "onsale_status": ".onsale, .status",
        "tier_buttons": ".price-band, [data-band]",
        "buy_button": "text=Buy Tickets, text=Book Now",
        "seat_map": "#seat-plan, .seat-map",
        "seat_node": "[data-seat]:not(.unavailable)",
        "order_confirm": "text=Continue, text=Proceed",
        "confirm_requires_human": True,
        "profile_dir": "~/.ticket-sniper/profiles/seetickets",
    }
