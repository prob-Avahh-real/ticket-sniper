"""秀动适配器（调研 2026-11-26，新浪财经演出票务检索）。

livehouse/独立喜剧常客；多为不对号或平台分票，无选座图。
→ 内场目标 = 票档里的前排档（如「前排区」「VIP区」票档），用 ZonePref.tier_keywords 表达。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class ShowStartAdapter(PlatformAdapter):
    name = "showstart"
    display_name = "秀动"
    regions = ("CN",)
    default_kind = SeatKind.TIER_ONLY
    url_patterns = (re.compile(r"showstart\.com"),)
    known_anti_bot = ("开售倒计时队列", "高频请求限流")
    notes = "livehouse 多为不对号入座：内场=前排票档。观演人预填为硬前置。"
    selectors = {
        "event_title": "h1, .title",
        "onsale_status": ".countdown, .sale-status",
        "tier_buttons": ".ticket-type, .price-item",
        "buy_button": "text=立即购票",
        "order_confirm": "text=提交订单",
        "confirm_requires_human": True,
        "profile_dir": "~/.ticket-sniper/profiles/showstart",
    }
