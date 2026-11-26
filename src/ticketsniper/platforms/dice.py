"""DICE 适配器（结构性判断，2026-11-26，待实测）。

DICE 是 app-first 票务，伦敦/纽约独立喜剧主力渠道；
热门场次为 waiting list 候补制——没有「开售即抢」的路径，
适配重点 = 加入候补 + 监听 offer 通知 + 拿到资格立即确认下单。
"""
from __future__ import annotations

import re

from ..core.models import SeatKind
from .base import PlatformAdapter


class DiceAdapter(PlatformAdapter):
    name = "dice"
    display_name = "DICE"
    regions = ("UK", "US")
    default_kind = SeatKind.BALLOT
    url_patterns = (re.compile(r"dice\.fm"),)
    known_anti_bot = ("app-first（网页购买面小）", "候补按队列放号")
    notes = "结构性判断（DICE 公开机制）：waiting list 制，抢票策略退化为「候补 + offer 秒确认」。"
    selectors = {
        "waitlist_button": "text=Join waiting list",
        "offer_banner": ".offer-banner, [data-offer]",
        "confirm_requires_human": True,
        "profile_dir": "~/.ticket-sniper/profiles/dice",
    }
