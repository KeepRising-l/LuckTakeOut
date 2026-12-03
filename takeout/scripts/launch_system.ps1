param(
    [switch]$CheckOnly,
    [switch]$VerifyAndExit
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

# 获取项目根目录 (takeout\scripts\ 的上两级)
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $ScriptDir)
Set-Location $ProjectRoot

$Host.UI.RawUI.WindowTitle = "LuckTakeOut 外卖平台 - 一键环境检查与启动器"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "          LuckTakeOut 外卖平台 - 运行环境检查与一键启动器" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "项目路径: $ProjectRoot" -ForegroundColor Gray
Write-Host ""

# ----------------------------------------------------------------------
# [1/5] 检查当前电脑运行环境 (Python / Django / Node.js / npm)
# ----------------------------------------------------------------------
Write-Host ">>> [1/5] 正在检查当前电脑运行环境..." -ForegroundColor Yellow

# 1.1 检查 Python
$PythonExe = $null
$VenvPython = Join-Path $ProjectRoot "takeout\.venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    $PythonExe = $VenvPython
    $PyVerOutput = & $PythonExe --version 2>&1
    Write-Host "  [√] Python 环境 (项目内置虚拟环境): $PyVerOutput" -ForegroundColor Green
} else {
    $SysPython = Get-Command python -ErrorAction SilentlyContinue
    if ($null -eq $SysPython) {
        Write-Host ""
        Write-Host "  [X] 环境缺失: 当前电脑未检测到 Python 运行环境！" -ForegroundColor Red
        Write-Host "      请先安装 Python 3.10 或更高版本（安装时请勾选 'Add Python to PATH'）。" -ForegroundColor Red
        Write-Host "      下载地址: https://www.python.org/downloads/" -ForegroundColor Yellow
        exit 1
    }
    $PythonExe = $SysPython.Source
    $PyVerOutput = & $PythonExe --version 2>&1
    Write-Host "  [√] Python 环境 (系统全局): $PyVerOutput ($PythonExe)" -ForegroundColor Green
}

# 检查 Python 版本是否 >= 3.10 且安装了 Django
$DjangoCheck = & $PythonExe -c "import sys; assert sys.version_info >= (3, 10), 'LOW_VER'; import django; print(django.__version__)" 2>&1
if ($LASTEXITCODE -ne 0) {
    if ("$DjangoCheck" -match "LOW_VER") {
        Write-Host ""
        Write-Host "  [X] 环境版本过低: 当前 Python 版本低于 3.10，Django 6.1 需要 Python 3.10+！" -ForegroundColor Red
        exit 1
    }
    Write-Host "  [!] 未检测到 Django 依赖，正在尝试自动安装 requirements.txt..." -ForegroundColor Yellow
    & $PythonExe -m pip install -r (Join-Path $ProjectRoot "takeout\requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "  [X] 环境缺失: Python 缺少 Django 依赖且自动安装失败！" -ForegroundColor Red
        Write-Host "      请手动执行: pip install -r takeout\requirements.txt" -ForegroundColor Yellow
        exit 1
    }
    $DjangoCheck = & $PythonExe -c "import django; print(django.__version__)" 2>&1
}
Write-Host "  [√] Django 框架依赖就绪: Django $DjangoCheck" -ForegroundColor Green

# 1.2 检查 Node.js 与 npm
$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
if ($null -eq $NodeCmd) {
    Write-Host ""
    Write-Host "  [X] 环境缺失: 当前电脑未检测到 Node.js 环境！" -ForegroundColor Red
    Write-Host "      请先安装 Node.js 18 或更高版本（推荐 v20 / v22 LTS）。" -ForegroundColor Red
    Write-Host "      下载地址: https://nodejs.org/" -ForegroundColor Yellow
    exit 1
}
$NodeVer = & node -v 2>&1
Write-Host "  [√] Node.js 环境正常: $NodeVer" -ForegroundColor Green

