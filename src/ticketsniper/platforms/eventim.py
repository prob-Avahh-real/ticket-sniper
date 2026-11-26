"""Eventim 适配器（结构性判断，2026-11-26，待实测）。

德国/欧洲大陆主流票务渠道；部分场馆有选座（classify_kind 按 has_seatmap 升级）。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class EventimAdapter(PlatformAdapter):
    name = "eventim"
    display_name = "Eventim"
    regions = ("DE", "EU")
    default_kind = SeatKind.TIER_ONLY
    url_patterns = (re.compile(r"eventim\.(de|com|co\.uk|at|nl|pl)"),)
    known_anti_bot = ("结账限频",)
    notes = "结构性判断，待实测；有座位图的场次自动升级 SEATMAP 流程。"
    selectors = {
        "event_title": "h1",
        "onsale_status": ".sale-status, .status",
        "tier_buttons": ".price-category, [data-category]",
        "buy_button": "text=Tickets, text=Kaufen",
        "seat_map": "#seatmap, .seat-map",
        "seat_node": "[data-seat]:not(.occupied)",
        "order_confirm": "text=Weiter, text=Continue",
        "confirm_requires_human": True,
        "profile_dir": "~/.ticket-sniper/profiles/eventim",
    }
