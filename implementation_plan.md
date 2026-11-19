# LuckTakeOut 毕业设计交付评估与收尾优化方案 (Implementation Plan)

## 一、毕设交付成熟度总体评估

**结论：本项目完全具备作为优秀本科毕业设计交付的条件（综合完成度 90%+）。**

### 核心优势（答辩核心得分点）
1. **多角色业务闭环完整**：覆盖顾客端（H5）、商户端（PC 后台 + ECharts 看板）、骑手端（H5 抢单配送）、运营端（Django Admin 入驻审核与全局审计）四方协同，包含 11 个后端业务模块、20 张数据表、68 条 API、25 个前端页面。
2. **高可靠交易与安全机制**：
   - 订单 10~80 八状态严格状态机（含退款申请 70 / 已退款 80 闭环）与状态变更日志；
   - 下单事务内 `select_for_update` 行级锁扣减库存，取消/超时自动取消（`cancel_unpaid_orders`）幂等回补库存；
   - 四类角色独立盐值签名 Token + 服务端强制作用域校验（杜绝 IDOR 水平越权）；
   - 商户营业状态与跨零点营业时段拦截、支付成功触发商户端 15 秒轮询新单站内信通知。
3. **受控 AI 点餐助手创新点突出**：
   - 采用“待确认草稿 + 服务端价格/库存重校验 + 顾客明示确认直转支付”架构，大模型无权直接写正式订单库；
   - 10 个 Function Calling 工具全程记录 `actor_role='ai'` 操作审计流水；
   - 内置离线规则化 Mock 引擎，无 API Key 或答辩现场断网时均可无缝降级演示。
4. **工程规范与文档体系极其扎实**：
   - 53 条 OpenSpec 规格要求 ↔ 130 项 Django 自动化测试；
   - `thesis-docs/` 涵盖任务书、需求分析、系统设计、产品说明、技术详解、答辩 27 问、使用说明、部署说明、PPT 大纲与讲稿，以及根目录 `一键启动系统.bat`。

---

## 二、全面排查发现的 6 项待优化问题

通过对代码实现、未提交改动（`git diff`）、数据库记录（`db.sqlite3`）和答辩文档的交叉走查，发现以下 **6 项影响答辩演示或代码审查的细节问题**，建议在最终交付前一次性收口：

