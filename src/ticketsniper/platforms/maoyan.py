"""猫眼适配器（调研 2026-11-26，新浪财经演出票务检索）。

综合票务渠道；大麦售罄后可关注猫眼余票释放，部分场次同步开售。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class MaoyanAdapter(PlatformAdapter):
    name = "maoyan"
    display_name = "猫眼"
    regions = ("CN",)
    default_kind = SeatKind.TIER_ONLY
    url_patterns = (re.compile(r"maoyan\.com|piao\.meituan"),)
    known_anti_bot = ("滑块验证",)
    notes = "票档式购票；作为大麦售罄后的余票释放渠道有价值。"
    selectors = {
        "event_title": "h1, .title",
        "onsale_status": ".buy-status, .sale-time",
        "tier_buttons": ".sku, .price-item",
        "buy_button": "text=立即购买, text=选座购票",
        "order_confirm": "text=提交订单",
        "confirm_requires_human": True,
        "profile_dir": "~/.ticket-sniper/profiles/maoyan",
    }
