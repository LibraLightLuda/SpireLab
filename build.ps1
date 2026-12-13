$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$alpha='vendor/alpha/game-v0.111.0'
$eng="$alpha/engine/Sts2Headless"
function Set-LocalPlayerSource([string]$text,[string]$original,[string]$replacement) {
 if (-not $text.Contains($original)) { throw "Unsupported observation source: $original" }
 return $text.Replace($original,$replacement)
}
# Compile the adapter against private copies. The training engine uses its stock sources.
$generated='mod/obj/LocalView'
New-Item -ItemType Directory -Force $generated | Out-Null
foreach ($file in 'Observation.cs','Obs/Creatures.cs','Obs/Events.cs','Obs/Candidates.cs') {
 $code=Get-Content "$eng/Engine/$file" -Raw -Encoding UTF8
 if ($file -eq 'Observation.cs') {
  $code=Set-LocalPlayerSource $code 'var me = s.Players[0];' 'var me = RunSession.Me;'
  $code=Set-LocalPlayerSource $code 'int slot = 0;' ''
  $code=Set-LocalPlayerSource $code 'foreach (var c in cs.Creatures) AddCreature(c, slot++, cs);' 'AddVisibleCreatures(cs, me);'
  $code=Set-LocalPlayerSource $code 'case Creature c: AddCreature(c, -1, c.CombatState!); break;' 'case Creature c: AddTarget(c); break;'
 } elseif ($file -eq 'Obs/Candidates.cs') {
  $code=Set-LocalPlayerSource $code 'c8 = pb * PlayCount(pc2, tgt2);' 'c8 = LocalBlock(ch, me, pb * PlayCount(pc2, tgt2));'
  $code=Set-LocalPlayerSource $code 'c8 = (float)pbv.BaseValue;' 'c8 = LocalBlock(ch, me, (float)pbv.BaseValue);'
 } else {
  $code=Set-LocalPlayerSource $code 'RunSession.State.Players[0]' 'RunSession.Me'
 }
 Set-Content "$generated/$(Split-Path $file -Leaf)" $code -Encoding UTF8
}
$source=Get-Content "$eng/Engine/RunSession.cs" -Raw -Encoding UTF8
$source=Set-LocalPlayerSource $source 'static Player Me => State.Players[0];' 'internal static Player Me => SpireLabBridge.LocalPlayer(State) ?? throw new InvalidOperationException("Local player unavailable");'
$source=$source.Replace('    RunSession() =>','    internal RunSession(bool readOnly) { _selectorScope = null!; _shopInitialized = true; }'+[Environment]::NewLine+'    RunSession() =>')
$source=$source -replace '(?m)^    ((?:static )?Decision\?? (?:Combat|Map|Shop|Event|Rest|CrystalSphere)Decision\()', '    internal $1'
$source=$source -replace '(?m)^    (static void AddPotion(?:Actions|Discards)\()', '    internal $1'
Set-Content mod/Session.cs $source -Encoding UTF8
dotnet build mod -c Release "-p:Sts2GameDir=$pwd/runtime" -p:DebugType=None -p:DebugSymbols=false "-p:PathMap=$pwd=/_/SpireLab"
if($LASTEXITCODE){throw 'Mod build failed'}
New-Item -ItemType Directory -Force package/SpireLab |Out-Null
Copy-Item mod/bin/Release/net9.0/SpireLab.dll,mod/SpireLab.json,"$alpha/engine/catalog/vocab.txt",vendor/alpha/LICENSE,vendor/alpha/NOTICE.md package/SpireLab


