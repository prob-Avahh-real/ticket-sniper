"""平台适配器注册表。

新增平台 = 加一个适配器文件 + 这里注册一行，核心循环不动。
"""
from __future__ import annotations

from .axs import AxsAdapter
from .base import PlatformAdapter
from .damai import DamaiAdapter
from .dice import DiceAdapter
from .eventim import EventimAdapter
from .maoyan import MaoyanAdapter
from .piaoxingqiu import PiaoxingqiuAdapter
from .seetickets import SeeticketsAdapter
from .showstart import ShowStartAdapter
from .ticketmaster import TicketmasterAdapter

REGISTRY: dict[str, PlatformAdapter] = {
    a.name: a
    for a in (
        DamaiAdapter(),
        MaoyanAdapter(),
        PiaoxingqiuAdapter(),
        ShowStartAdapter(),
        TicketmasterAdapter(),
        AxsAdapter(),
        DiceAdapter(),
        SeeticketsAdapter(),
        EventimAdapter(),
    )
}
