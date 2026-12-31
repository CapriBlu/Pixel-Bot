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
# Prefetch only public static model artifacts, no mission or customer data.
& $py -c "import sys, os; from pathlib import Path; sys.path.insert(0,r'C:\Dev\Pixel-Bot-MEM001\src'); from pixel_bot.memory.cognee_pilot import configure; configure(Path(r'C:\Users\User\AI\PixelMEM001')); os.environ.pop('HF_HUB_OFFLINE',None); os.environ.pop('TRANSFORMERS_OFFLINE',None); from fastembed import TextEmbedding; m=TextEmbedding('sentence-transformers/all-MiniLM-L6-v2',cache_dir=os.environ['FASTEMBED_CACHE_PATH']); assert len(next(m.embed(['synthetic warmup'])))==384; import tiktoken; tiktoken.get_encoding('cl100k_base'); tiktoken.get_encoding('o200k_base')"
if($LASTEXITCODE){throw 'Prefetch failed'}
if(Test-Path "$lab\system"){throw 'Existing synthetic store; archive explicitly before new run'}
if(Get-NetTCPConnection -LocalPort 18957 -State Listen -ErrorAction SilentlyContinue){throw 'Pilot port occupied'}
if(Get-Process llama-server -ErrorAction SilentlyContinue){throw 'Another model process active; do not interfere'}
$p=Start-Process -FilePath $serverPath -ArgumentList @('--host','127.0.0.1','--port','18957','--model',$model,'--alias','pixel-nemotron','--ctx-size','4096','--n-gpu-layers','0','--threads','4','--parallel','1','--no-webui','--api-key','local-placeholder') -PassThru -WindowStyle Hidden -RedirectStandardOutput "$lab\llama-out.log" -RedirectStandardError "$lab\llama-err.log"
function Run-Phase($label,$mode,$timeoutMs){
    $q=Start-Process -FilePath $py -ArgumentList @($pilot,$mode,$lab) -PassThru -WindowStyle Hidden -RedirectStandardOutput "$lab\$label-out.log" -RedirectStandardError "$lab\$label-err.log"
    $null=$q.Handle
    if(!$q.WaitForExit($timeoutMs)){Stop-Process -Id $q.Id -Force; throw "$label timed out"}
    "$label exit=$($q.ExitCode)" | Add-Content "$lab\pilot-status.txt"
    if($q.ExitCode -ne 0){throw "$label failed"}
}
try {
  $ready=$false
  for($i=0;$i -lt 90;$i++){
    if($p.HasExited){throw 'Local model exited'}
    try {$h=Invoke-RestMethod 'http://127.0.0.1:18957/health' -TimeoutSec 2; if($h.status -eq 'ok'){$ready=$true;break}}catch{}
    Start-Sleep -Seconds 2
  }
  if(!$ready){throw 'Local model not ready'}
  "local model ready PID $($p.Id)" | Set-Content "$lab\pilot-status.txt"
  Run-Phase 'write' 'write' 480000
} finally {
  if(!$p.HasExited){
    $p.Refresh()
    "model peak bytes=$($p.PeakWorkingSet64)" | Add-Content "$lab\pilot-status.txt"
    Stop-Process -Id $p.Id -Force
    $p.WaitForExit()
  }
}
Run-Phase 'read' 'read' 240000
Run-Phase 'read2' 'read' 240000
'SDK persistence complete with model stopped' | Add-Content "$lab\pilot-status.txt"
