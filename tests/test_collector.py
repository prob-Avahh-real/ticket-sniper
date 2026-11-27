"""collector 纯逻辑测试：内嵌 JSON 容错提取（无 pytest-asyncio 依赖）。"""
from __future__ import annotations

import asyncio

from ticketsniper.collector import extract_embedded_json


class _FakePage:
    """只实现 extract_embedded_json 需要的接口。"""

    def __init__(self, texts):
        self._texts = texts

    async def evaluate(self, js):
        assert "SHOW_TEXT" in js   # 断言走的是文本节点遍历
        return self._texts


def _run(page):
    return asyncio.run(extract_embedded_json(page))


def test_picks_first_parseable_json():
    assert _run(_FakePage(["{bad", '{"ok": 1}'])) == {"ok": 1}


def test_truncated_json_falls_through_to_next_candidate():
    # 童漠男页真实失败模式：最长候选未终止字符串，次长候选可解析
    assert _run(_FakePage(['{"a": "unterminated', '{"status": "ON_SALE"}'])) == {
        "status": "ON_SALE"
    }


def test_all_candidates_broken_returns_none():
    assert _run(_FakePage(["{oops", "{also bad"])) is None


def test_no_candidates_returns_none():
    assert _run(_FakePage([])) is None
