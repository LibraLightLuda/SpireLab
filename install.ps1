param([string]$Game,[switch]$Setup,[switch]$Cpu,[switch]$Remove)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$env:PYTHONUTF8="1"
if (!$Game) {
 $steam=(Get-ItemProperty HKCU:\Software\Valve\Steam).SteamPath
 $libraries=@($steam)
 foreach ($line in Get-Content -LiteralPath "$steam/steamapps/libraryfolders.vdf") {
  if ($line -match '"path"\s+"([^"]+)"') {
   $libraries+=$Matches[1].Replace('\\','\')
  }
 }
 foreach ($library in $libraries) {
  $candidate=Join-Path $library 'steamapps/common/Slay the Spire 2'
  if (Test-Path -LiteralPath "$candidate/release_info.json") {
   $Game=$candidate
   break
  }
 }
}
if (!$Game -or !(Test-Path -LiteralPath "$Game/release_info.json")) {
 throw 'Slay the Spire 2 was not found. Specify the Steam installation folder with -Game.'
}
$dst=Join-Path $Game 'mods/SpireLab'
if($Remove){
 if(Test-Path "$dst/.lab-install"){
  $backup=Join-Path $PSScriptRoot ('disabled-'+[guid]::NewGuid().ToString())
  Move-Item -LiteralPath $dst -Destination $backup
  Write-Host "Disabled. Saved to $backup"
 }
 exit
}
$data=Join-Path $Game 'data_sts2_windows_x86_64'
if((Get-FileHash "$data/sts2.dll").Hash -ne '3fb1fa1bf0249087b706a5d0f062a60579e2f5b08df4ee477ddd6f2607f654d5'){throw 'Only Steam Windows v0.111.1 cc1f9462 is supported.'}
function Confirm-Step {if($LASTEXITCODE){throw "Command failed ($LASTEXITCODE)"}}
if($Setup){
 if(!(Test-Path .venv/Scripts/python.exe)){python -m venv .venv;Confirm-Step}
 $py="$pwd/.venv/Scripts/python.exe"
 $wheel=if($Cpu){'cpu'}else{'cu128'}
 & $py -m pip install torch==2.10.0 --index-url "https://download.pytorch.org/whl/$wheel";Confirm-Step
 & $py -m pip install numpy psutil;Confirm-Step
 if(!(Test-Path dn/dotnet.exe)){
  $rel=(Invoke-RestMethod https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/9.0/releases.json).releases[0].runtime.files | Where-Object {$_.rid -eq 'win-x64' -and $_.url.EndsWith('.zip')}
  curl.exe --retry 3 -sSfL $rel.url -o dotnet.zip;Confirm-Step
  if ((Get-FileHash dotnet.zip -Algorithm SHA512).Hash -ne $rel.hash){throw "Invalid runtime"}
  Expand-Archive dotnet.zip dn -Force
 }
 $pin='51b6ccba61d181740a040be0d76874a8f72ad544'
 if(!(Test-Path vendor/alpha/LICENSE)){
  git clone --no-checkout https://github.com/hmty-CHEN/AlphaDefect-Public vendor/alpha;Confirm-Step
  git -C vendor/alpha checkout $pin -- game-v0.111.0/engine game-v0.111.0/python python engine/catalog engine/game_version.txt tools/extract_pck.py LICENSE NOTICE.md;Confirm-Step
  if(git -C vendor/alpha ls-tree --name-only $pin engine/card_stats){git -C vendor/alpha checkout $pin -- engine/card_stats;Confirm-Step}
 }
 New-Item -ItemType Directory -Force runtime,models|Out-Null
 Copy-Item "$data/*.dll", "$Game/release_info.json" runtime
 & $py -X utf8 -I vendor/alpha/tools/extract_pck.py "$Game/SlayTheSpire2.pck" runtime/res localization/eng/ localization/zhs/ localization/kor/ localization/completion.json;Confirm-Step
 dotnet build vendor/alpha/game-v0.111.0/engine/Sts2Headless -c Release "-p:Sts2GameDir=$pwd/runtime" -p:Sts2GameVersion=v0.111.1 -p:DebugType=None -p:DebugSymbols=false "-p:PathMap=$pwd=/_/SpireLab";Confirm-Step
 & ./build.ps1
 & $py fetch.py;Confirm-Step
}
if(!(Test-Path package/SpireLab/SpireLab.dll)){throw 'Run Setup.cmd first.'}
if((Test-Path $dst) -and !(Test-Path "$dst/.lab-install")){throw "Existing mod folder $dst"}
if(Get-Process SlayTheSpire2 -ErrorAction SilentlyContinue){throw 'Close game before installing.'}
New-Item -ItemType Directory -Force -Path $dst|Out-Null
Set-Content -LiteralPath "$dst/.lab-install" -Value $PSScriptRoot -Encoding UTF8
Copy-Item -Path package/SpireLab/* -Destination $dst -Force
Copy-Item -Path vendor/alpha/game-v0.111.0/engine/catalog/vocab.txt,vendor/alpha/LICENSE,vendor/alpha/NOTICE.md -Destination $dst -Force
Write-Host "Installed $dst"

