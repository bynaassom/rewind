param([Parameter(Mandatory=$true)][string]$EngineDirectory)
$ErrorActionPreference='Stop'
foreach ($name in @('RWND.exe','GPU-Check.exe','rwnd.dll','Amostra.mp4')) {
 if (!(Test-Path -LiteralPath (Join-Path $EngineDirectory $name) -PathType Leaf)) { throw "Ausente: $name" }
}
$dest=Join-Path $PSScriptRoot ('REWIND-Windows-0.6.9-rc1-'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($dest)
Copy-Item -Path (Join-Path $EngineDirectory '*') -Destination $dest -Recurse
foreach ($name in @('Console.cmd','Console.ps1','Test-Hardware.ps1','Test-Montagem.ps1','README.md')) { Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $dest }
Get-ChildItem $dest -File -Recurse | Get-FileHash -Algorithm SHA256 | Select-Object -Property @('Hash','Path') | Export-Csv (Join-Path $dest 'SHA256.csv') -NoTypeInformation
Compress-Archive -LiteralPath $dest -DestinationPath ($dest+'.zip')
Write-Host ($dest+'.zip')
