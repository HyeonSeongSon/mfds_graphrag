# llama-server 기동(PLAN B5 고정 인자). 4B는 전 층 GPU, 8B는 일부 층 GPU.
#   powershell -File scripts/serve_llama.ps1 -Model 4b
#   powershell -File scripts/serve_llama.ps1 -Model 8b [-Ngl 24]
# -np 1을 명시한다: -np 2면 컨텍스트가 슬롯마다 나뉜다(8192 -> 4096, docs/d1-checks.md). 서버 로그의 n_ctx_slot이 8192인지 확인한다.
# 같은 포트(8082) · GPU를 쓰므로 4B와 8B를 동시에 띄우지 않는다. 종료는 이 창에서 Ctrl+C.
param(
    [ValidateSet("4b", "8b")][string]$Model = "4b",
    [int]$Ngl = -1,
    [int]$Port = 8082
)
$root = Split-Path -Parent $PSScriptRoot
$server = Join-Path $root "tools\llama.cpp\b11913\llama-server.exe"
$gguf = if ($Model -eq "4b") { Join-Path $root "models\qwen3-4b\qwen3-4b-Q4_K_M.gguf" } else { Join-Path $root "models\qwen3-8b\Qwen3-8B-Q4_K_M.gguf" }
if ($Ngl -lt 0) { $Ngl = if ($Model -eq "4b") { 99 } else { 24 } }
foreach ($p in @($server, $gguf)) { if (-not (Test-Path $p)) { throw "없음: $p" } }
& $server -m $gguf --host 127.0.0.1 --port $Port -c 8192 -fa on -ctk q8_0 -ctv q8_0 -np 1 -ngl $Ngl
