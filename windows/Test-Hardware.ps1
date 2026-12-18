# Windows PowerShell 5.1. Synthetic GPU workload only; no capture or media.
param([ValidateRange(1,100)][int]$Iterations=10,[ValidateRange(10,600)][int]$TimeoutSeconds=120)
$ErrorActionPreference='Stop'
$exe=Join-Path $PSScriptRoot 'GPU-Check.exe'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'GPU-Check.exe ausente. Extraia o pacote Windows completo.' }
$root=Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) ('REWIND\Diagnostics\'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($root)
$rows=@()
try {
 Get-CimInstance Win32_VideoController | Select-Object -Property @('Name','DriverVersion','Status') | ConvertTo-Json | Set-Content (Join-Path $root 'adapters.json') -Encoding UTF8
 for ($i=1;$i -le $Iterations;$i++) {
  $info=New-Object Diagnostics.ProcessStartInfo
  $info.FileName=$exe; $info.WorkingDirectory=$root; $info.UseShellExecute=$false
  # File-backed asynchronous redirection avoids pipe deadlocks.
  $p=Start-Process -FilePath $info.FileName -WorkingDirectory $root -PassThru -RedirectStandardOutput (Join-Path $root "$i.stdout.txt") -RedirectStandardError (Join-Path $root "$i.stderr.txt")
  $finished=$p.WaitForExit($TimeoutSeconds*1000)
  if (!$finished) { $p.Kill(); $p.WaitForExit() }
  $code=$p.ExitCode
  $rows+= [pscustomobject]@{Iteration=$i;ExitCode=$code;TimedOut=(!$finished)}
  $p.Dispose()
  if (!$finished -or $code -ne 0) { break }
 }
} finally {
 $rows | ConvertTo-Json | Set-Content (Join-Path $root 'runs.json') -Encoding UTF8
 Write-Host "Relatorios: $root"
}
if ($rows.Count -ne $Iterations -or @($rows | Where-Object { $_.TimedOut -or $_.ExitCode -ne 0 }).Count) { exit 1 }
Write-Host 'Carga sintetica concluida. Confira o adaptador nos logs: software/CPU nao comprova aceleracao por hardware. Nao homologa captura, encoder ou uso ao vivo.'
