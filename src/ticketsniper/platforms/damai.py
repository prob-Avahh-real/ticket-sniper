"""大麦网适配器（调研 2026-11-26，新浪财经/官方页面检索）。

国内一级渠道，头部脱口秀专场首选；实名制，每笔订单≤4张、每场≤4张；
部分场次开票 30 分钟售罄（如庞博/唐香玉等专场）。
注意：selectors 为配置占位，需 M1 用真实账号对真实页面校准后更新 notes。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class DamaiAdapter(PlatformAdapter):
    name = "damai"
    display_name = "大麦网"
    regions = ("CN",)
    default_kind = SeatKind.TIER_ONLY   # 多数场次为「抢票模式」；有座位图时 classify_kind 升级
    url_patterns = (re.compile(r"damai\.cn|piao\.damai"),)
    known_anti_bot = ("滑块验证（下单高频触发）", "设备指纹 SDK", "开售并发限流")
    notes = (
        "实名制：观演人预填为硬前置；每单≤4张。抢票模式无选座、座位由平台分配，"
        "内场策略只对选座场次生效（选座场次为少数）。"
    )
    selectors = {
        "event_title": "h1, .detail-title",
        "onsale_status": ".status, .buy-time",
        "tier_buttons": ".sku-item, [data-tier-id]",
        "tier_count_stepper": ".count-input, .number-input",
        "buy_button": "text=立即购买",
        "seat_map_container": ".seat-map, #seatMap, canvas.seat",
        "seat_node": ".seat-item:not(.sold), [data-seat]:not([data-sold='1'])",
        "order_confirm": "text=提交订单",
        "confirm_requires_human": True,   # 支付/滑块必须人确认
        "profile_dir": "~/.ticket-sniper/profiles/damai",
    }
