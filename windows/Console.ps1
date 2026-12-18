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
 if ($exe -eq 'RWND.exe') {
  foreach ($dependency in @('rwnd.dll','ffmpeg.exe')) {
   if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $dependency) -PathType Leaf)) { throw "Dependência ausente: $dependency. Extraia o pacote completo e coloque FFmpeg com libx264 nesta pasta." }
  }
 }
 # Windows filenames cannot contain quotes. All arguments here are paths or fixed switches.
 foreach ($arg in $arguments) { if ($arg.Contains('"') -or $arg.EndsWith('\')) { throw 'Argumento inválido.' } }
 $info = New-Object System.Diagnostics.ProcessStartInfo
 $info.FileName = $path
 if ($exe -eq 'Test-Hardware.ps1') {
  $info.FileName = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  $arguments = @('-NoProfile','-File',$path)
 }
 $info.WorkingDirectory = $PSScriptRoot
 $info.UseShellExecute = $false
 $info.Arguments = (($arguments | ForEach-Object { '"' + $_ + '"' }) -join ' ')
 $script:job = [System.Diagnostics.Process]::Start($info)
 $status.Text = 'Motor em execução. Conclua as mensagens do motor para retornar.'
}
function Action([scriptblock]$block) { try { & $block } catch { $status.Text = $_.Exception.Message } }
$form = New-Object System.Windows.Forms.Form
$form.Text = 'REWIND · Windows · 0.6.2-rc1'
$form.Size = New-Object System.Drawing.Size(1000,720)
$form.MinimumSize = New-Object System.Drawing.Size(760,520)
$bar = New-Object System.Windows.Forms.FlowLayoutPanel
$bar.Dock = 'Top'; $bar.Height = 215; $bar.AutoScroll=$true
$form.Controls.Add($bar)
$status = New-Object System.Windows.Forms.Label
$status.Dock = 'Bottom'; $status.Height = 54
$status.Text = 'Abra de 1 a 4 vídeos para treinar. Prévia local sem áudio. Fila: Alt+1, Alt+2 ou Alt+3 para 5, 10 ou 15 s.'
$form.Controls.Add($status)
$script:player = $null
$script:players=@()
$script:files=@()
$grid=New-Object System.Windows.Forms.TableLayoutPanel
$grid.Dock='Fill'
$form.Controls.Add($grid)
$grid.BringToFront()
$angle=New-Object System.Windows.Forms.ComboBox
$angle.DropDownStyle='DropDownList'
$angle.Width=205
$angle.Add_SelectedIndexChanged({
 $n=$angle.SelectedIndex
 if ($n -ge 0 -and $n -lt $script:files.Count) {
  $script:inputFile=$script:files[$n]
  $script:player=$script:players[$n]
  $status.Text='Ângulo ativo para marcação e exportação: '+$script:inputFile
 }
})
function Clear-Views {
 foreach ($v in $script:players) { try { $v.controls.stop(); $v.close() } catch {} }
 $script:player=$null; $script:players=@()
 while ($grid.Controls.Count -gt 0) {
  $control=$grid.Controls[0]
  $grid.Controls.RemoveAt(0)
  $control.Dispose()
 }
}
function Open-Views([string[]]$files) {
 if ($files.Count -lt 1 -or $files.Count -gt 4) { throw 'Escolha de um a quatro vídeos.' }
 if (@($files | Sort-Object -Unique).Count -ne $files.Count) { throw 'Escolha vídeos diferentes.' }
 Clear-Views
 $angle.Items.Clear()
 $script:files=$files
 $script:inputFile=$files[0]
 $cols=if ($files.Count -gt 1) {2} else {1}
 $rows=if ($files.Count -gt 2) {2} else {1}
 $grid.ColumnStyles.Clear(); $grid.RowStyles.Clear()
 $grid.ColumnCount=$cols; $grid.RowCount=$rows
 for ($i=0;$i -lt $cols;$i++) {
  [void]$grid.ColumnStyles.Add([Windows.Forms.ColumnStyle]::new('Percent',100/$cols))
 }
 for ($i=0;$i -lt $rows;$i++) {
  [void]$grid.RowStyles.Add([Windows.Forms.RowStyle]::new('Percent',100/$rows))
 }
 for ($i=0;$i -lt $files.Count;$i++) {
  $title=('ABCD'[$i].ToString()+' · '+[IO.Path]::GetFileName($files[$i]))
  [void]$angle.Items.Add($title)
  $box=New-Object Windows.Forms.GroupBox
  $box.Text=$title; $box.Dock='Fill'
  $grid.Controls.Add($box,($i % $cols),[int][Math]::Floor($i/$cols))
  $v=$null
  try {
   $view=New-Object RewindPlayerHost
   $view.Dock='Fill'; $box.Controls.Add($view); $view.CreateControl()
   $v=$view.Player()
   $v.settings.autoStart=$false; $v.settings.mute=$true
   $v.settings.setMode('loop',$true)
   $v.uiMode='full'
   $v.URL=$files[$i]
  } catch {
   $v=$null
   $box.Text=$title+' · prévia indisponível: confira Windows Media Player e codec'
  }
  $script:players+=@($v)
 }
 $angle.SelectedIndex=0
 if (@($script:players | Where-Object { $null -eq $_ }).Count) { $status.Text='Uma ou mais prévias falharam. Confira Windows Media Player e codecs. Exportação individual disponível; marcar lances exige prévia funcional.' }
}
function Transport([string]$mode) {
 if (!$script:files.Count) { throw 'Abra um vídeo.' }
 $failed=0
 foreach ($v in $script:players) {
  if (!$v) { $failed++; continue }
  try {
   switch ($mode) {
    'play' { $v.controls.play() }
    'pause' { $v.controls.pause() }
    'stop' { $v.controls.stop() }
   }
  } catch { $failed++ }
 }
 if ($failed) { throw "Prévia indisponível em $failed ângulo(s). Confira o codec e o Windows Media Player." }
}
function Button([string]$title,[scriptblock]$click) {
 $b = New-Object System.Windows.Forms.Button
 $b.Text=$title; $b.AutoSize=$true; $b.Add_Click($click); $bar.Controls.Add($b)
}
Button 'Abrir / treinar…' { Action {
 if ($script:job -and !$script:job.HasExited) { throw 'Aguarde o motor.' }
 $pick=New-Object System.Windows.Forms.OpenFileDialog
 try {
  $pick.Filter='Vídeos|*.mp4;*.mov;*.m4v;*.mkv;*.mxf;*.ts'; $pick.CheckFileExists=$true
  $pick.Multiselect=$true
  if ($pick.ShowDialog() -eq 'OK') { Open-Views $pick.FileNames }
 } finally { $pick.Dispose() }
} }
$bar.Controls.Add($angle)
Button 'Tocar todos' { Action { Transport 'play' } }
Button 'Pausar todos' { Action { Transport 'pause' } }
Button 'Parar todos' { Action { Transport 'stop' } }
Button 'Alinhar pelo ativo' { Action {
 if (!$script:player) { throw 'Escolha um ângulo com prévia.' }
 Transport 'pause'
 $t=$script:player.controls.currentPosition
 foreach ($v in $script:players) {
  if (!$v.currentMedia -or $v.currentMedia.duration -le $t) { throw 'Posição fora da duração comum. Escolha um instante anterior.' }
 }
 foreach ($v in $script:players) { $v.controls.currentPosition=$t }
 $status.Text='Posições aproximadas alinhadas. Use Tocar todos.'
} }
Button 'Original · 50%' { Action { if (!$script:inputFile) {throw 'Abra um vídeo.'}; Launch 'RWND.exe' @($script:inputFile) } }
Button 'GPU · beta · 50%' { Action { if (!$script:inputFile) {throw 'Abra um vídeo.'}; Launch 'RWND.exe' @('--gpu',$script:inputFile) } }
Button 'GPU · 1080p60' { Action { if (!$script:inputFile) {throw 'Abra um vídeo.'}; Launch 'RWND.exe' @('--gpu-hd',$script:inputFile) } }
Button 'Marcar 5 s · GPU 30 fps' { Action {
 if (!$script:player -or !$script:inputFile) {throw 'Abra o vídeo na prévia.'}
 $ms=[long][Math]::Floor(1000*$script:player.controls.currentPosition)
 if ($ms -lt 5000) {throw 'Avance até pelo menos 5 segundos.'}
 Launch 'RWND.exe' @('--gpu-at',$script:inputFile,$ms.ToString())
} }
Button 'Teste GPU · 1 ciclo' { Action { Launch 'Test-Hardware.ps1' @() } }
Button 'Diagnóstico GPU' { Action { Launch 'GPU-Check.exe' @() } }
Button 'Captura de bancada…' { Action { Launch 'RWND.exe' @() } }
# Queue stores immutable source/time/speed snapshots, independently of the open views.
$script:clips=New-Object System.Collections.ArrayList
$speed=New-Object Windows.Forms.ComboBox
$speed.DropDownStyle='DropDownList'; $speed.Width=115
[void]$speed.Items.AddRange([object[]]@('25%','50%','100%')); $speed.SelectedIndex=1
$bar.Controls.Add($speed)
$height=New-Object Windows.Forms.ComboBox
$height.DropDownStyle='DropDownList'; $height.Width=90
[void]$height.Items.AddRange([object[]]@('720','1080')); $height.SelectedIndex=0
$bar.Controls.Add($height)
$transition=New-Object Windows.Forms.ComboBox
$transition.DropDownStyle='DropDownList'; $transition.Width=130
[void]$transition.Items.AddRange([object[]]@('Corte','Dip · 0,2 s','Dip · 0,4 s')); $transition.SelectedIndex=0
$bar.Controls.Add($transition)
function Queue-Ready {
 if ($script:job -and !$script:job.HasExited) { throw 'Aguarde o motor antes de alterar a fila.' }
}
function Mark-Clip([int]$seconds) {
 Queue-Ready
 if ($script:clips.Count -ge 12) { throw 'Fila cheia: máximo de 12 lances.' }
 if (!$script:player -or !$script:inputFile) { throw 'Abra um ângulo com prévia.' }
 $position=[double]$script:player.controls.currentPosition
 if ([double]::IsNaN($position) -or [double]::IsInfinity($position)) { throw 'Posição de prévia inválida.' }
 $ms=[long][Math]::Floor(1000*$position)
 if ($ms -lt $seconds*1000) { throw "Avance até pelo menos $seconds segundos." }
 $source=[IO.Path]::GetFullPath($script:inputFile)
 if (!(Test-Path -LiteralPath $source -PathType Leaf)) { throw 'Vídeo não encontrado.' }
 [void]$script:clips.Add([pscustomobject]@{Source=$source;EndMs=$ms;Seconds=$seconds;Speed=([string]$speed.SelectedItem).TrimEnd('%');Angle=$angle.SelectedIndex})
 $status.Text="Fila: $($script:clips.Count)/12 · último: $seconds s · $($speed.SelectedItem). Velocidade aplicada ao marcar."
}
Button 'Fila +5 s · Alt+1' { Action { Mark-Clip 5 } }
Button 'Fila +10 s · Alt+2' { Action { Mark-Clip 10 } }
Button 'Fila +15 s · Alt+3' { Action { Mark-Clip 15 } }
Button 'Retirar último' { Action {
 Queue-Ready
 if ($script:clips.Count) { $script:clips.RemoveAt($script:clips.Count-1) }
 $status.Text="Fila: $($script:clips.Count)/12"
} }
Button 'Limpar fila' { Action { Queue-Ready; $script:clips.Clear(); $status.Text='Fila vazia.' } }
Button 'Ver fila' { Action {
 $lines=@('Fila em memória · velocidade escolhida ao marcar · saída MP4 sem áudio ao lado do primeiro vídeo.')
 for ($i=0;$i -lt $script:clips.Count;$i++) {
  $c=$script:clips[$i]
  $lines+= ('{0}. {1} · {2} · fim {3} ms · {4} s · {5}%' -f ($i+1),('ABCD'[$c.Angle]),$c.Source,$c.EndMs,$c.Seconds,$c.Speed)
 }
 [void][Windows.Forms.MessageBox]::Show(($lines -join "`r`n"),'Fila de montagem')
} }
Button 'Exportar fila · MP4 sem áudio' { Action {
 Queue-Ready
 if (!$script:clips.Count) { throw 'Marque ao menos um lance.' }
 $dip=@('0','6','12')[$transition.SelectedIndex]
 $arguments=@('--montagem',[string]$height.SelectedItem,$dip)
 foreach ($c in $script:clips) {
  if (!(Test-Path -LiteralPath $c.Source -PathType Leaf)) { throw "Vídeo não encontrado: $($c.Source)" }
  $arguments+=@($c.Source,$c.EndMs.ToString([Globalization.CultureInfo]::InvariantCulture),$c.Seconds.ToString(),$c.Speed)
 }
 Launch 'RWND.exe' $arguments
} }
$form.KeyPreview=$true
$form.Add_KeyDown({param($sender,$event)
 if ($event.Alt -and $event.KeyCode -in @([Windows.Forms.Keys]::D1,[Windows.Forms.Keys]::D2,[Windows.Forms.Keys]::D3)) {
  $duration=switch ($event.KeyCode) { 'D1' {5}; 'D2' {10}; 'D3' {15} }
  $event.SuppressKeyPress=$true; $event.Handled=$true
  Action { Mark-Clip $duration }
 }
})
$timer=New-Object System.Windows.Forms.Timer
$timer.Interval=500
$timer.Add_Tick({
 if ($script:job -and $script:job.HasExited) {
  if ($script:job.ExitCode -eq 0) {
   $status.Text='Tarefa concluída. Confira o resultado na janela do motor e o arquivo gerado.'
  } else {
   $status.Text='Tarefa falhou · código '+$script:job.ExitCode+' · confira a janela do motor. Para exportação, verifique FFmpeg com libx264, permissões e espaço em disco.'
  }
  $script:job.Dispose(); $script:job=$null
 }
})
foreach ($dependency in @('RWND.exe','GPU-Check.exe','rwnd.dll','ffmpeg.exe')) {
 if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $dependency) -PathType Leaf)) { $status.Text='Pré-verificação: falta '+$dependency+'. Extraia o pacote completo; FFmpeg com libx264 deve ficar nesta pasta. Use Diagnóstico GPU para testar a GPU.'; break }
}
$timer.Start()
$form.Add_FormClosing({param($sender,$event)
 if ($script:job -and !$script:job.HasExited) { $event.Cancel=$true; $status.Text='Conclua a tarefa do motor antes de fechar.' }
})
[void]$form.ShowDialog()
$timer.Stop(); $timer.Dispose()
Clear-Views
$form.Dispose()