$NpmCmd = Get-Command npm -ErrorAction SilentlyContinue
if ($null -eq $NpmCmd) {
    Write-Host ""
    Write-Host "  [X] 环境缺失: 当前电脑未检测到 npm 包管理器！" -ForegroundColor Red
    Write-Host "      请重新安装完整版 Node.js（自带 npm）。" -ForegroundColor Red
    exit 1
}
$NpmVer = & npm -v 2>&1
Write-Host "  [√] npm 包管理器正常: v$NpmVer" -ForegroundColor Green

# 1.3 检查前端构建产物（缺失或源码较 dist 更新时自动重新构建）
$CustDist = Join-Path $ProjectRoot "web\apps\customer\dist\index.html"
$MerchDist = Join-Path $ProjectRoot "web\apps\merchant\dist\index.html"
$RiderDist = Join-Path $ProjectRoot "web\apps\rider\dist\index.html"

$DistMissing = -not ((Test-Path $CustDist) -and (Test-Path $MerchDist) -and (Test-Path $RiderDist))
$DistStale = $false
if (-not $DistMissing) {
    $OldestDistTime = @(
        (Get-Item $CustDist).LastWriteTime,
        (Get-Item $MerchDist).LastWriteTime,
        (Get-Item $RiderDist).LastWriteTime
    ) | Sort-Object | Select-Object -First 1
    $SrcFiles = Get-ChildItem -Path (Join-Path $ProjectRoot "web\apps"), (Join-Path $ProjectRoot "web\packages") -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch '\\dist\\|\\node_modules\\' }
    $NewerSrc = $SrcFiles | Where-Object { $_.LastWriteTime -gt $OldestDistTime } | Select-Object -First 1
    if ($null -ne $NewerSrc) {
        $DistStale = $true
    }
}

if ($DistMissing -or $DistStale) {
    if ($DistMissing) {
        Write-Host "  [!] 检测到前端三端构建产物未就绪，正在自动构建前端..." -ForegroundColor Yellow
    } else {
        Write-Host "  [!] 检测到前端源码已更新，正在自动重新构建前端..." -ForegroundColor Yellow
    }
    Push-Location (Join-Path $ProjectRoot "web")
    if (-not (Test-Path "node_modules")) {
        Write-Host "      正在执行 npm install 安装前端依赖..." -ForegroundColor Yellow
        & npm install
        if ($LASTEXITCODE -ne 0) {
            Pop-Location
            Write-Host "  [X] 前端依赖安装失败 (npm install)！" -ForegroundColor Red
            exit 1
        }
    }
    & npm run build
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Write-Host "  [X] 前端构建失败 (npm run build)！" -ForegroundColor Red
        exit 1
    }
    Pop-Location
    Write-Host "  [√] 前端三端构建产物 (顾客端/商户端/骑手端) 自动构建完成" -ForegroundColor Green
} else {
    Write-Host "  [√] 前端三端静态构建产物已是最新" -ForegroundColor Green
}
Write-Host ""

# ----------------------------------------------------------------------
# [2/5] 自动导入与校验数据库
# ----------------------------------------------------------------------
Write-Host ">>> [2/5] 正在检查并初始化数据库..." -ForegroundColor Yellow

$DbFile = Join-Path $ProjectRoot "takeout\db.sqlite3"
$SnapshotScript = Join-Path $ProjectRoot "thesis-docs\db\import_snapshot.py"
$NeedImport = $false

