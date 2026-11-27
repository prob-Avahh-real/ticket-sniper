# 里程碑 / Milestones

> 分阶段推进：每个里程碑有明确交付物与**可机器/清单判定的验收标准**。
> 变更控制：中途新需求默认进 backlog；插入当前迭代需先评估对测试/发布的影响并记录。

## M0 调研/原型（当前）

**交付物**：平台矩阵（含调研来源标注）、内场优先座位策略引擎（纯逻辑）、URL 平台识别、
9 平台适配器骨架（selectors 全配置化）、CLI（demo/matrix/classify/plan）、流程规划（kind 分流）。

**验收（已完成）**：
- [x] `pytest` 全绿（座位策略 9 用例 + 分类 10 平台 + 适配器配置/流程）
- [x] `ticketsniper demo` 输出 5 个场景决策（strict/tier_only/any/连座/中间偏好）
- [x] 调研来源标注：检索（2026-11-26）/ 官方文档 / 结构性判断（待实测）

**已知未做**：浏览器执行层（Playwright）、真实站点验证——所有 selectors 为占位配置，需实测校准。

## M1 可演示 MVP（大麦单平台闭环）—— 进行中

**M1a 会话层 + 通用采集 + 大麦 selectors 校准（不依赖账号，已完成）**：
- [x] `browser.py`：BrowserSession（持久 profile、限频+随机延迟、human_hook 协议、步骤日志）
- [x] `collector.py`：通用采集 helper（内嵌 JSON 容错提取 + selectors 配置驱动 DOM 采集）
- [x] 大麦真实页面 selectors 校准（2026-11-27，3 类状态页探针）：
  - 票档行 `.select_right_list_item.sku_item`（`.skuname` 票档名、`span.notticket` 缺货标记）
  - 内嵌 JSON：sellStartTime(ms)/buyBtnText/buyBtnStatus/performBases/priceRange/purchaseLimitation
  - buyBtnStatus 映射：204=在售、91=缺货登记、100=渠道不支持、303=已下架（未知 code 不猜）
  - 座位图信号：`a.seat__map` 入口 + 正文「支持自主选座/不支持选座」（不支持优先）
- [x] `notify.py`：macOS 系统通知 + Server酱微信（SERVERCHAN_SENDKEY，未配置显式报 reason）
- [x] CLI `observe <url> [--headed|--json|--no-prompt|--notify]`
- [x] 状态判定加固（2026-11-27）：DOM 文本信号兜底（JSON 字段收缩时按正文文案判定）、404 检测（NOT_FOUND）、`--json` 纯净 stdout（步骤日志走 stderr）
- [x] CLI `watch <url> [--interval|--pre-window|--max-wait|--notify|--headed]`：开售监听循环（watcher.py，平台无关），状态变化/开售即通知，人工接管下单（不自动下单红线）
- [x] 测试：pytest 53 全绿（含大麦 3 个真实页面 fixtures 纯函数解析、watcher 等待策略/循环、CLI 输出契约）；`-m live` 4 个真实浏览器闭环全过

**M1b 大麦真实闭环（依赖用户账号，待输入）**：
- [ ] 登录（持久 profile + 滑块人工确认）
- [ ] 观演人预填（实名一票一证，任务创建强制预填）
- [ ] 开售倒计时 → 到点刷新 → 选票档 → 提交订单（每单≤4 张红线）
- [ ] 支付/短信验证恒人工确认（confirm_requires_human=True）

**交付物（M1 完整范围）**：
- 大麦观察闭环：演出页 collect → 开售提醒（`watch`）→ 票档/观演人预选 → 人工确认下单（或仅演练不下单）
- 通知：系统通知 + 微信（Server酱/企业微信）
- ~~Flutter App 骨架~~ **（2026-11-27 范围变更：移出 M1，标 na/optional）**——通知已由微信推送覆盖，购票本体在 Mac 浏览器，手机端购票用官方 App；不为形式完整硬加移动壳。若 M3 需远程面板，届时用 web 面板替代。

**验收**：用真实大麦账号对一场真实演出完整走一遍流程（有日志/录屏证据）。
**前置条件**：用户提供大麦账号与一场目标演出。

## M2 可测试 Beta（多平台 + 内场选座图）

**交付物**：
- 大麦选座场次：SVG/DOM 座位图解析 → SeatCandidate（区域/排/号/价格）
- Ticketmaster/AXS：queue-it 等候室状态机实测（进队→队列号→放行→选座）
- DICE 候补监听；秀动/票星球/猫眼票档实测
- 风控验证：无头检测对策、限频参数、滑块人工兜底
- 智能硬件 optional 判定：手表通知 + 一键确认（若经验证有真实用途才做，否则标 na）

**验收**：≥2 平台各完成一次真实 E2E；每次失败有 reason 日志；成功率/失败模式记录成表。

## M3 Release

**交付物**：常驻执行器（家用机/服务器，时区感知调度）、多任务并发、成功率面板、watch 通知（视 M2 判定）。

**验收**：真实抢票 ≥10 场，内场命中率有数据；平台改版时只需改配置不改流程。

## 风险清单

| 风险 | 对策 |
|------|------|
| 平台改版（选择器失效） | selectors 全配置化 + notes 记录校准日期 |
| 风控升级（指纹/行为检测） | 限频、随机延迟、单账号单会话；人工兜底 |
| 实名制（观演人） | 任务创建时强制预填 observers |
| 支付绑定 | 支付环节恒人工确认（confirm_requires_human=True） |
| 时区（全球场次） | 所有时间 tz-aware；开售时间转本地时区展示 |
| 账号封禁 | 用户知情；红线见 README「风控与合规」 |
