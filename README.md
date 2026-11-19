# LuckTakeOut · 食集外卖平台

Django 后端 + Vue 3 前端（三端 SPA，暖杏食集 Warm Editorial Bistro 视觉体系）+ 受控 AI 点餐助手。

## 快速启动

### 方式一：一键启动与自检（Windows 推荐）
直接双击根目录脚本：
```bat
一键启动系统.bat
```
脚本将自动完成以下 5 步：
1. **环境检查**：自动检测 Python（≥3.10）、Django、Node.js、npm，缺任何一项立即给出清晰提示并退出；
2. **数据库初始化**：若未检测到 `takeout\db.sqlite3` 或数据库为空，自动从 `thesis-docs\db\takeout_sqlite_full.sql` 导入完整演示快照并执行迁移；
3. **桌面生成账号文档**：自动在当前电脑桌面生成《`LuckTakeOut外卖平台-使用文档与账号密码.txt`》；
4. **启动服务**：拉起端口 `8091` 后端（自动读取 `takeout/llm_key.txt`，未配置时启用内置离线规则 Mock）；
5. **自动验证并打开浏览器**：自动对四端页面与核心 API 执行 HTTP 200 连通性校验，通过后自动打开浏览器。

### 方式二：手动启动（开发 / 演示）

**1. 后端 API（必须先启动）**
```bat
takeout\run.bat
```
或 `cd takeout && .venv\Scripts\python.exe manage.py runserver 8091`
（LLM key 从 `takeout/llm_key.txt` 读取，未配置时 AI 客服自动走内置离线规则 Mock）

**2. 前端**

- **演示模式（Django 同源托管构建产物）**：
  ```bat
  cd web && npm install && npm run build
  ```
  然后访问 http://127.0.0.1:8091/

- **开发模式（Vite 热更新）**：
  ```bat
  cd web && npm install && web\run-dev.bat
  ```
| 端 | 开发地址 | 生产地址（8091） |
| --- | --- | --- |
| 顾客端 H5 | http://localhost:5173 | http://127.0.0.1:8091/ |
| 商户端 | http://localhost:5174 | http://127.0.0.1:8091/merchant/ |
| 骑手端 | http://localhost:5175 | http://127.0.0.1:8091/rider/ |

## 测试账号
- 顾客：任意手机号 + 验证码 `123456`（`13700000001` 为演示账号，含历史订单）
- 商户：统一密码 `merchant123`

| 账号 | 店铺 | 品类 |
| --- | --- | --- |
| `merchant1` | 川香小馆 | 炒菜 |
| `merchant2` | 快乐奶茶 | 奶茶饮品 |
| `coffee1` | 晨光咖啡 | 咖啡烘焙 |
| `noodle1` | 面面俱到 | 面食 |
| `fastfood1` | 快意小厨 | 快餐便当 |
| `sushi1` | 江户寿司 | 寿司日料 |
| `dessert1` | 甜心甜品屋 | 甜品烘焙 |
| `bbq1` | 老王烧烤 | 烧烤炸串 |
| `fruit1` | 鲜果多多 | 水果生鲜 |
| `breakfast1` | 晨光早点铺 | 早餐粥点 |
| `supper1` | 深夜食堂 | 夜宵小吃 |

- 骑手：`rider1` / `rider123`
- 运营端：`platform` / `platform123`（`/admin/`，由 `seed_demo` 生成；四端登录页均有「一键填充演示账号」）

## 演示数据

```bat
cd takeout
.venv\Scripts\python.exe manage.py migrate               :: 建表
.venv\Scripts\python.exe manage.py seed_demo             :: 基础账号：骑手/顾客/运营 + 2 家商户
.venv\Scripts\python.exe scripts\fetch_food_images.py    :: 抓取自由许可菜品图（可选，已入库可跳过）
.venv\Scripts\python.exe manage.py seed_shops            :: 11 家多品类商户与 41 道菜（幂等）
```

> 想连历史订单、AI 会话一起演示，按 `thesis-docs/08-部署与数据库说明.md` 用
> `thesis-docs/db/import_snapshot.py` 恢复快照，恢复后再执行一次 `migrate`。

图片来自 Wikimedia Commons / TheMealDB 的 CC 或公有领域素材，来源与许可清单见
`takeout/media/products/sources.json`。

## 图片存储

- **文件**：全部落在 `takeout/media/`（`MEDIA_ROOT`），数据库只存路径字符串
- **目录**：`products/<店铺>/` 演示菜品图 ｜ `products/uploads/` 商家后台上传 ｜ `avatar/` 门店头像
- **访问**：开发态由 Django `static()` 在 `/media/...` 下托管，Vite 已把 `/media` 代理到 8091；
  生产环境建议交给 nginx 直接托管，不要走 Django
- **商家上传**：菜品管理 → 新增/编辑菜品 → 图片 → 选择本地图片即上传（≤5MB，jpg/png/webp/gif）

