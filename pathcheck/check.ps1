$ErrorActionPreference='Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    dotnet build pathcheck -c Release --nologo -v:q
    if($LASTEXITCODE){throw 'build'}
    foreach($case in 'solo','disabled','other','first','failed','unknown','duplicate','wrong','early','runtime'){
     & ./dn/dotnet.exe pathcheck/bin/Release/net9.0/Probe.dll $case
     if($LASTEXITCODE){throw $case}
    }
} finally { Pop-Location }
