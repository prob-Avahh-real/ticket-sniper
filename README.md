# 🎫 Ticket Sniper — 全球脱口秀/演出抢票工具（内场优先）

从第三方票务平台抢购全球脱口秀/演出门票，核心卖点：**内场优先选座策略**。
当前进度（M1 进行中）：策略引擎 + 平台识别 + 适配器骨架 + Playwright 会话层 + 大麦 selectors
已校准（真实页面实测），CLI 可真实观察演出状态；登录下单闭环待用户账号。

> 与 `ticket-hunter` 的区别：ticket-hunter 是自建「卖票平台」（卖家侧引擎+小程序）；
> 本工程是「在别人平台上买票」的客户端（买家侧）。同域不同产品。

## 架构

```
                 ┌───────────────────────────────┐
                 │  Flutter App（M1 起）           │
                 │  任务管理 · 倒计时 · 通知 · 人工确认 │
                 └───────────────┬───────────────┘
                                 │
 ┌──────────────┐       ┌───────▼────────┐      ┌──────────────┐
 │ URL → classify│──────►│ 平台适配器       │─────►│ 座位策略引擎   │
 │ (kind 分流)   │       │ collect / plan │      │ 内场优先       │
 └──────────────┘       │ selectors 配置  │      │ 降级链         │
                        └───────┬────────┘      └──────┬───────┘
                                │                      │
                        ┌───────▼──────────────────────▼──┐
                        │ 浏览器执行器（M1：Playwright 会话）│
                        │ human_hook：验证码/支付 → 人工     │
                        └─────────────────────────────────┘
```

**扩展点（新增平台 = 3 步，核心循环不动）**：
1. `platforms/` 加一个适配器文件（URL 正则 + selectors 配置 + 平台画像）
2. `platforms/__init__.py` REGISTRY 注册一行
3. `tests/test_classify.py` 加一条 URL 用例

**kind 分流（执行流程按种类走，不按平台特判）**：
`SEATMAP`（选座图）/ `TIER_ONLY`（只选票档）/ `QUEUE`（先排队后选座）/ `BALLOT`（候补抽签）。

## 内场策略引擎（`core/seats.py`）

- 目标区按优先级排序：`ZonePref` 表达「内场VIP区」「内场A区」等，匹配区域名/票档名关键字
- 同区排序：**排数优先**（每排 −10），同排**中间优先**（离舞台中线 ±20）
- 多张连座：同排相邻（座位号连续）；限 `max_row` / `max_price`
- 降级链（任务配置）：`STRICT`（只要内场，没有就放弃）→ `TIER_ONLY`（同票档保底）→ `ANY`
- 每个决策带完整日志；失败必带 `reason`（可诊断，禁止静默失败）
- 脱口秀场景：演唱会「内场」= 场地票；脱口秀剧场 = 前排/池座。同一引擎，
  区别只在 `ZonePref` 关键字（如「池座」「前排」）。

## 平台矩阵（调研 2026-11-26）

| 平台 | 地区 | kind | 内场能力 | 风控 | 依据 |
|------|------|------|---------|------|------|
| 大麦 Damai | 中国 | TIER_ONLY/SEATMAP | 选座场次可指定内场区 | 滑块+指纹 | 检索：头部脱口秀首选，实名≤4张/单，开票30分钟售罄案例 |
| 猫眼 Maoyan | 中国 | TIER_ONLY | 票档式 | 滑块 | 检索：大麦售罄后余票释放渠道 |
| 票星球 Piaoxingqiu | 中国 | TIER_ONLY | 票档式 | 限流 | 检索：部分脱口秀场次独家/同步开售 |
| 秀动 ShowStart | 中国 | TIER_ONLY | livehouse 不对号→前排票档 | 限流 | 检索：livehouse/独立喜剧主渠道之一 |
| 笑果小程序 | 中国 | 待定（小程序 WebView） | 驻场演出 | — | 检索：驻场专用渠道，M1 后评估 |
| Ticketmaster/Live Nation | 美/加/英/欧/澳新等 | QUEUE | 座位图选座 | queue-it+Akamai（官方：已拦130亿+ bot） | 官方 blog + Queue-it 官方文档 |
| AXS | 美/英 | QUEUE | 座位图选座 | waiting room | 官网+对比文 |
| DICE | 英/美独立喜剧 | BALLOT | 无选座，waiting list 制 | app-first | 结构性判断，待实测 |
| See Tickets | 英/欧 | TIER_ONLY/SEATMAP | 部分场次 | 限频 | 结构性判断，待实测 |
| Eventim | 德/欧 | TIER_ONLY/SEATMAP | 部分场次 | 限频 | 结构性判断，待实测 |
| Ticketek（澳新）/ eplus·Pia·Lawson（日）/ Interpark（韩） | — | backlog | — | — | 结构性判断，M2+ 按需加 |

标注「结构性判断」= 无一手实测，基于平台公开机制推断；「检索/官方」= 有 2026-11-26 当日检索来源。

## 红线（风控与合规）

- 仅个人自用、不转售；不超平台限购；单账号单会话，不搞 IP 池/多账号矩阵
  （Queue-it 官方数据：50%+ 拦截来自同 IP 多队列位——多开=找死）
- 限频 + 随机人类延迟；验证码一律人肉（human_hook），禁止接打码平台
- 平台 ToS 违规有封号风险——用户知情
- 不逆向 app 签名/协议加密，走浏览器自动化

## 快速开始

```bash
cd ~/Projects/active/tools/ticket-sniper
/opt/miniconda3/bin/python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev,automation]"

# 浏览器执行层（M1，需 Playwright）
PLAYWRIGHT_DOWNLOAD_HOST=https://npmmirror.com/mirrors/playwright \
  .venv/bin/python -m playwright install chromium

.venv/bin/python -m pytest                      # 测试全绿（40 用例）
.venv/bin/python -m ticketsniper demo           # 内场策略演示
.venv/bin/python -m ticketsniper matrix         # 平台矩阵
.venv/bin/python -m ticketsniper classify <url> # 平台识别
.venv/bin/python -m ticketsniper plan <url>     # 流程规划
.venv/bin/python -m ticketsniper observe <detail.damai.cn/item.htm?id=…>  # M1：真实观察
.venv/bin/python -m ticketsniper observe <url> --notify   # 观察 + macOS 系统通知
.venv/bin/python -m ticketsniper watch <url> --notify     # M1：开售监听（状态变化/开售即通知，Ctrl-C 退出）
```

`observe` 输出：平台/状态（在售·售罄·预售·未开售·已下架）、状态依据、开售时间（本地时区）、票档列表、
限购与实名要求、选座图有无；`--json` 输出纯净完整快照（日志走 stderr，可直接管道）。持久 profile 在 `~/.ticket-sniper/profiles/<平台>/`。

`watch` 持续轮询演出页：开售前自动待机到开售时刻（`--pre-window` 提前高频），状态变化（售罄→回流等）或开售立即通知，
随后人工接管下单——本工具**不自动下单**。`--interval`/`--max-wait`（分钟，0=不限）可调。

## 里程碑

见 [MILESTONES.md](MILESTONES.md)：M0 原型（已完成）→ M1 大麦闭环 MVP（M1a 会话层/采集/校准已完成；
M1b 登录下单闭环待用户账号）→ M2 多平台 Beta → M3 Release。

## License

MIT
