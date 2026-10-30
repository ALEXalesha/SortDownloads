$dir = $PSScriptRoot
$exe = Join-Path $dir "Сортировщик.exe"
$ico = Join-Path $dir "icon.ico"
$lnk = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Сортировщик загрузок.lnk"
$w = New-Object -ComObject WScript.Shell
$s = $w.CreateShortcut($lnk)
$s.TargetPath = $exe
$s.WorkingDirectory = $dir
$s.IconLocation = $ico
$s.Save()
Write-Host "Ярлык создан: $lnk"
