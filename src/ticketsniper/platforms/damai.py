"""大麦网适配器（selectors 已于 2026-11-27 用真实页面探针校准）。

数据源（两路互补）：
1. 页面内嵌 JSON —— 初始数据序列化在 TEXTNODE（collector.extract_embedded_json 提取）：
   sellStartTime(ms) / sellStartTimeStr / buyBtnText / buyBtnStatus /
   performBases[].performs[]（场次：performDate/performName/chooseSeatType）/
   priceRange / purchaseLimitation / needRealNameCertified。
2. DOM —— 票档行 `.select_right_list_item.sku_item`（`.skuname` 票档名、
   `span.notticket` 缺货登记）、座位图入口 `a.seat__map`、正文「支持自主选座/不支持选座」。

buyBtnStatus 校准样本（2026-11-27）：
- 204 立即购票（在售）  id=721630724913 喜番喜剧酒吧脱口秀
- 91  缺货登记（售罄）  id=1085846573023 刘旸教主专场
- 100 该渠道不支持购票  id=1095228004908 上海 TEN 预售（价格待定）
- 303 已下架            id=1077803242989 音乐剧秘密花园
未映射 code → NOT_ON_SALE + warning（raw 保留原值），不伪装成功。

风控红线：实名一票一证；每单≤4 张；web 端常弹「移步手机端购买」，弹层上的
「不，立即购票」（div.buy-link）留在 web 端下单路径；验证码/支付一律 human_hook。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ..core.models import EventSnapshot, SeatKind
from .base import PlatformAdapter

_PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)")


class DamaiAdapter(PlatformAdapter):
    name = "damai"
    display_name = "大麦网"
    regions = ("CN",)
    default_kind = SeatKind.TIER_ONLY   # 多数场次为「抢票模式」；有座位图时 classify_kind 升级
    url_patterns = (re.compile(r"damai\.cn|piao\.damai"),)
    known_anti_bot = ("滑块验证（下单高频触发）", "设备指纹 SDK", "开售并发限流")
    notes = (
        "实名制：观演人预填为硬前置；每单≤4张。抢票模式无选座、座位由平台分配，"
        "内场策略只对选座场次生效（选座场次为少数）。web 端常弹「移步手机端购买」，"
        "弹层按钮 div.buy-link「不，立即购票」留在 web 下单路径。"
    )
    selectors = {
        "event_title": "h1, .title",
        # 票档行（场次行无 .sku_item）；缺货有 span.notticket
        "tier_rows": ".perform__order__select .select_right_list_item.sku_item",
        "seat_map_link": "a.seat__map",
        "buy_button": "div.buy-link, [class*=buy]",
        "confirm_requires_human": True,   # 支付/滑块必须人确认
        "profile_dir": "~/.ticket-sniper/profiles/damai",
        # ---- 解析配置（非 CSS）----
        "timezone": "Asia/Shanghai",
        # 正文选座信号：出现支持自主选座=可选座；不支持选座=不可选座（优先）
        "seatmap_signal_yes": "支持自主选座",
        "seatmap_signal_no": "不支持选座",
        # buyBtnStatus → EventSnapshot.status（校准样本；未知 code 走 warning 分支）
        "buy_btn_status_map": {
            "204": "ON_SALE",
            "91": "SOLD_OUT",
            "100": "NOT_ON_SALE",
            "303": "NOT_ON_SALE",
        },
        # DOM 文本信号兜底：JSON 无 buyBtnStatus 字段时按正文文案判定
        #（2026-11-27 实测：下架/渠道关闭场次服务端收缩 JSON 字段，但正文保留提示文案）
        "status_signal_map": {
            "该渠道不支持购买": "NOT_ON_SALE",
            "已下架": "NOT_ON_SALE",
            "缺货登记": "SOLD_OUT",
            "立即购票": "ON_SALE",
        },
    }

    # ---- M1：采集（覆盖默认实现，JSON + DOM 双路）----
    async def collect(self, session, url: str):
        from ..collector import dom_collect, extract_embedded_json

        page = await session.fetch(url)
        jsondata = await extract_embedded_json(page)
        dom = await dom_collect(page, {
            "event_title": self.selectors.get("event_title"),
            "seat_map_link": self.selectors.get("seat_map_link"),
            "buy_button": self.selectors.get("buy_button"),
        })
        # 票档行结构化采集：.skuname 存在才是票档（提示行无 .skuname），.notticket = 缺货
        dom["tier_rows"] = []
        try:
            dom["tier_rows"] = await page.locator(self.selectors["tier_rows"]).evaluate_all(
                """els => els.map(el => {
                  const nameEl = el.querySelector('.skuname');
                  const name = (nameEl ? nameEl.textContent : el.textContent)
                    .trim().replace(/\\s+/g, ' ');
                  return { name, sold: !!el.querySelector('.notticket') };
                }).filter(x => x.name && !/谢绝|请勿|须知/.test(x.name))"""
            )
        except Exception:  # noqa: BLE001 选择器失效 → 空列表 + warning，不阻断
            pass
        body_text = ""
        try:
            body_text = await page.inner_text("body")
        except Exception:  # noqa: BLE001 正文取不到只影响选座信号，不阻断
            pass
        # 404 检测：下架演出跳转 www.damai.cn/404（无 cookie 的新会话必现）
        page_gone = "404" in page.url or "404" in await page.title()
        return self.parse_snapshot(
            url, jsondata=jsondata, dom=dom, body_text=body_text, page_gone=page_gone,
        )

    def parse_snapshot(
        self, url: str, *, jsondata: dict | None = None,
        dom: dict | None = None, body_text: str = "", page_gone: bool = False,
    ) -> EventSnapshot:
        """大麦解析（纯函数，无浏览器依赖，可单测）。

        优先内嵌 JSON（结构化、精确）；DOM 补充票档明细与选座信号。
        任何关键数据缺失都写 raw["warnings"]，绝不伪装成功。
        """
        dom = dom or {}
        warnings: list[str] = []

        def _samples(key: str) -> list[str]:
            return dom.get(key, {}).get("samples", [])

        # --- 标题 ---
        title = _samples("event_title")[:1] or [""]
        title = title[0].strip()
        if title.endswith("- 大麦网"):
            title = title[: -len("- 大麦网")].strip()

        # --- 状态：buyBtnStatus → status_map（配置驱动，未知 code 不猜）---
        status = "NOT_ON_SALE"
        status_source = "default"
        status_map = self.selectors.get("buy_btn_status_map", {})
        signal_map = self.selectors.get("status_signal_map", {})
        code = jsondata.get("buyBtnStatus") if jsondata else None
        btn_text = jsondata.get("buyBtnText") if jsondata else None
        if page_gone:
            status = "NOT_FOUND"
            status_source = "page_404"
            warnings.append("页面 404（演出已下架或链接失效）")
        elif jsondata is None:
            warnings.append("未提取到页面内嵌 JSON（页面异常或风控页）")
            status_source = "dom_signal"
        elif code is None:
            warnings.append("内嵌 JSON 无 buyBtnStatus 字段（页面结构变化？），用 DOM 文本信号兜底")
            status_source = "dom_signal"
        elif str(code) in status_map:
            status = status_map[str(code)]
            status_source = f"buyBtnStatus={code}"
        else:
            warnings.append(f"未知 buyBtnStatus={code}（btnText={btn_text}），按 NOT_ON_SALE 处理")
            status_source = f"buyBtnStatus={code}"

        if status_source == "dom_signal":
            for sig, st in signal_map.items():
                if sig in body_text:
                    status = st
                    status_source = f"dom:{sig}"
                    break
            else:
                warnings.append("正文无任何已知状态信号文案（可能改版），按 NOT_ON_SALE 处理")

        # --- 开售时间：sellStartTime(ms) → 平台时区 datetime ---
        onsale_ts = None
        if jsondata and jsondata.get("sellStartTime"):
            tz = ZoneInfo(self.selectors.get("timezone", "Asia/Shanghai"))
            onsale_ts = datetime.fromtimestamp(jsondata["sellStartTime"] / 1000, tz=tz)

        # --- 票档：DOM 结构化行（.skuname 票档名 + .notticket 缺货标记） ---
        tiers = []
        for i, row in enumerate(dom.get("tier_rows") or []):
            name = (row.get("name") or "").replace("缺货登记", "").strip()
            m = _PRICE_RE.search(name)
            price = float(m.group(1)) if m else None
            tiers.append({
                "tier_id": f"sku-{i}", "name": name, "price": price,
                "note": "缺货登记" if row.get("sold") else "",
            })

        # --- 座位图信号：入口链接 OR 正文声明 ---
        has_seatmap = dom.get("seat_map_link", {}).get("count", 0) > 0
        yes_sig = self.selectors.get("seatmap_signal_yes", "")
        no_sig = self.selectors.get("seatmap_signal_no", "")
        if no_sig and no_sig in body_text:
            has_seatmap = False
        elif yes_sig and yes_sig in body_text:
            has_seatmap = True

        raw = {
            "warnings": warnings,
            "status_source": status_source,
            "buy_btn_status": code,
            "buy_btn_text": btn_text,
            "page_gone": page_gone,
            "onsale_str": jsondata.get("sellStartTimeStr") if jsondata else None,
            "price_range": jsondata.get("priceRange") if jsondata else None,
            "perform_count": jsondata.get("performCount") if jsondata else None,
            "purchase_limitation": jsondata.get("purchaseLimitation") if jsondata else None,
            "need_real_name": jsondata.get("needRealNameCertified") if jsondata else None,
            "performs": (jsondata.get("performBases") or []) if jsondata else [],
            "dom": dom,
        }
        return EventSnapshot(
            url=url, platform=self.name,
            kind=self.classify_kind_by_seatmap(has_seatmap),
            title=title, status=status, tiers=tiers, has_seatmap=has_seatmap,
            onsale_time=onsale_ts, raw=raw,
        )
