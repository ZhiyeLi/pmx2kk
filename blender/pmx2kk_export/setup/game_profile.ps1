# Shared by setup, converter and native bake; all writes stay in owned copies.
function Get-GameProfile([string]$Game) {
 $kk=Test-Path -LiteralPath (Join-Path $Game 'Koikatu.exe')
 $kks=Test-Path -LiteralPath (Join-Path $Game 'KoikatsuSunshine.exe')
 if($kk -eq $kks){throw 'Expected one KK or KKS installation'}
 if($kks){return @{Kind='KKS';Maker='KoikatsuSunshine';Files=@('KoikatsuSunshine.exe','CharaStudio.exe','UnityPlayer.dll');Directories=@('abdata','KoikatsuSunshine_Data','CharaStudio_Data','MonoBleedingEdge')}}
 return @{Kind='KK';Maker='Koikatu';Files=@('Koikatu.exe','CharaStudio.exe');Directories=@('abdata','Koikatu_Data','CharaStudio_Data')}
}
function Get-GameReferences([string]$Managed) {
 foreach($name in @('mscorlib.dll','System.dll','System.Core.dll','UnityEngine.dll','Assembly-CSharp.dll','Assembly-CSharp-firstpass.dll')){'/reference:'+(Join-Path $Managed $name)}
 Get-ChildItem -LiteralPath $Managed -Filter 'UnityEngine.*Module.dll' | Sort-Object Name | ForEach-Object {'/reference:'+$_.FullName}
}
