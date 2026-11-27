"""开售监听循环（平台无关）。

职责：持续观察演出页状态，状态变化或开售时通知，人工接管下单。
红线：不自动下单——ON_SALE 后通知并退出，购票由人工操作（支付/验证码恒人工）。
"""
from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Awaitable, Callable

from .core.models import EventSnapshot

# 回调协议：状态变化/开售时调用。返回 None 或抛异常均不中断监听。
OnEvent = Callable[[str, EventSnapshot], Awaitable[None]]


@dataclass
class WatchConfig:
    interval_s: float = 60.0            # 常规轮询间隔
    pre_window_s: float = 10.0          # 开售前提前窗口：进入高频轮询
    poll_jitter_s: float = 2.0          # 轮询间隔随机抖动（人类化）
    max_wait_s: float | None = None     # 最大监听时长（None=不限，Ctrl-C 退出）
    max_interval_s: float = 300.0       # 长睡眠单段上限（避免错过取消/时间跳变）


def next_wait_s(
    snap: EventSnapshot, now: datetime, cfg: WatchConfig,
) -> tuple[float, str]:
    """计算下一次观察前的等待秒数与理由（纯函数，可单测）。

    - 开售时间已知且在未来：睡到开售前 pre_window（分段：单段 ≤ max_interval_s）
    - 否则：interval ± jitter
    """
    jitter = random.uniform(0, cfg.poll_jitter_s)
    if (
        snap.status in ("PRESALE", "NOT_ON_SALE")
        and snap.onsale_time is not None
        and snap.onsale_time > now
    ):
        target = snap.onsale_time - timedelta(seconds=cfg.pre_window_s)
        delta = (target - now).total_seconds()
        if delta > 0:
            return min(delta, cfg.max_interval_s), f"开售前待机 {min(delta, cfg.max_interval_s):.0f}s"
    return cfg.interval_s + jitter, f"常规轮询 {cfg.interval_s + jitter:.1f}s"


async def watch(
    collect: Callable[[], Awaitable[EventSnapshot]],
    *,
    cfg: WatchConfig,
    on_event: OnEvent | None = None,
    on_tick: Callable[[EventSnapshot, float], Awaitable[None]] | None = None,
) -> EventSnapshot:
    """监听循环。返回触发退出时的快照（ON_SALE 或 max_wait 超时）。"""
    started = datetime.now().astimezone()
    last: EventSnapshot | None = None
    snap: EventSnapshot | None = None

    while True:
        snap = await collect()
        now = (
            datetime.now(snap.onsale_time.tzinfo)
            if snap.onsale_time is not None
            else datetime.now().astimezone()
        )

        if last is not None and snap.status != last.status:
            if on_event:
                await on_event(f"状态变化: {last.status} → {snap.status}", snap)
        if snap.status == "ON_SALE":
            if on_event:
                await on_event("已开售，请立即人工购票（本工具不自动下单）", snap)
            return snap
        if cfg.max_wait_s is not None and (now - started).total_seconds() >= cfg.max_wait_s:
            return snap
        wait, reason = next_wait_s(snap, now, cfg)
        if on_tick:
            await on_tick(snap, wait)
        # 分段睡眠：每段 ≤ 5s 才能及时响应取消；剩余时间重新进入循环
        remaining = wait
        while remaining > 0:
            step = min(remaining, 5.0)
            await asyncio.sleep(step)
            remaining -= step
        last = snap
