$ErrorActionPreference='Stop'
$exe=Join-Path $PSScriptRoot 'RWND.exe'
$ff=Join-Path $PSScriptRoot 'ffmpeg.exe'
foreach ($file in @($exe,$ff,(Join-Path $PSScriptRoot 'Amostra.mp4'))) {
 if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Arquivo necessário ausente: $file" }
}
$tokens=$null
$errors=$null
[void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'Console.ps1'),[ref]$tokens,[ref]$errors)
if ($errors.Count) { throw $errors[0].Message }
$dir=Join-Path ([IO.Path]::GetTempPath()) ('REWIND-'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($dir)
$src=Join-Path $dir 'Ângulo & teste.mp4'
try {
 Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Amostra.mp4') -Destination $src
 $line='--montagem-cli 720 6 "{0}" 5500 5 50 "{0}" 5000 5 100' -f $src
 $job=Start-Process -FilePath $exe -ArgumentList $line -Wait -PassThru
 if ($job.ExitCode -ne 0) { throw 'A montagem falhou. Confira o FFmpeg com libx264 e a pasta temporária em NTFS.' }
 $files=@(Get-ChildItem -LiteralPath $dir -Filter '*-REWIND-*.mp4')
 if ($files.Count -ne 1 -or $files[0].Name.EndsWith('.part.mp4')) { throw 'Saída inesperada.' }
 $frames=@(& $ff -v error -threads 1 -i $files[0].FullName -map 0:v:0 -vf scale=16:16 -f framemd5 'pipe:1' | Where-Object { $_ -match '^0,' })
 if ($LASTEXITCODE -ne 0 -or $frames.Count -ne 900) { throw "Falha de decodificação: $($frames.Count)/900" }
 Write-Host 'OK · console analisado e montagem de dois lances decodificada · 900 quadros.'
} finally {
 Remove-Item -LiteralPath $dir -Recurse -Force
}
