"""真实浏览器闭环测试（playwright + 网络，默认跳过）。

运行：.venv/bin/python -m pytest -m live
"""
from __future__ import annotations

import asyncio

import pytest

pytestmark = pytest.mark.live

DAMAI_ONSALE = "https://detail.damai.cn/item.htm?id=721630724913"
DAMAI_SOLDOUT = "https://detail.damai.cn/item.htm?id=1085846573023"


def _collect(url: str, **kwargs):
    from ticketsniper.browser import BrowserSession
    from ticketsniper.platforms import REGISTRY

    async def run():
        adapter = REGISTRY["damai"]
        async with BrowserSession(**kwargs) as s:
            return await adapter.collect(s, url)

    return asyncio.run(run())


def test_observe_onsale_damai():
    snap = _collect(DAMAI_ONSALE)
    assert snap.status == "ON_SALE"
    assert snap.kind.value == "tier_only"
    assert len(snap.tiers) >= 5
    assert snap.raw["warnings"] == []


def test_observe_soldout_damai():
    snap = _collect(DAMAI_SOLDOUT)
    assert snap.status == "SOLD_OUT"
    assert snap.has_seatmap is True   # 正文「本项目支持自主选座」
    assert all(t["note"] == "缺货登记" for t in snap.tiers)


def test_session_log_records_steps():
    from ticketsniper.browser import BrowserSession

    async def run():
        async with BrowserSession() as s:
            await s.fetch(DAMAI_ONSALE)
            return s.dump_log()

    log = asyncio.run(run())
    assert "goto" in log and "pace" in log


def test_headed_mode():
    """有头模式启动即成功（不截图，只验证会话生命周期）。"""
    snap = _collect(DAMAI_ONSALE, headless=False)
    assert snap.status == "ON_SALE"
