$ErrorActionPreference = "Stop"

# 自动请求管理员权限（注册 SYSTEM 级别开机启动任务必须使用管理员权限）
$IsAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $IsAdmin) {
    Write-Host "正在请求管理员权限以注册开机自启服务（请在弹窗中点“是”）..." -ForegroundColor Yellow
    $Proc = Start-Process powershell.exe -Verb RunAs -PassThru -Wait -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`""
    )
    exit $Proc.ExitCode
}

$TaskName = "HIT_Net_Guard"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PyScript = Join-Path $ScriptDir "hit_net_guard.py"

# 解析真实的 pythonw.exe 路径（必须避开 Microsoft\WindowsApps 别名，否则 SYSTEM 账户无法执行）
$Pythonw = $null
try {
    $Resolved = (& python -c "import sys, pathlib; p = pathlib.Path(sys.executable).with_name('pythonw.exe'); print(p if p.exists() else '')" 2>$null).Trim()
    if ($Resolved -and (Test-Path $Resolved) -and ($Resolved -notmatch "WindowsApps")) {
        $Pythonw = $Resolved
    }
} catch {}

if (-not $Pythonw) {
    $Candidates = @(
        (Join-Path $env:LOCALAPPDATA "Python\pythoncore-3.15-64\pythonw.exe"),
        (Join-Path $env:LOCALAPPDATA "Python\bin\pythonw.exe")
    )
    foreach ($c in $Candidates) {
        if (Test-Path $c) { $Pythonw = $c; break }
    }
}
if (-not $Pythonw) {
    Write-Host "错误：未找到可供系统账户执行的 pythonw.exe，请确认已安装 Python 3。" -ForegroundColor Red
    Read-Host "按回车键退出"
    exit 1
}

Write-Host "使用解释器: $Pythonw"
Write-Host "守护脚本  : $PyScript"

$Action = New-ScheduledTaskAction -Execute $Pythonw -Argument "`"$PyScript`"" -WorkingDirectory $ScriptDir

# 触发器 1：系统开机后延迟 20 秒自动执行（无需输入 Windows 密码进入桌面，在锁屏界面即自动连 Wi-Fi 并认证）
$TriggerBoot = New-ScheduledTaskTrigger -AtStartup
$TriggerBoot.Delay = "PT20S"

# 触发器 2：每 5 分钟后台永久巡检（无论是否登录桌面，全天候防校园网掉线）
$TriggerRepeat = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 2)

# 以 NT AUTHORITY\SYSTEM 身份运行：支持开机未登录前运行 + 静默无黑框 + 有权操作 Wi-Fi
$Principal = New-ScheduledTaskPrincipal -UserId "NT AUTHORITY\SYSTEM" -LogonType ServiceAccount -RunLevel Highest

Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger @($TriggerBoot, $TriggerRepeat) `
    -Settings $Settings `
    -Principal $Principal `
    -Description "哈工大校园网开机自动联网 + 每5分钟断网重连认证守护（SYSTEM 级锁屏前生效，无弹窗）" | Out-Null

Write-Host ""
Write-Host "========================================================" -ForegroundColor Green
Write-Host "  安装成功！开机自动联网与后台守护 [$TaskName] 已生效" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green
Write-Host "  1. 重启/开机后约 20 秒自动连 HIT-WLAN 并完成校园网认证"
Write-Host "     （即使停留在 Windows 锁屏密码界面也会自动联网，UU远程可直接连入）"
Write-Host "  2. 每 5 分钟后台静默巡检一次，掉线自动重连（无黑框弹窗）"
Write-Host "  3. 日志文件：$(Join-Path $ScriptDir 'hit_net_guard.log')"
Write-Host ""
Read-Host "按回车键关闭窗口"
