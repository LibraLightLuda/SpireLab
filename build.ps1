$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$alpha='vendor/alpha/game-v0.111.0'
$eng="$alpha/engine/Sts2Headless"
$source=Get-Content "$eng/Engine/RunSession.cs" -Raw -Encoding UTF8
$source=$source.Replace('    RunSession() =>','    internal RunSession(bool readOnly) { _selectorScope = null!; _shopInitialized = true; }'+[Environment]::NewLine+'    RunSession() =>')
$source=$source -replace '(?m)^    ((?:static )?Decision\?? (?:Combat|Map|Shop|Event|Rest|CrystalSphere)Decision\()', '    internal $1'
$source=$source -replace '(?m)^    (static void AddPotion(?:Actions|Discards)\()', '    internal $1'
Set-Content mod/Session.cs $source -Encoding UTF8
dotnet build mod -c Release "-p:Sts2GameDir=$pwd/runtime" -p:DebugType=None -p:DebugSymbols=false "-p:PathMap=$pwd=/_/SpireLab"
if($LASTEXITCODE){throw 'Mod build failed'}
New-Item -ItemType Directory -Force package/SpireLab |Out-Null
Copy-Item mod/bin/Release/net9.0/SpireLab.dll,mod/SpireLab.json,"$alpha/engine/catalog/vocab.txt",vendor/alpha/LICENSE,vendor/alpha/NOTICE.md package/SpireLab


