"""大麦 parse_snapshot 纯函数测试（fixtures 来自 2026-11-27 真实页面，无浏览器依赖）。"""
from __future__ import annotations

import json
from pathlib import Path

from ticketsniper.core.models import SeatKind
from ticketsniper.platforms.damai import DamaiAdapter

FIX = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    with open(FIX / f"damai_{name}.json", encoding="utf-8") as f:
        return json.load(f)


def parse(name: str):
    data = load(name)
    adapter = DamaiAdapter()
    body_text = "\n".join(data["dom"].get("seatmap_signals", []))
    return adapter.parse_snapshot(
        data["url"], jsondata=data["json"], dom=data["dom"], body_text=body_text,
    )


def test_onsale():
    snap = parse("onsale")
    assert snap.status == "ON_SALE"
    assert snap.kind == SeatKind.TIER_ONLY
    assert len(snap.tiers) == 7
    t0 = snap.tiers[0]
    assert t0["name"] == "B区限量早鸟票-80"
    assert t0["price"] == 80.0
    assert t0["note"] == "缺货登记"
    t1 = snap.tiers[1]
    assert t1["name"] == "B区-120"
    assert t1["price"] == 120.0
    assert t1["note"] == ""
    assert snap.has_seatmap is False
    assert snap.raw["warnings"] == []
    assert snap.raw["price_range"] == "¥66 - ¥9999"
    assert snap.raw["purchase_limitation"] == 6
    assert snap.onsale_time is not None
    assert snap.onsale_time.strftime("%Y-%m-%d %H:%M") == "2026-11-25 20:01"
    assert "喜番" in snap.title


def test_soldout_with_seatmap_signal():
    snap = parse("soldout")
    assert snap.status == "SOLD_OUT"
    # 正文「本项目支持自主选座」→ 有座位图，kind 升级 SEATMAP
    assert snap.has_seatmap is True
    assert snap.kind == SeatKind.SEATMAP
    assert len(snap.tiers) == 5
    assert all(t["note"] == "缺货登记" for t in snap.tiers)
    assert snap.tiers[0]["name"] == "220"
    assert snap.tiers[0]["price"] == 220.0
    assert snap.raw["purchase_limitation"] == 4
    assert snap.raw["warnings"] == []


def test_presale_channel_restricted():
    snap = parse("presale")
    assert snap.status == "NOT_ON_SALE"
    assert snap.raw["buy_btn_status"] == 100
    assert snap.tiers == []
    assert snap.raw["price_range"] == "价格待定"
    assert snap.has_seatmap is True   # seat_map_count=1（查看座位图链接）
    assert snap.raw["warnings"] == []


def test_unknown_buybtn_status_not_faked():
    adapter = DamaiAdapter()
    snap = adapter.parse_snapshot(
        "https://detail.damai.cn/item.htm?id=x",
        jsondata={"buyBtnStatus": 999, "buyBtnText": "神秘状态", "sellStartTime": 0},
        dom={},
    )
    assert snap.status == "NOT_ON_SALE"
    assert any("999" in w for w in snap.raw["warnings"])


def test_no_json_visible_warning():
    adapter = DamaiAdapter()
    snap = adapter.parse_snapshot("https://detail.damai.cn/item.htm?id=x", jsondata=None, dom={})
    assert snap.status == "NOT_ON_SALE"
    assert any("未提取到页面内嵌 JSON" in w for w in snap.raw["warnings"])


def test_json_without_buybtnstatus_uses_dom_signal():
    # 2026-11-27 童漠男页真实模式：JSON 字段收缩无 buyBtnStatus，正文有「该渠道不支持购买」
    adapter = DamaiAdapter()
    snap = adapter.parse_snapshot(
        "https://detail.damai.cn/item.htm?id=x",
        jsondata={"priceRange": "¥220 - ¥580", "sellStartTime": 1764490800000},
        dom={},
        body_text="【北京】童漠男脱口秀专场 该渠道不支持购买 演出介绍",
    )
    assert snap.status == "NOT_ON_SALE"
    assert snap.raw["status_source"] == "dom:该渠道不支持购买"
    assert snap.raw["price_range"] == "¥220 - ¥580"   # 其他 JSON 字段照常可用


def test_soldout_by_dom_signal_without_json():
    adapter = DamaiAdapter()
    snap = adapter.parse_snapshot(
        "https://detail.damai.cn/item.htm?id=x",
        jsondata=None, dom={}, body_text="缺货登记 缺货登记",
    )
    assert snap.status == "SOLD_OUT"
    assert snap.raw["status_source"] == "dom:缺货登记"


def test_page_404_returns_not_found():
    adapter = DamaiAdapter()
    snap = adapter.parse_snapshot(
        "https://detail.damai.cn/item.htm?id=x",
        jsondata=None, dom={}, page_gone=True,
    )
    assert snap.status == "NOT_FOUND"
    assert snap.raw["status_source"] == "page_404"


def test_seatmap_signal_no_overrides_yes():
    adapter = DamaiAdapter()
    dom = {"tier_rows": [], "seat_map_count": 1}
    snap = adapter.parse_snapshot(
        "https://detail.damai.cn/item.htm?id=x",
        jsondata={"buyBtnStatus": 204}, dom=dom,
        body_text="本项目支持自主选座，但不支持选座",
    )
    assert snap.has_seatmap is False   # 不支持选座优先
    assert snap.status == "ON_SALE"
