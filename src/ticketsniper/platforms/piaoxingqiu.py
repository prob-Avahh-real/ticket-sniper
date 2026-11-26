"""票星球适配器（调研 2026-11-26，新浪财经演出票务检索）。

部分脱口秀场次独家或同步开售；大麦/猫眼无票时的补充渠道。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class PiaoxingqiuAdapter(PlatformAdapter):
    name = "piaoxingqiu"
    display_name = "票星球"
    regions = ("CN",)
    default_kind = SeatKind.TIER_ONLY
    url_patterns = (re.compile(r"piaoxingqiu\.com"),)
    known_anti_bot = ("开售并发限流",)
    notes = "票档式购票；实名制。适合作为大麦之外的并行备选渠道。"
    selectors = {
        "event_title": "h1, .title",
        "onsale_status": ".countdown, .sale-status",
        "tier_buttons": ".ticket-item, .price-item",
        "buy_button": "text=立即购买",
        "order_confirm": "text=提交订单",
        "confirm_requires_human": True,
        "profile_dir": "~/.ticket-sniper/profiles/piaoxingqiu",
    }
