$ErrorActionPreference='Stop'
$lab='C:\Users\User\AI\PixelMEM001'
$wt='C:\Dev\Pixel-Bot-MEM001'
$py="$lab\venv-sdk\Scripts\python.exe"
$pilot="$wt\src\pixel_bot\memory\cognee_pilot.py"
$serverPath='C:\Users\User\AI\Nemotron-4B\llama-b13508-cuda12\llama-server.exe'
$model='C:\Users\User\AI\Nemotron-4B\NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf'
Set-Location $lab
if(Test-Path "$lab\.env"){throw 'Unexpected env file'}
if(!(Test-Path "$lab\install-status.txt")){throw 'Install not finished'}
if((Get-Content "$lab\install-status.txt") -notmatch 'install exit=0 '){throw 'Install did not succeed'}
& $py -m pip check
if($LASTEXITCODE){throw 'Dependencies inconsistent'}
New-Item -ItemType File -Path "$lab\.pixel-mem001-synthetic" -Force | Out-Null
$env:TELEMETRY_DISABLED='true'
$env:HF_HOME="$lab\models"
$env:FASTEMBED_CACHE_PATH="$lab\models"
# Model-only prefetch: no user inputs. Network is needed for downloads.
& $py -c "from fastembed import TextEmbedding; import os; m=TextEmbedding('sentence-transformers/all-MiniLM-L6-v2',cache_dir=os.environ['FASTEMBED_CACHE_PATH']); print(len(next(m.embed(['synthetic warmup']))))"
if($LASTEXITCODE){throw 'Embedding prefetch failed'}
if(Get-NetTCPConnection -LocalPort 18957 -State Listen -ErrorAction SilentlyContinue){throw 'Pilot port occupied'}
if(Get-Process llama-server -ErrorAction SilentlyContinue){throw 'Another model process active; do not interfere'}
$p=Start-Process -FilePath $serverPath -ArgumentList @('--host','127.0.0.1','--port','18957','--model',$model,'--alias','pixel-nemotron','--ctx-size','4096','--n-gpu-layers','0','--threads','4','--parallel','1','--no-webui') -PassThru -WindowStyle Hidden -RedirectStandardOutput "$lab\llama-out.log" -RedirectStandardError "$lab\llama-err.log"
try {
  $ready=$false
  for($i=0;$i -lt 90;$i++){
    if($p.HasExited){throw 'Local model exited'}
    try {$h=Invoke-RestMethod 'http://127.0.0.1:18957/health' -TimeoutSec 2; if($h.status -eq 'ok'){$ready=$true;break}}catch{}
    Start-Sleep -Seconds 2
  }
  if(!$ready){throw 'Local model not ready'}
  foreach($mode in @('write','read')){
    $q=Start-Process -FilePath $py -ArgumentList @($pilot,$mode,$lab) -PassThru -WindowStyle Hidden -RedirectStandardOutput "$lab\$mode-out.log" -RedirectStandardError "$lab\$mode-err.log"
    if(!$q.WaitForExit(360000)){Stop-Process -Id $q.Id -Force; throw "$mode timed out"}
    "$mode exit=$($q.ExitCode)" | Add-Content "$lab\pilot-status.txt"
    if($q.ExitCode -ne 0){throw "$mode failed"}
  }
  "SDK smoke complete" | Add-Content "$lab\pilot-status.txt"
} finally {
  if(!$p.HasExited){Stop-Process -Id $p.Id -Force}
}