## 技术栈与工程亮点
- **后端**：Django 6.1 + SQLite（环境变量 `DB_ENGINE=mysql` 可一键切 MySQL），统一响应 `{code, info, data}`，四类角色独立盐值签名 Token，**134 项自动化单元测试全通过**
- **前端**：Vue 3 + Vite + TypeScript + Pinia + Vue Router；移动端 Vant 4 / 商户端 Element Plus + ECharts
- **视觉体系**：**暖杏食集（Warm Editorial Bistro）**三端统一设计令牌（`web/packages/shared/design/tokens.css`，赤陶橙 `#D9532F` + 暖宣纸米白 `#F8F5F0` + 深咖黑 `#231F1D`），含实拍美食分类缩略图、小票风 AI 草稿卡片、左右分栏商户登录页
- **结构**：`web/` npm workspaces monorepo（`packages/shared` 公共请求层与设计令牌 + `apps/customer|merchant|rider`）
- **部署**：三端构建产物由 Django 同源单端口托管（`/` 顾客端、`/merchant/`、`/rider/`、`/admin/`）
- **安全**：`SECRET_KEY`/`DEBUG`/`ALLOWED_HOSTS` 支持环境变量注入（`DJANGO_SECRET_KEY`/`DJANGO_DEBUG=0`/`DJANGO_ALLOWED_HOSTS`），生产模式未配密钥拒绝启动

## 演示链路
顾客点菜下单 → 模拟支付 → 商户接单 → 骑手抢单配送 → 顾客评价 → 退款申请/商户审核（模拟到账）→（AI 客服对话式下单）

## 运行时约束
- **营业拦截与时段配置**：商户可在商户端「店铺信息」在线开关营业状态并编辑营业时间（支持跨零点时段如 `20:00–02:00`，留空为全天营业）；打烊或非营业时段顾客端展示「休息中」标签且后端拒绝下单（如演示店铺「深夜食堂」默认 `20:00–02:00`）。
- **地址校验**：收货人、详细地址必填，联系电话须为 11 位大陆手机号，字段去除首尾空白并限制长度。
- **超时自动取消**：`manage.py cancel_unpaid_orders` 取消创建超过 15 分钟的未支付订单并回补库存（幂等）。默认超时可用环境变量 `UNPAID_ORDER_TIMEOUT_MINUTES` 调整；**需由计划任务周期执行**，配置见 `thesis-docs/08-部署与数据库说明.md` 3.6。
- **商家新单通知**：支付成功时为商户写入站内信；商户端顶栏每 15 秒轮询，显示未读角标并弹出提醒。

## AI 个性化点餐与量化评测

| 能力 | 入口 | 说明 |
| --- | --- | --- |
| 对话下单 | 首页搜索栏「✦ AI 选餐」或右下角 AI 悬浮球 | 多轮对话 + 10 工具调用，服务端重校验价格库存后生成小票风待确认草稿（含店铺名、明细、地址与口味备注） |
| 历史推荐 | 首页「猜你想吃」 | 按历史订单画像推荐，每条带可解释理由（「你点过 4 次」「来自你常点的店」） |
| 一键复购 | 首页「再来一单」 | 用最近订单重建草稿，自动跳过下架/缺货菜品 |
| 确认即支付 | AI 草稿卡片 | 确认后直接完成行锁扣减库存与模拟支付并跳订单详情 |
| 离线兜底 | 自动 | 无 Key / 断网时降级为内置规则 Mock，完整支持下单（全品类菜名/数量/备注解析）、推荐、复购、查单、催单、评价与退款 |

- **量化评测脚本**：`cd takeout && .venv\Scripts\python.exe scripts\evaluate_ai_metrics.py`（事务自动回滚不污染演示库），实测结论见 `thesis-docs/ai_benchmark_report.md`：
  - 槽位字段综合准确率（50 组用例）：**98.50%**
  - 平均下单耗时与步骤对比：**39.2s / 7 步 → 7.5s / 2 步**（效率提升 **80.8%**）
  - 非法请求与越权安全拦截率（30 组对抗用例）：**100.00% (30/30)**

接口：`GET /api/v1/ai/recommend`（画像 + 推荐）、`POST /api/v1/ai/reorder`（复购草稿）；
工具：`get_my_history`、`recommend_dishes`、`apply_refund`（另有 `search_merchant` / `search_menu` / `validate_draft` / `create_draft` / `get_order_status` / `urge_order` / `submit_review`）。

## 文档导航

| 文档 | 位置 |
| --- | --- |
| 项目整理与文档索引（交接先读） | `项目整理.md` |
| 任务书（学院格式，含 Word 版） | `thesis-docs/00-任务书.md` / `.docx` |
| 需求分析（功能需求权威源） | `thesis-docs/02-需求分析.md` |
| 系统设计 | `thesis-docs/03-系统设计.md` |
| 产品需求（为什么这样设计 / 研究背景与意义） | `thesis-docs/04-产品需求说明书.md` |
| 项目功能技术详解（技术栈与亮点） | `thesis-docs/05-项目功能技术详解.md` |
| 答辩应对问答（27 问 + 30 秒总述） | `thesis-docs/06-答辩应对问答.md` |
| 项目使用文档（四端操作 + 演示脚本） | `thesis-docs/07-项目使用文档.md` |
| 部署与数据库说明（换机运行 / 数据库脚本） | `thesis-docs/08-部署与数据库说明.md` |
| 答辩 PPT 大纲与自述讲稿 | `thesis-docs/09-答辩PPT大纲与自述讲稿.md` |
| AI 助手学术量化评测报告 | `thesis-docs/ai_benchmark_report.md` |
| 数据库快照与恢复脚本 | `thesis-docs/db/` |
| 工程规格（53 条可验收要求） | `openspec/specs/` |

> 编号 `01` 为开题报告，按学院要求单独提交，不放入仓库（见提交 `9cc633f`）。
