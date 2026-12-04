param([string]$Game,[string]$Alias)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $Alias){throw 'Owned player alias already exists'}
New-Item -ItemType Junction -Path ([IO.Path]::GetFullPath($Alias)) -Target ((Resolve-Path -LiteralPath $Game).Path) | Out-Null
