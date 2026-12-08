param([string]$Path)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$base = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not $Path) {
    $Path = Read-Host "把图片拖进来，或输入图片完整路径"
}
$Path = $Path.Trim().Trim('"')
if (-not (Test-Path -LiteralPath $Path)) {
    Write-Host "找不到图片：$Path" -ForegroundColor Red
    Read-Host "回车退出"
    exit 1
}

$default = "36"
if (Test-Path -LiteralPath "$base\微信列数.txt") {
    $saved = (Get-Content -LiteralPath "$base\微信列数.txt" -Raw).Trim()
    if ($saved -match '^\d+$') { $default = $saved }
}
Write-Host "手机微信模式：自动裁到脸，用盲文点阵画五官。"
Write-Host "不知道能放多少列，先运行「校准微信宽度.bat」。"
$cols = Read-Host "微信一行能放多少列？（直接回车 = $default）"
if (-not $cols) { $cols = $default }
if ($cols -notmatch '^\d+$') { $cols = $default }

& python "$base\phone_mode.py" $Path --columns $cols
Read-Host "完成，回车关闭"