if (-not (Test-Path $DbFile)) {
    Write-Host "  [!] 未检测到数据库文件 takeout\db.sqlite3，准备自动导入演示数据库..." -ForegroundColor Yellow
    $NeedImport = $true
} else {
    # 检查数据库中是否有商户数据
    $DbCheck = & $PythonExe -c "import os, sys, django; sys.path.insert(0, 'takeout'); os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; django.setup(); from merchant.models import MerchantInfo; print(MerchantInfo.objects.count())" 2>$null
    if ($LASTEXITCODE -ne 0 -or [int]($DbCheck | Select-Object -Last 1) -eq 0) {
        Write-Host "  [!] 检测到现有数据库为空或未初始化，准备重新导入完整快照..." -ForegroundColor Yellow
        if (Test-Path $DbFile) { Remove-Item $DbFile -Force }
        $NeedImport = $true
    }
}

if ($NeedImport) {
    & $PythonExe $SnapshotScript
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  [X] 数据库快照导入失败！" -ForegroundColor Red
        exit 1
    }
    Push-Location (Join-Path $ProjectRoot "takeout")
    & $PythonExe manage.py migrate --noinput | Out-Null
    & $PythonExe manage.py seed_shops | Out-Null
    Pop-Location
    Write-Host "  [√] 已成功从完整快照导入数据库并同步最新迁移！" -ForegroundColor Green
} else {
    Push-Location (Join-Path $ProjectRoot "takeout")
    & $PythonExe manage.py migrate --noinput | Out-Null
    Pop-Location
}

$DbSummary = & $PythonExe -c "import os, sys, django; sys.path.insert(0, 'takeout'); os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; django.setup(); from merchant.models import MerchantInfo; from product.models import ProductInfo; from order.models import OrderInfo; print(f'{MerchantInfo.objects.count()} 家商户 / {ProductInfo.objects.count()} 道菜品 / {OrderInfo.objects.count()} 笔历史订单')" 2>&1
Write-Host "  [√] 数据库状态正常: $DbSummary" -ForegroundColor Green

Push-Location (Join-Path $ProjectRoot "takeout")
& $PythonExe manage.py check --fail-level WARNING | Out-Null
$SysCheckCode = $LASTEXITCODE
Pop-Location
if ($SysCheckCode -ne 0) {
    Write-Host "  [X] Django 系统配置自检未通过，请运行 manage.py check 排查！" -ForegroundColor Red
    exit 1
}
Write-Host "  [√] Django 系统自检通过 (manage.py check: 0 问题)" -ForegroundColor Green
Write-Host ""

# ----------------------------------------------------------------------
# [3/5] 在桌面生成《使用文档与各端账户密码》
# ----------------------------------------------------------------------
Write-Host ">>> [3/5] 正在桌面生成系统使用文档与账户密码清单..." -ForegroundColor Yellow

$DesktopDir = [Environment]::GetFolderPath('Desktop')
if (-not $DesktopDir -or -not (Test-Path $DesktopDir)) {
    $DesktopDir = Join-Path $env:USERPROFILE "Desktop"
}
$DesktopDocPath = Join-Path $DesktopDir "LuckTakeOut外卖平台-使用文档与账号密码.txt"

$DocContent = @"
========================================================================
          LuckTakeOut 外卖平台 - 系统使用文档与测试账号密码清单
========================================================================
生成时间: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")
项目目录: $ProjectRoot

一、四端访问地址（启动服务后在浏览器打开）
------------------------------------------------------------------------
1. 顾客端 (H5 点餐/AI助手):  http://127.0.0.1:8091/
2. 商户端 (商家管理工作台):  http://127.0.0.1:8091/merchant/
3. 骑手端 (骑手抢单与配送):  http://127.0.0.1:8091/rider/
4. 运营端 (平台管理后台):    http://127.0.0.1:8091/admin/

* 快捷提示：四个端的登录页面均提供【一键填入演示账号】按钮，点击即可免输入快速登录！


二、四端登录账号与密码大全
------------------------------------------------------------------------
【1. 顾客端账号】
  - 推荐演示手机号: 13700000001
  - 登录验证码:     123456
  - 说明: 该账号已预置历史订单与收货地址，适合演示「猜你想吃」「再来一单」与 AI 对话点餐。
          也可输入任意 11 位大陆手机号 + 验证码 123456 自动注册新顾客账号。

