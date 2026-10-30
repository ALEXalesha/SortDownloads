# Сборка выпуска: exe (PyInstaller), установщик (Inno Setup) и portable-архив.
#
#   pwsh -File tools\build.ps1            # из корня репозитория
#   pwsh -File tools\build.ps1 -Out D:\x  # ещё и копия готового в папку D:\x
#
# Версия берётся из installer.iss (AppVersion) - единственное место, где она
# прописана. Portable собирается из файлов репозитория поимённо, а не из dist\
# целиком: там могли остаться рабочие файлы (config.json, overrides.json,
# deepseek_key.txt), которые раздавать нельзя. После сборки архив проверяется на
# лишнее. Запускать из Bash можно: zip пишет Compress-Archive, а не GNU tar.
param(
    [string]$Out = ""
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$iss = Get-Content -Raw -Encoding UTF8 "installer.iss"
if ($iss -notmatch "(?m)^AppVersion=([0-9.]+)") { throw "В installer.iss нет AppVersion" }
$version = $Matches[1]
Write-Host "Версия $version"

# 1. exe
python -m PyInstaller --noconfirm "Сортировщик.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller упал" }
$exe = Join-Path $root "dist\Сортировщик.exe"
if (-not (Test-Path $exe)) { throw "Нет $exe" }

# 2. установщик
$iscc = Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $iscc)) { $iscc = "C:\Users\$env:USERNAME\AppData\Local\Programs\Inno Setup 6\ISCC.exe" }
if (-not (Test-Path $iscc)) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
if (-not (Test-Path $iscc)) { throw "Не найден ISCC.exe (Inno Setup 6)" }
& $iscc /Q "installer.iss"
if ($LASTEXITCODE -ne 0) { throw "ISCC упал" }
$setup = Join-Path $root "release\SortProgramm-$version-setup.exe"
if (-not (Test-Path $setup)) { throw "Нет $setup" }

# 3. portable: ровно пять файлов
# Новая папка на каждую сборку: чистить старую не нужно (удалять - только в Корзину).
$stage = Join-Path $root ("build\portable-$version-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Force $stage | Out-Null
Copy-Item $exe, "rules.json", "icon.ico", "tools\portable\create_shortcut.bat", "tools\portable\create_shortcut.ps1" $stage
$zip = Join-Path $root "release\SortProgramm-$version-portable.zip"
Compress-Archive -Force -Path (Join-Path $stage "*") -DestinationPath $zip
Add-Type -AssemblyName System.IO.Compression.FileSystem
$z = [IO.Compression.ZipFile]::OpenRead($zip)
$names = $z.Entries | ForEach-Object { $_.FullName }
$z.Dispose()
$expected = @("Сортировщик.exe", "rules.json", "icon.ico", "create_shortcut.bat", "create_shortcut.ps1")
$extra = $names | Where-Object { $_ -notin $expected }
if ($extra) { throw "Лишнее в архиве: $($extra -join ', ')" }
Write-Host "Готово: $setup"
Write-Host "Готово: $zip"

if ($Out) {
    New-Item -ItemType Directory -Force $Out | Out-Null
    Copy-Item $setup, $zip $Out
    Write-Host "Копия в $Out"
}
