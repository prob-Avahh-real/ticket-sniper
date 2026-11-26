"""核心领域模型（平台无关）。

所有平台共享同一套模型：GrabTask 描述「要抢什么」，
SeatCandidate / ZonePref / SeatDecision 描述「座位怎么选」。
平台差异只存在于 platforms/ 适配器层，不进核心模型。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class SeatKind(str, Enum):
    """座位选择模式（平台分流依据，kind 决定执行哪条流程）。"""

    SEATMAP = "seatmap"      # 交互式选座图（大麦选座场次、Ticketmaster 座位图）
    TIER_ONLY = "tier_only"  # 只选票档不选座（秀动、票星球、大麦抢票模式）
    QUEUE = "queue"          # 先排队后选座（Ticketmaster Smart Queue、AXS）
    BALLOT = "ballot"        # 候补/抽签制（DICE waiting list）


class Downgrade(str, Enum):
    """抢不到目标区时的降级策略。"""

    STRICT = "strict"        # 只要目标区域，没有就放弃本次（宁缺毋滥）
    TIER_ONLY = "tier_only"  # 同票档（如「内场票」档）即可，不限区
    ANY = "any"              # 保底：任意可用票


@dataclass(frozen=True)
class SeatCandidate:
    """一张可选座位。x_norm ∈ [-1, 1]，0 = 舞台正中心线。"""

    section: str
    row: int
    seat: str
    x_norm: float
    price: float
    tier_id: str
    tier_name: str
    available: bool = True


@dataclass
class ZonePref:
    """一个目标区域（priority 小 = 更想要）。匹配条件之间是 AND。"""

    name: str
    priority: int = 1
    section_keywords: tuple[str, ...] = ()   # 区域名关键字（如「内场A」）
    tier_keywords: tuple[str, ...] = ()      # 票档名关键字（如「内场票」「VIP」）
    is_inner: bool = False                   # 是否内场（统计/展示用）
    max_price: Optional[float] = None
    max_row: Optional[int] = None
    center_bias: bool = True                 # 同排优先靠近舞台中线


@dataclass
class GrabTask:
    """一次抢票任务。时间一律带时区。"""

    task_id: str
    platform: str
    event_url: str
    event_name: str
    show_time: datetime                # 演出时间
    onsale_time: datetime              # 开售时间（平台当地时间）
    prefs: list[ZonePref]
    n_tickets: int = 1
    downgrade: Downgrade = Downgrade.STRICT
    observers: list[str] = field(default_factory=list)  # 观演人（实名制硬前置）
    max_price_cap: Optional[float] = None


@dataclass
class SeatDecision:
    """选座决策结果。ok=False 时 reason 必须说明原因（失败可诊断）。"""

    ok: bool
    reason: str
    picks: list[SeatCandidate] = field(default_factory=list)
    zone: Optional[str] = None
    log: list[str] = field(default_factory=list)   # 决策过程


@dataclass
class EventSnapshot:
    """适配器 collect 阶段对演出页的观察结果。"""

    url: str
    platform: str
    kind: SeatKind
    title: str = ""
    status: str = ""                   # NOT_ON_SALE / PRESALE / ON_SALE / SOLD_OUT
    onsale_time: Optional[datetime] = None
    tiers: list[dict] = field(default_factory=list)   # [{tier_id, name, price, note}]
    has_seatmap: bool = False
    raw: dict = field(default_factory=dict)           # 适配器私有中间数据