【2. 商户端账号】（共 11 家多品类演示商户，统一密码: merchant123）
  - 主推演示店铺:
    账号: merchant1   | 密码: merchant123 | 店铺: 川香小馆   (炒菜 · 营业 06:00-23:59)
  - 其余 10 家多品类店铺:
    账号: merchant2   | 密码: merchant123 | 店铺: 快乐奶茶   (奶茶饮品 · 营业 06:00-23:30)
    账号: coffee1     | 密码: merchant123 | 店铺: 晨光咖啡   (咖啡烘焙 · 营业 06:00-23:00)
    账号: noodle1     | 密码: merchant123 | 店铺: 面面俱到   (面食     · 营业 06:00-23:00)
    账号: fastfood1   | 密码: merchant123 | 店铺: 快意小厨   (快餐便当 · 营业 06:00-23:30)
    账号: sushi1      | 密码: merchant123 | 店铺: 江户寿司   (寿司日料 · 营业 08:00-23:00)
    账号: dessert1    | 密码: merchant123 | 店铺: 甜心甜品屋 (甜品烘焙 · 营业 08:00-23:00)
    账号: bbq1        | 密码: merchant123 | 店铺: 老王烧烤   (烧烤炸串 · 营业 08:00-23:59)
    账号: fruit1      | 密码: merchant123 | 店铺: 鲜果多多   (水果生鲜 · 营业 07:00-23:00)
    账号: breakfast1  | 密码: merchant123 | 店铺: 晨光早点铺 (早餐粥点 · 营业 05:30-22:00)
    账号: supper1     | 密码: merchant123 | 店铺: 深夜食堂   (夜宵小吃 · 营业 20:00-02:00 跨天，日间显示休息中)

【3. 骑手端账号】
  - 骑手账号: rider1
  - 登录密码: rider123
  - 骑手姓名: 骑手小李

【4. 平台运营端账号 (Django Admin)】
  - 管理员账号: platform
  - 管理员密码: platform123
  - 功能说明:   可审核新注册商户入驻申请、管理用户与骑手、查看 OperationLog 中的 AI 工具调用审计日志。


三、答辩与实机演示黄金流程（3 分钟全闭环）
------------------------------------------------------------------------
步骤 1 [顾客端 AI 点餐]:
       打开 http://127.0.0.1:8091/ 登录顾客端 -> 点击顶部搜索栏右侧「✦ AI 选餐」（或右下角 AI 悬浮球）
       -> 输入：「我想吃川香小馆的水煮肉片，不要香菜」
       -> AI 自动核对数据库价格与库存，生成「点餐草稿卡片」（水煮肉片 ¥28.00，备注：不要香菜）
       -> 点击卡片上的【确认并支付】（自动完成行锁扣减库存与模拟支付）。

步骤 2 [商户端新单通知与接单]:
       打开 http://127.0.0.1:8091/merchant/ 登录 merchant1 (密码 merchant123)
       -> 顶栏铃铛收到新订单通知角标 -> 进入「订单管理」点击【接单】（状态变为：待接单/待骑手取货）。

步骤 3 [骑手端抢单与送达]:
       打开 http://127.0.0.1:8091/rider/ 登录 rider1 (密码 rider123)
       -> 在「待抢单」列表点击【抢单】（状态变为：配送中）
       -> 进入任务详情点击【确认送达】（状态变为：已完成）。

步骤 4 [顾客评价 / 退款闭环]:
       回到顾客端「订单」页 -> 对已完成订单提交五星评价；
       （或对「已支付/待接单」订单点击【申请退款】 -> 在商户端「订单管理-退款审核」中点击同意退款）。

步骤 5 [数据看板与运营审计]:
       在商户端「数据看板」查看 ECharts 实时营业额趋势与热销菜品；
       打开 http://127.0.0.1:8091/admin/ 登录 platform (密码 platform123) -> 在「运营总览」查看平台成交额、商户审核与「AI 操作审计日志」（actor_role='ai'）。


