$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("微信字符宽度校准")
$lines.Add("把下面每一档复制到微信输入框，看哪一档开始自动折行。")
$lines.Add("记下“刚好不折行”的那一档数字，回到窗口输入。")

foreach ($n in 20, 24, 28, 32, 36, 40, 44, 48, 56) {
    $lines.Add("")
    $lines.Add("$n 列")
    $lines.Add("M" * $n)
}

$file = "$base\微信宽度校准.txt"
[IO.File]::WriteAllText($file, ($lines -join "`r`n"), (New-Object System.Text.UTF8Encoding($true)))
Start-Process notepad.exe $file

Write-Host "已经打开校准文本。"
$n = Read-Host "粘贴到微信后，哪一档刚好不折行？输入数字（如 36）"
if ($n -match '^\d+$') {
    [IO.File]::WriteAllText("$base\微信列数.txt", $n, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "已保存：微信一行 $n 列。之后手机模式会默认用这个数。" -ForegroundColor Green
} else {
    Write-Host "没有保存，输入的不是数字。" -ForegroundColor Yellow
}
Read-Host "回车关闭"
