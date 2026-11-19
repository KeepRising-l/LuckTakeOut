# LuckTakeOut 毕业设计收尾优化与交付总结 (Walkthrough)

## 一、本次完成的 6 项收尾优化

### 1. AI 点餐助手草稿卡片与长会话稳定性修复
- **草稿字段与备注完整展示**：在 [views.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/views.py#L34-L52) 的 `draft_to_dict()` 中同时返回 `merchant`、`merchantName` 与 `remark`，并在前端 [AiChatPanel.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/components/AiChatPanel.vue#L184-L205) 草稿卡片中兼容展示店铺名称与顾客口味备注（如“不要香菜”、“微辣”）。
- **本轮草稿精准关联**：在 [views.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/views.py#L85-L96) 的 `chat()` 中记录当轮执行前的最大草稿 ID，仅当本轮对话新生成了待确认草稿时才返回 `draft`，避免后续非点餐问答（如查单、能力询问）重复挂载旧草稿卡片。
- **长会话最近 20 条消息截取修复**：在 [agent.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/agent.py#L38-L46) 中将 `_build_messages()` 改为按 `.order_by('-id')[:20]` 取最近 20 条消息再反转为时间正序，解决配合前端 24 小时会话恢复后超过 10 轮对话丢弃新消息的问题。

### 2. 离线 Mock 引擎全链路升级与量化评测脚本无害化
- **内置离线 Mock 引擎增强**：在 [llm.py](file:///e:/毕设项目/pythonTakeOut/takeout/ai_service/llm.py#L113-L287) 中补齐“查订单进度”和“申请退款”两条分支，并升级下单意图解析 `_parse_mock_order_intent()`：
  - 支持从数据库动态匹配 11 家商户与 40 道在售菜品（支持仅说菜名反推所属商户，如“我想吃水煮肉片”自动定位“川香小馆”）；
  - 支持中文/阿拉伯数字数量解析（如“两份”、“3个”）与口味备注提取（如“不要香菜”、“微辣”、“加冰”）；
  - 遇到不存在的菜品（如“北京烤鸭”）友好拒绝，不再盲目下单第一道菜。
- **量化评测脚本接入真实链路并自动回滚**：在 [evaluate_ai_metrics.py](file:///e:/毕设项目/pythonTakeOut/takeout/scripts/evaluate_ai_metrics.py#L51-L62) 中调用 `ai_service.llm._parse_mock_order_intent` 真实解析逻辑，并通过 `transaction.atomic()` + `transaction.set_rollback(True)` 确保评测运行完毕后不向 `db.sqlite3` 残留任何临时测试账号或草稿。

### 3. 顾客端首页规格对齐与 AI 双入口保留
- **恢复真实数据展示口径**：在 [Home.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/views/Home.vue#L205-L225) 中移除硬编码的 `4.8` 假评分、`月售 600+`、`起送 ¥20` 等静态假值，严格对齐 [spec.md](file:///e:/毕设项目/pythonTakeOut/openspec/specs/customer-ordering/spec.md#L47-L56) 规格（无评价显示 `暂无评分`，展示真实营业时间、营业状态与平台统一配送费）。
- **AI 助手双入口并存**：在 [Home.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/views/Home.vue#L118-L239) 中同时保留顶部搜索栏右侧「✦ AI点餐」按钮与右下角 `.ai-fab` 悬浮球，兼顾视觉体验与全套文档/讲稿的操作习惯。

### 4. 商户端营业时间编辑与顾客端“休息中”状态闭环
- **商户端可配置营业时间**：后端 [api_views.py](file:///e:/毕设项目/pythonTakeOut/takeout/merchant/api_views.py#L115-L147) 的 `update_info` 支持校验并保存 `openTime` 与 `closeTime`（支持跨天时段如 `20:00` 至 `02:00`，留空表示全天营业）；前端商户工作台 [Shop.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/merchant/src/views/Shop.vue#L121-L128) 改为可编辑输入框。
- **顾客端实时展示营业状态**：后端 [merchant/views.py](file:///e:/毕设项目/pythonTakeOut/takeout/merchant/views.py#L14-L35) 返回 `isOpen`（基于 `merchant_accepting_orders` 计算）、`openTime`、`closeTime`，顾客端 [Home.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/views/Home.vue) 与 [Merchant.vue](file:///e:/毕设项目/pythonTakeOut/web/apps/customer/src/views/Merchant.vue#L80-L94) 对打烊或非营业时段商户展示「休息中」标签。
- **演示种子营业时间优化**：在 [seed_shops.py](file:///e:/毕设项目/pythonTakeOut/takeout/common/management/commands/seed_shops.py#L21-L77) 中将日间主力演示商户（如 `川香小馆` 等 10 家）营业时段设为 `06:00~23:00/23:59`（保证早间/下午答辩与晚间排练随时可下单），将 `深夜食堂` 设为跨零点时段 `20:00~02:00`（白天答辩时天然呈现“跨天营业时段 + 休息中标签 + 下单拦截”效果）。

### 5. 演示数据库清理与快照同步
- 清理了 `takeout/db.sqlite3` 中残留的 `bench_customer_a`、`bench_customer_b` 及无图片的测试废菜 `测试新菜`；
- 重新执行 `manage.py seed_shops` 并运行 [export_snapshot.py](file:///e:/毕设项目/pythonTakeOut/thesis-docs/db/export_snapshot.py) 导出纯净的 [takeout_sqlite_full.sql](file:///e:/毕设项目/pythonTakeOut/thesis-docs/db/takeout_sqlite_full.sql)。

### 6. 论文与答辩文档口径同步 & 一键启动器重构
- 同步更新了 [项目整理.md](file:///e:/毕设项目/pythonTakeOut/项目整理.md)、[06-答辩应对问答.md](file:///e:/毕设项目/pythonTakeOut/thesis-docs/06-答辩应对问答.md)、[07-项目使用文档.md](file:///e:/毕设项目/pythonTakeOut/thesis-docs/07-项目使用文档.md)、[09-答辩PPT大纲与自述讲稿.md](file:///e:/毕设项目/pythonTakeOut/thesis-docs/09-答辩PPT大纲与自述讲稿.md) 与 [ai_benchmark_report.md](file:///e:/毕设项目/pythonTakeOut/thesis-docs/ai_benchmark_report.md)（包括修正讲稿中“水煮肉片 28 元”的真实价格台词）。
- 重构了根目录 [一键启动系统.bat](file:///e:/毕设项目/pythonTakeOut/一键启动系统.bat) 与 [launch_system.ps1](file:///e:/毕设项目/pythonTakeOut/takeout/scripts/launch_system.ps1)：
  - `.bat` 采用纯 ASCII + Windows CRLF 换行符，彻底消除 `cmd.exe` 代码页切换导致的中文乱码；
  - 自动检测当前电脑的 Python（≥3.10）、Django、Node.js、npm 环境，缺失任何一项即给出中文提示并退出；
  - 自动检测并从 `thesis-docs/db/takeout_sqlite_full.sql` 导入数据库快照、执行迁移；
  - 自动在当前电脑桌面生成《`LuckTakeOut外卖平台-使用文档与账号密码.txt`》（包含四端网址、11 家商户与顾客/骑手/运营全部账号密码、演示流程）；
  - 自动启动服务并对四端页面与核心 API 执行 HTTP 200 连通性校验，验证通过后自动打开浏览器。

---

## 二、验证结果

| 验证项 | 执行命令 | 结果 |
| --- | --- | --- |
| Django 系统自检 | `python manage.py check` | **0 issues** |
| 后端全量自动化测试 | `python manage.py test` | **134 项测试全部通过 (OK)** |
| AI 学术基准量化评测 | `python scripts/evaluate_ai_metrics.py` | 槽位准确率 **98.50%**、耗时缩短 **80.8%**、安全拦截率 **100.00% (30/30)**，数据库零脏数据残留 |
| 前端三端类型检查与构建 | `cd web && npm run build` | `@takeout/customer`、`@takeout/merchant`、`@takeout/rider` 全部构建通过 |
| 数据库快照导出 | `python thesis-docs/db/export_snapshot.py` | `thesis-docs/db/takeout_sqlite_full.sql` 已同步更新 |
