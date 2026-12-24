# 公開中の版を入れた PC に新しいインストーラーを上書きして、開けるかと設定が残るかを確かめる（GitHub の Actions 用）
param([Parameter(Mandatory)][string]$NewInstaller, [Parameter(Mandatory)][string]$OutDir)
$ErrorActionPreference = "Stop"
$exe = "$env:LOCALAPPDATA\Programs\ModpackSetup\ModpackSetup.exe"
$data = "$env:LOCALAPPDATA\ModpackSetup"

function Install($file, $name) {
    $p = Start-Process $file -ArgumentList "/SILENT", "/SUPPRESSMSGBOXES", "/LOG=$OutDir\$name.log" -PassThru
    if (-not $p.WaitForExit(240000)) { throw "$name : installer did not finish" }
    if ($p.ExitCode) { throw "$name : installer returned $($p.ExitCode)" }
    Start-Sleep 12   # 入れ終わると自動でアプリが開く
    $app = @(Get-Process ModpackSetup -ErrorAction SilentlyContinue)
    if (-not $app) { throw "$name : the app is not running after the install" }
    "$name : running, window='$(($app | Where-Object MainWindowTitle | Select-Object -First 1).MainWindowTitle)', files=$((Get-ChildItem (Split-Path $exe) -Recurse -File).Count)"
}

New-Item $data, "$env:RUNNER_TEMP\demo\mods" -ItemType Directory -Force | Out-Null
$game = "$env:RUNNER_TEMP\demo".Replace("\", "\\")
Set-Content "$data\settings.json" -Encoding utf8NoBOM -Value @"
{"theme": "dark", "launcher_dir": "", "instances_dir": "", "check_update": false, "installed": [
 {"id": "demo", "name": "前の版で入れた構成", "minecraft": "1.21.1", "loader": "NeoForge 21.1.268",
  "game_dir": "$game", "launcher_dir": "$game", "profile": "demo", "installed_at": "2026-12-22 12:00"}]}
"@
Install "$env:RUNNER_TEMP\old\ModpackSetup-Setup.exe" "old"
Install $NewInstaller "new"   # 前の版が開いたままの状態で上書きする
Get-Process ModpackSetup -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2

$kept = Get-Content "$data\settings.json" -Raw -Encoding utf8 | ConvertFrom-Json
if ($kept.theme -ne "dark" -or $kept.installed[0].name -ne "前の版で入れた構成") { throw "settings were lost" }
"settings kept: theme=$($kept.theme), installed=$($kept.installed.Count)"

$env:MODPACKSETUP_HOME = "$env:RUNNER_TEMP\home"   # 本番の設定は触らずに、写しで全画面を開く
Copy-Item $data $env:MODPACKSETUP_HOME -Recurse
$p = Start-Process $exe -ArgumentList "--selftest", "$OutDir\upgraded.txt" -PassThru
if (-not $p.WaitForExit(180000)) { throw "selftest did not finish" }
$text = Get-Content "$OutDir\upgraded.txt" -Raw -Encoding utf8
"[upgraded] $($p.ExitCode) $text"
if ($p.ExitCode -or -not $text.StartsWith("ok")) { exit 1 }
