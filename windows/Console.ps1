# Windows PowerShell 5.1, run with -STA. No shell command evaluation.
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @'
public sealed class RewindPlayerHost : System.Windows.Forms.AxHost {
 public RewindPlayerHost() : base("6BF52A52-394A-11d3-B153-00C04F79FAA6") {}
 public object Player() { return GetOcx(); }
}
'@
$ErrorActionPreference = 'Stop'
$script:inputFile = $null
$script:job = $null
function Launch([string]$exe, [string[]]$arguments) {
 if ($script:job -and !$script:job.HasExited) { throw 'Aguarde a tarefa atual.' }
 $path = Join-Path $PSScriptRoot $exe
 if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Executável ausente: $exe" }
 # Windows filenames cannot contain quotes. All arguments here are paths or fixed switches.
 foreach ($arg in $arguments) { if ($arg.Contains('"') -or $arg.EndsWith('\')) { throw 'Argumento inválido.' } }
 $info = New-Object System.Diagnostics.ProcessStartInfo
 $info.FileName = $path
 $info.WorkingDirectory = $PSScriptRoot
 $info.UseShellExecute = $false
 $info.Arguments = (($arguments | ForEach-Object { '"' + $_ + '"' }) -join ' ')
 $script:job = [System.Diagnostics.Process]::Start($info)
 $status.Text = 'Motor em execução. Conclua as mensagens do motor para retornar.'
}
function Action([scriptblock]$block) { try { & $block } catch { $status.Text = $_.Exception.Message } }
$form = New-Object System.Windows.Forms.Form
$form.Text = 'REWIND · Console Windows inicial'
$form.Size = New-Object System.Drawing.Size(1000,720)
$form.MinimumSize = New-Object System.Drawing.Size(760,520)
$bar = New-Object System.Windows.Forms.FlowLayoutPanel
$bar.Dock = 'Top'; $bar.Height = 100
$form.Controls.Add($bar)
$status = New-Object System.Windows.Forms.Label
$status.Dock = 'Bottom'; $status.Height = 54
$status.Text = 'Abra um vídeo para treinar. Prévia local sem áudio. Exportação: últimos 5 s a 50%.'
$form.Controls.Add($status)
$script:player = $null
$form.Add_Shown({
try {
 # Windows Media Player is optional on Windows N. No installation is attempted.
 $hostPlayer = New-Object RewindPlayerHost
 $hostPlayer.Dock = 'Fill'; $form.Controls.Add($hostPlayer); $hostPlayer.BringToFront()
 $hostPlayer.CreateControl(); $script:player = $hostPlayer.Player()
 $script:player.settings.mute = $true
 $script:player.settings.setMode('loop',$true)
 $script:player.uiMode = 'full'
 $script:player.settings.autoStart = $false
} catch { $script:player=$null; if ($hostPlayer) {$hostPlayer.Dispose()}; $status.Text = 'Prévia indisponível: Windows Media Player necessário. Exportação e diagnóstico continuam disponíveis.' }
})
function Button([string]$title,[scriptblock]$click) {
 $b = New-Object System.Windows.Forms.Button
 $b.Text=$title; $b.AutoSize=$true; $b.Add_Click($click); $bar.Controls.Add($b)
}
Button 'Abrir / treinar…' { Action {
 if ($script:job -and !$script:job.HasExited) { throw 'Aguarde o motor.' }
 $pick=New-Object System.Windows.Forms.OpenFileDialog
 $pick.Filter='Vídeos|*.mp4;*.mov;*.m4v;*.mkv;*.mxf;*.ts'; $pick.CheckFileExists=$true
 if ($pick.ShowDialog() -eq 'OK') {
  $script:inputFile=$pick.FileName
  if ($script:player) { $script:player.URL=$script:inputFile; $script:player.controls.stop() }
  $status.Text='TREINO · '+[IO.Path]::GetFileName($script:inputFile)+' · repetição sem áudio; codec depende do Windows.'
 }
 $pick.Dispose()
} }
Button 'Tocar' { Action { if (!$script:player) {throw 'Prévia indisponível.'}; $script:player.controls.play() } }
Button 'Pausar' { Action { if ($script:player) {$script:player.controls.pause()} } }
Button 'Parar' { Action { if ($script:player) {$script:player.controls.stop()} } }
Button 'Original · 50%' { Action { if (!$script:inputFile) {throw 'Abra um vídeo.'}; Launch 'RWND.exe' @($script:inputFile) } }
Button 'GPU · beta · 50%' { Action { if (!$script:inputFile) {throw 'Abra um vídeo.'}; Launch 'RWND.exe' @('--gpu',$script:inputFile) } }
Button 'GPU · 1080p60' { Action { if (!$script:inputFile) {throw 'Abra um vídeo.'}; Launch 'RWND.exe' @('--gpu-hd',$script:inputFile) } }
Button 'Marcar 5 s · GPU 30 fps' { Action {
 if (!$script:player -or !$script:inputFile) {throw 'Abra o vídeo na prévia.'}
 $ms=[long][Math]::Floor(1000*$script:player.controls.currentPosition)
 if ($ms -lt 5000) {throw 'Avance até pelo menos 5 segundos.'}
 Launch 'RWND.exe' @('--gpu-at',$script:inputFile,$ms.ToString())
} }
Button 'Diagnóstico GPU' { Action { Launch 'GPU-Check.exe' @() } }
Button 'Captura de bancada…' { Action { Launch 'RWND.exe' @() } }
$timer=New-Object System.Windows.Forms.Timer
$timer.Interval=500
$timer.Add_Tick({
 if ($script:job -and $script:job.HasExited) {
  $status.Text='Motor encerrado · código '+$script:job.ExitCode+' · confira a mensagem do motor e o arquivo gerado.'
  $script:job.Dispose(); $script:job=$null
 }
})
$timer.Start()
$form.Add_FormClosing({param($sender,$event)
 if ($script:job -and !$script:job.HasExited) { $event.Cancel=$true; $status.Text='Conclua a tarefa do motor antes de fechar.' }
})
[void]$form.ShowDialog()
$timer.Stop(); $timer.Dispose()
if ($script:player) {$script:player.controls.stop()}
$form.Dispose()