> [!IMPORTANT]
> **问题 1（高优·AI 草稿卡片与多轮对话 Bug，直接影响答辩黄金演示路线）**
> 1. **草稿卡片店铺名空白 & 缺少备注展示**：后端 [takeout/ai_service/views.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/views.py#L34-L50) 的 `draft_to_dict()` 返回字段为 `merchant`，未返回 `merchantName` 与 `remark`；而前端 [AiChatPanel.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/components/AiChatPanel.vue#L187) 读取 `m.draft.merchantName`，导致 AI 生成草稿卡片后**店铺名称显示为空白**。
> 2. **单会话超过 20 条消息后“卡死”**：后端 [takeout/ai_service/agent.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/agent.py#L40-L43) 中 `_build_messages()` 使用了 `.order_by('id')[:20]`（取最早 20 条而非最近 20 条）。配合前端 24 小时会话持久化后，一旦对话超过 10 轮（20 条消息），新发送的消息会被切片丢弃。
> 3. **未确认的旧草稿在后续对话中重复挂载**：`chat()` 视图每次查询会话下最新的 `STATUS_PENDING` 草稿返回，若上一轮草稿未确认，下一轮询问“我的订单到哪了”时仍会重复附带旧草稿卡片。

> [!IMPORTANT]
> **问题 2（高优·离线 Mock 引擎能力补齐与评测脚本无害化）**
> 1. **离线 Mock 引擎与答辩讲稿对齐**：[takeout/ai_service/llm.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/llm.py#L113-L233) 的 `_mock_completion()` 目前在下单时固定选取第一个商户的第一道菜（如输入讲稿中的“我想吃川香小馆的水煮肉片”，Mock 却生成“招牌川菜套餐”），且缺少“查订单进度（我的订单到哪了）”和“申请退款”分支（输入这两类指令会误触发点餐草稿）。
> 2. **评测脚本污染真实数据库**：[takeout/scripts/evaluate_ai_metrics.py](file:///e:/毕设项目/pythonTakeOut/takeout/scripts/evaluate_ai_metrics.py) 槽位评测未调用真实 `ai_service` 链路，且运行后在 `db.sqlite3` 中残留了 `bench_customer_a`、`bench_customer_b` 等测试账号与草稿脏数据。

> [!WARNING]
> **问题 3（中优·顾客端 `Home.vue` 未提交改动与需求规格冲突）**
> 1. **硬编码假数据违背规格**：工作区未提交的 [Home.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/views/Home.vue#L210-L217) 将无评价商户的 `暂无评分` 改成了硬编码 `'4.8'`，并添加了 `月售 600+`、`起送 ¥20` 等静态假数据，直接违反 `openspec/specs/customer-ordering/spec.md` 与《02-需求分析》的真实数据约束。
> 2. **AI 悬浮按钮入口兼容性**：未提交改动移除了右下角 `.ai-fab` 悬浮球，仅保留搜索栏右侧按钮，与全套文档描述的“首页右下角 AI 悬浮按钮”不一致。建议**同时保留**搜索栏「✦ AI点餐」按钮与右下角 AI 悬浮球。

> [!NOTE]
> **问题 4（中优·商户营业时间设置与顾客端休息中状态展示）**
> 1. 商户端 [Shop.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/merchant/src/views/Shop.vue#L119-L121) 中“营业时间”目前为只读文本，且后端 [takeout/merchant/api_views.py](file:///e:/毕设项目/pythonTakeOut/takeout/merchant/api_views.py#L42-L43) 未支持修改 `open_time` / `close_time`。
> 2. 顾客端商户卡片与店铺头部未展示商户“休息中”状态标签。补齐后可完整演示“商户设置打烊/营业时间 → 顾客端显示休息中并拦截下单”的闭环。

---

## 三、拟执行的优化改动清单 (Proposed Changes)

### 1. 后端 AI 服务与离线 Mock 加固 (`takeout/ai_service/`)

#### [MODIFY] [views.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/views.py)
- `draft_to_dict(d)` 同时返回 `'merchant': d.merchant.name`、`'merchantName': d.merchant.name` 与 `'remark': d.remark`（既兼容旧测试又修复前端空白）。
- `chat(request)` 在调用 `run_agent` 前记录当前会话最大草稿 ID，仅当本轮新生成了待确认草稿时才在响应中返回 `draft`。

#### [MODIFY] [agent.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/agent.py)
- `_build_messages(session)` 改为按 `.order_by('-id')[:20]` 取最近 20 条消息再反转为时间正序，修复长会话截断丢消息 Bug。

#### [MODIFY] [llm.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/llm.py)
- 升级 `_mock_completion()`：
  - 新增**订单进度查询**（“到哪了/查订单/订单状态”）与**申请退款**（“退款/退单/不想要了”）分支；
  - 下单分支支持从数据库动态匹配 11 家商户名与 40 道菜名（支持只说菜名反推商户，如“水煮肉片”自动定位“川香小馆”）、识别中文/阿拉伯数量（如“两份/3个”）与口味备注（如“微辣/不要香菜”），遇到不存在的菜品（如“北京烤鸭”）友好提示并给出相近推荐。

#### [MODIFY] [evaluate_ai_metrics.py](file:///e:/毕设项目/pythonTakeOut/takeout/scripts/evaluate_ai_metrics.py)
- 使用 `transaction.atomic()` + 回滚（或测试后自动清理）机制，确保运行评测脚本不会污染 `takeout/db.sqlite3` 演示库；
- 槽位评测接入真实工具/Mock 解析链路。

---

### 2. 商户营业时间配置与顾客端展示 (`takeout/merchant/` & `web/`)

#### [MODIFY] [api_views.py](file:///e:/毕设项目/pythonTakeOut/takeout/merchant/api_views.py) & [views.py](file:///e:/毕设项目/pythonTakeOut/takeout/merchant/views.py)
- `merchant/api_views.py::update_info` 支持接收并保存 `openTime`、`closeTime`（格式 `HH:MM`，传空表示全天营业）。
- `merchant/views.py::merchant_to_dict` 增加 `isOpen`（调用 `merchant_accepting_orders(m)[0]`）、`openTime`、`closeTime` 字段（保持原有字段不变，不影响既有单元测试）。

#### [MODIFY] [Shop.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/merchant/src/views/Shop.vue)
- 将只读的“营业时间”改为可编辑的时间选择/输入框（支持设置如 `09:00` ~ `22:00` 或留空代表全天营业）并随“保存修改”提交。

#### [MODIFY] [Home.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/views/Home.vue) & [Merchant.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/views/Merchant.vue) & [AiChatPanel.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/components/AiChatPanel.vue)
- `Home.vue`：
  - 恢复真实评分口径：`m.rating != null ? `${Number(m.rating).toFixed(1)} 分` : '暂无评分'`；
  - 移除硬编码的 `月售 600+`、`约 30 分钟`、`起送 ¥20`，替换为真实营业状态标签（`营业中` / `休息中`）与统一配送费 `配送 ¥{{ m.deliveryFee }}`；
  - 同时保留搜索栏右侧「✦ AI点餐」按钮与右下角 `.ai-fab` 悬浮按钮。
- `Merchant.vue`：当商户处于打烊/非营业时段时，在店铺头部显示「休息中」标签。
- `AiChatPanel.vue`：草稿卡片兼容 `m.draft.merchantName || m.draft.merchant`，并在有 `remark` 时展示 `备注：{{ m.draft.remark }}`。

---

### 3. 演示数据库清理、快照同步与文档收口

#### [MODIFY] `takeout/db.sqlite3` & [takeout_sqlite_full.sql](file:///e:/毕设项目/pythonTakeOut/thesis-docs/db/takeout_sqlite_full.sql)
- 清理 `db.sqlite3` 中由评测脚本残留的 `bench_customer_a`、`bench_customer_b` 及其关联会话/草稿/日志，清理无图片的 `测试新菜`（或补齐图片）；
- 重新运行 `thesis-docs/db/export_snapshot.py` 导出干净的 SQL 快照。

#### [MODIFY] [项目整理.md](file:///e:/毕设项目/pythonTakeOut/项目整理.md) & [06-答辩应对问答.md](file:///e:/毕设项目/pythonTakeOut/thesis-docs/06-答辩应对问答.md) & [07-项目使用文档.md](file:///e:/毕设项目/pythonTakeOut/thesis-docs/07-项目使用文档.md) & [09-答辩PPT大纲与自述讲稿.md](file:///e:/毕设项目/pythonTakeOut/thesis-docs/09-答辩PPT大纲与自述讲稿.md)
- 同步 AI 量化评估已闭环的数据结论、`cancel_unpaid_orders` 已落地的表述、Mock 支持全链路（含查单与退款）的说明，以及首页 AI 双入口（搜索栏按钮 + 右下角悬浮球）说明。

---

## 四、验证计划 (Verification Plan)

### 1. 自动化测试与构建验证
```powershell
# 1. 后端系统检查与全量单元测试（确保 130+ 项测试 100% 通过）
cd e:\毕设项目\pythonTakeOut\takeout
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py test

# 2. 运行 AI 量化基准评估脚本并确认数据库零脏数据残留
.venv\Scripts\python.exe scripts\evaluate_ai_metrics.py

# 3. 前端三端 TypeScript 类型检查与生产构建
cd e:\毕设项目\pythonTakeOut\web
npm run build
```

### 2. 答辩黄金链路端到端验证
1. 启动服务后访问顾客端 `/`、商户端 `/merchant/`、骑手端 `/rider/`、运营端 `/admin/`；
2. 在离线 Mock 模式下测试 AI 助手输入“我想吃川香小馆的水煮肉片，微辣”，验证草稿卡片正确显示商户名「川香小馆」、菜品「水煮肉片 ¥38.00」、备注「微辣」及默认收货地址；
3. 验证数据库快照 `import_snapshot.py` 恢复流程正常。
