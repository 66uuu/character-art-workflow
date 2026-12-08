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

$width = Read-Host "输出宽度：60=手机 / 80=大屏 / 100=电脑 / 200=最像（直接回车=100）"
if (-not $width) { $width = "100" }
if ($width -notmatch '^\d+$') { $width = "100" }

Write-Host "模式：1=字母符号最像（推荐）  2=盲文点阵  3=标点线条"
$mode = Read-Host "选择模式（直接回车=1）"
if (-not $mode) { $mode = "1" }
$modeMap = @{ "1" = "shape"; "2" = "braille"; "3" = "punctuation" }
$m = $modeMap[$mode]
if (-not $m) { $m = "shape" }

& python "$base\convert.py" $Path --width $width --mode $m
Read-Host "完成，回车关闭"