四、AI 点餐助手常用测试话术（支持在线大模型与离线内置 Mock 双模式）
------------------------------------------------------------------------
- 对话点餐: 「我想吃川香小馆的水煮肉片2份，不要香菜」「来两杯晨光咖啡的拿铁」
- 智能推荐: 「今天吃什么好？给我推荐几个」「随便来点」
- 一键复购: 「再来一单」「还是老样子」
- 查单进度: 「我的订单到哪了」
- 订单催单: 「怎么还没送到，帮我催一下」
- 订单评价: 「给最近一单五星好评」
- 申请退款: 「不想要了，申请退款」
========================================================================
"@

[System.IO.File]::WriteAllText($DesktopDocPath, $DocContent, [System.Text.Encoding]::UTF8)
Write-Host "  [√] 已在桌面生成使用文档: $DesktopDocPath" -ForegroundColor Green
Write-Host ""

# ----------------------------------------------------------------------
# [4/5] 配置 AI 模式并启动服务自检验证
# ----------------------------------------------------------------------
Write-Host ">>> [4/5] 正在配置 AI 引擎并启动服务验证..." -ForegroundColor Yellow

$KeyFile = Join-Path $ProjectRoot "takeout\llm_key.txt"
if (-not $env:LLM_API_KEY -and (Test-Path $KeyFile)) {
    $RawKey = (Get-Content $KeyFile -Raw).Trim()
    if ($RawKey) { $env:LLM_API_KEY = $RawKey }
}
if (-not $env:LLM_MODEL) { $env:LLM_MODEL = "deepseek-v4.1-flash" }
if (-not $env:LLM_BASE_URL) { $env:LLM_BASE_URL = "https://rayagent.cloud:2026/v1" }

if ($env:LLM_API_KEY) {
    Write-Host "  [√] AI 点餐助手模式: 在线大模型 ($($env:LLM_MODEL)) + 断网自动 Mock 兜底" -ForegroundColor Green
} else {
    Write-Host "  [√] AI 点餐助手模式: 内置离线规则 Mock 引擎 (无需联网/免 Key 稳定演示)" -ForegroundColor Green
}

if ($CheckOnly) {
    Write-Host ""
    Write-Host ">>> [5/5] CheckOnly 自检模式完成，所有环境、数据库与桌面文档均已就绪！" -ForegroundColor Green
    exit 0
}

# 检查 8091 端口是否已有进程在监听
$PortInUse = Get-NetTCPConnection -LocalPort 8091 -State Listen -ErrorAction SilentlyContinue
$ServerProc = $null
if ($null -eq $PortInUse) {
    Write-Host "  [*] 正在后台启动 Django 服务 (端口 8091)..." -ForegroundColor Cyan
    $ServerProc = Start-Process -FilePath $PythonExe -ArgumentList "manage.py runserver 127.0.0.1:8091 --noreload" -WorkingDirectory (Join-Path $ProjectRoot "takeout") -PassThru -NoNewWindow
} else {
    Write-Host "  [*] 检测到端口 8091 已有服务在运行，直接执行连通性验证..." -ForegroundColor Cyan
}

# 等待服务就绪（最多重试 15 次，每次 0.5 秒）
$Ready = $false
for ($i = 0; $i -lt 15; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:8091/api/v1/merchants/nearby" -UseBasicParsing -TimeoutSec 2
        if ($r.StatusCode -eq 200) {
            $Ready = $true
            break
        }
    } catch {}
}

if (-not $Ready) {
    Write-Host "  [X] 服务启动超时或端口 8091 无法访问！" -ForegroundColor Red
    if ($null -ne $ServerProc -and -not $ServerProc.HasExited) {
        Stop-Process -Id $ServerProc.Id -Force -ErrorAction SilentlyContinue
    }
    exit 1
}

