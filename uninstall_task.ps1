$ErrorActionPreference = "Stop"

$IsAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $IsAdmin) {
    Write-Host "正在请求管理员权限以卸载开机自启服务（请在弹窗中点“是”）..." -ForegroundColor Yellow
    $Proc = Start-Process powershell.exe -Verb RunAs -PassThru -Wait -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`""
    )
    exit $Proc.ExitCode
}

$TaskName = "HIT_Net_Guard"
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
Write-Host "已成功卸载开机自动联网与后台定时守护任务 [$TaskName]。" -ForegroundColor Green
Write-Host ""
Read-Host "按回车键关闭窗口"
