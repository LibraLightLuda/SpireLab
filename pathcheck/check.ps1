$ErrorActionPreference='Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    dotnet build pathcheck -c Release --nologo -v:q
    if($LASTEXITCODE){throw 'build'}
    & ./dn/dotnet.exe pathcheck/bin/Release/net9.0/Probe.dll map
    if($LASTEXITCODE){throw 'map screen priority'}
    foreach($mode in 'event','energy'){
     & ./dn/dotnet.exe pathcheck/bin/Release/net9.0/Probe.dll $mode
     if($LASTEXITCODE){throw $mode}
    }
    foreach($size in 1,2,3,4){
     & ./dn/dotnet.exe pathcheck/bin/Release/net9.0/Probe.dll coop $size
     if($LASTEXITCODE){throw "party size $size"}
    }
    foreach($case in 'solo','disabled','other','first','failed','unknown','duplicate','wrong','early','runtime'){
     & ./dn/dotnet.exe pathcheck/bin/Release/net9.0/Probe.dll $case
     if($LASTEXITCODE){throw $case}
    }
} finally { Pop-Location }