Write-Host ""
Write-Host ">>> [5/5] 正在对四端页面与核心 API 进行启动验证..." -ForegroundColor Yellow

$Endpoints = @(
    @{ Name = "顾客端 H5 页面  "; Url = "http://127.0.0.1:8091/" },
    @{ Name = "商户端管理工作台"; Url = "http://127.0.0.1:8091/merchant/" },
    @{ Name = "骑手端配送工作台"; Url = "http://127.0.0.1:8091/rider/" },
    @{ Name = "平台运营管理后台"; Url = "http://127.0.0.1:8091/admin/login/" },
    @{ Name = "运营台食集样式表"; Url = "http://127.0.0.1:8091/static/admin/css/warm_bistro_admin.css" },
    @{ Name = "美食图片静态资源"; Url = "http://127.0.0.1:8091/media/products/sichuan/shuizhu_pork.jpg" },
    @{ Name = "后端商户列表接口"; Url = "http://127.0.0.1:8091/api/v1/merchants/nearby" }
)

$AllPassed = $true
foreach ($ep in $Endpoints) {
    try {
        $resp = Invoke-WebRequest -Uri $ep.Url -UseBasicParsing -TimeoutSec 5
        if ($resp.StatusCode -eq 200) {
            Write-Host ("  [√] {0} ({1}) -> HTTP 200 验证通过" -f $ep.Name, $ep.Url) -ForegroundColor Green
        } else {
            Write-Host ("  [X] {0} ({1}) -> HTTP {2}" -f $ep.Name, $ep.Url, $resp.StatusCode) -ForegroundColor Red
            $AllPassed = $false
        }
    } catch {
        Write-Host ("  [X] {0} ({1}) -> 访问失败: {2}" -f $ep.Name, $ep.Url, $_.Exception.Message) -ForegroundColor Red
        $AllPassed = $false
    }
}

if (-not $AllPassed) {
    Write-Host ""
    Write-Host "  [X] 部分页面或接口未通过启动校验，请查看上方失败项！" -ForegroundColor Red
    if ($null -ne $ServerProc -and -not $ServerProc.HasExited) {
        Stop-Process -Id $ServerProc.Id -Force -ErrorAction SilentlyContinue
    }
    exit 1
}

if ($VerifyAndExit) {
    if ($null -ne $ServerProc -and -not $ServerProc.HasExited) {
        Stop-Process -Id $ServerProc.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host "  [√] VerifyAndExit 模式验证全部通过，已清理测试服务进程。" -ForegroundColor Green
    exit 0
}

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  系统启动与全链路自检全部通过！已为您打开默认浏览器。" -ForegroundColor Green
Write-Host "  桌面已生成账号密码文档: LuckTakeOut外卖平台-使用文档与账号密码.txt" -ForegroundColor Green
Write-Host "----------------------------------------------------------------------" -ForegroundColor Cyan
Write-Host "  [顾客端] http://127.0.0.1:8091/           (13700000001 / 123456)"
Write-Host "  [商户端] http://127.0.0.1:8091/merchant/  (merchant1   / merchant123)"
Write-Host "  [骑手端] http://127.0.0.1:8091/rider/     (rider1      / rider123)"
Write-Host "  [运营端] http://127.0.0.1:8091/admin/     (platform    / platform123)"
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "服务正在运行中，关闭本窗口或按 Ctrl+C 即可停止服务..." -ForegroundColor Yellow
Write-Host ""

Start-Process "http://127.0.0.1:8091/"

if ($null -ne $ServerProc) {
    try {
        Wait-Process -Id $ServerProc.Id
    } finally {
        if (-not $ServerProc.HasExited) {
            Stop-Process -Id $ServerProc.Id -Force -ErrorAction SilentlyContinue
        }
    }
} else {
    Write-Host "（当前复用已运行的 8091 端口服务，按任意键退出本窗口）"
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
}
