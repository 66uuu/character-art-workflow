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

Write-Host "排布：1=高保真（推荐，彩色字符+自动裁脸+细节优先） 2=有机重叠 3=曲线流动 4=整齐网格"
$stylePick = Read-Host "选择排布（直接回车=1）"
switch ($stylePick) {
    "2" { $style = "organic" }
    "3" { $style = "flow" }
    "4" { $style = "grid" }
    default { $style = "faithful" }
}

if ($style -eq "faithful") { $defaultWidth = "400" } else { $defaultWidth = "300" }
$width = Read-Host "字符列数：200=快 / 300=推荐 / 400=高保真（直接回车=$defaultWidth）"
if (-not $width) { $width = $defaultWidth }
if ($width -notmatch '^\d+$') { $width = $defaultWidth }

Write-Host "字符集：1=混排（字母+标点+数学+中文，推荐） 2=ASCII 3=数学符号 4=中文 5=自定义文字"
$set = Read-Host "选择字符集（直接回车=1）"
if (-not $set) { $set = "1" }
$text = ""
switch ($set) {
    "2" { $charset = "ascii" }
    "3" { $charset = "math" }
    "4" { $charset = "chinese" }
    "5" { $charset = "custom"; $text = Read-Host "输入自定义字符或文字" }
    default { $charset = "mixed" }
}

$fmt = Read-Host "输出格式：1=JPG（默认） 2=PNG"
if ($fmt -eq "2") { $format = "png" } else { $format = "jpg" }

Write-Host "纸张：1=白底黑字（默认） 2=黑底白字（深色照片推荐）"
$paper = Read-Host "选择纸张（直接回车=1）"

$glyphScale = "0.95"
$gs = Read-Host "少字模式字号，按格宽比例 0.80-0.95（直接回车=0.95）"
if ($gs -match '^0?\.\d+$' -or $gs -match '^1(\.0+)?$') { $glyphScale = $gs }

$pyArgs = @("$base\char_image.py", $Path, "--width", $width, "--charset", $charset, "--format", $format, "--style", $style, "--glyph-scale", $glyphScale)
if ($style -eq "faithful") { $pyArgs += @("--color", "--crop", "face", "--color-darken", "0.50", "--cell", "10") }
if ($charset -eq "custom") { $pyArgs += @("--text", $text) }
if ($paper -eq "2") { $pyArgs += "--invert" } else { $pyArgs += "--ink-shade" }

& python @pyArgs
Read-Host "完成，回车关闭"
