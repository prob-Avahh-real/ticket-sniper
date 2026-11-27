"""通用页面采集 helper（平台无关，selectors 配置驱动）。

- extract_embedded_json：容错提取页面内嵌 JSON（文本节点里最长可解析的 {...}）。
  大麦等 SPA 把初始数据序列化在 TEXTNODE 里；节点文本可能被截断（未终止字符串），
  因此按长度取多个候选逐个尝试解析，全失败返回 None（调用方必须带 reason 报错）。
- dom_collect：按 selectors 配置批量提取 DOM 数据（count + 文本样本）。
"""
from __future__ import annotations

import json
import re
from typing import Optional


async def extract_embedded_json(page, max_candidates: int = 5) -> Optional[dict]:
    """提取页面文本节点里最长可解析的 JSON 对象。返回 None = 未找到（调用方报 reason）。"""
    texts = await page.evaluate(
        """() => {
          const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
          const out = [];
          let node;
          while ((node = walker.nextNode())) {
            const t = node.textContent.trim();
            if (t.startsWith('{')) out.push(t);
          }
          return out.sort((a, b) => b.length - a.length).slice(0, %d);
        }""" % max_candidates
    )
    for t in texts:
        try:
            return json.loads(t)
        except json.JSONDecodeError:
            continue
    return None


async def dom_collect(page, selectors: dict) -> dict:
    """按 selectors 配置采集 DOM。键为配置名，值为 CSS 选择器（None/空 = 跳过）。

    返回 {config_name: {"count": int, "samples": [text, ...]}}。
    选择器无效/找不到 → count=0（不抛错；数据缺失由上层带 reason 报告）。
    """
    out: dict = {}
    for key, sel in selectors.items():
        if not sel or not isinstance(sel, str):
            continue
        try:
            loc = page.locator(sel)
            n = await loc.count()
            samples = []
            for i in range(min(n, 20)):
                t = (await loc.nth(i).inner_text()).strip()
                samples.append(re.sub(r"\s+", " ", t))
        except Exception:  # noqa: BLE001 选择器失效 = 平台改版信号，count=0 由上层诊断
            out[key] = {"count": 0, "samples": [], "error": "selector_failed"}
            continue
        out[key] = {"count": n, "samples": samples}
    return out
