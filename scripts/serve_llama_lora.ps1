# 어댑터 B 기동: 기준 4B Q4 + 런타임 LoRA GGUF(PLAN C3 "런타임 어댑터"). 인자는 serve_llama.ps1 -Model 4b와 같고 --lora만 더한다.
# serve_llama.ps1은 해시가 AMENDMENTS 16에 기록돼 있어 고치지 않고 이 파일을 따로 둔다(이 파일 해시는 어댑터 test 전 AMENDMENTS에 기록).
#   powershell -File scripts/serve_llama_lora.ps1 -Lora models\ft\a\lora-f16.gguf
# 평가 직전에 GET /lora-adapters로 경로가 설정의 LoRA GGUF와 같고 scale이 1인지 확인한다(어댑터 로드 확인). 종료는 이 창에서 Ctrl+C.
param(
    [Parameter(Mandatory = $true)][string]$Lora,
    [int]$Port = 8082
)
$root = Split-Path -Parent $PSScriptRoot
$server = Join-Path $root "tools\llama.cpp\b11913\llama-server.exe"
$gguf = Join-Path $root "models\qwen3-4b\qwen3-4b-Q4_K_M.gguf"
$loraPath = if ([System.IO.Path]::IsPathRooted($Lora)) { $Lora } else { Join-Path $root $Lora }
foreach ($p in @($server, $gguf, $loraPath)) { if (-not (Test-Path $p)) { throw "없음: $p" } }
& $server -m $gguf --lora $loraPath --host 127.0.0.1 --port $Port -c 8192 -fa on -ctk q8_0 -ctv q8_0 -np 1 -ngl 99
