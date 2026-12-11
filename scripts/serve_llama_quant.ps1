# 양자화 dev 선별 · test 기동: 4B 양자화 GGUF 하나(Q8 · Q5 · Q4 · imatrix Q4 · Q3). 인자는 serve_llama.ps1 -Model 4b와 같고 -m · -ngl · -lv만 바꾼다.
# serve_llama.ps1은 해시가 AMENDMENTS 16에 기록돼 있어 고치지 않고 이 파일을 따로 둔다(이 파일 해시는 양자화 test 전 AMENDMENTS에 기록).
#   powershell -File scripts/serve_llama_quant.ps1 -Gguf models\qwen3-4b\qwen3-4b-Q5_K_M.gguf -Ngl 99 -Lv 4
# -Lv 4는 시작 로그에 적재 층 수를 남기기 위한 verbosity만 바꾼다(결과 · 샘플링에는 영향 없음). 종료는 이 창에서 Ctrl+C.
param(
    [Parameter(Mandatory = $true)][string]$Gguf,
    [int]$Ngl = 99,
    [int]$Port = 8082,
    [int]$Lv = 3
)
$root = Split-Path -Parent $PSScriptRoot
$server = Join-Path $root "tools\llama.cpp\b11913\llama-server.exe"
$gguf = if ([System.IO.Path]::IsPathRooted($Gguf)) { $Gguf } else { Join-Path $root $Gguf }
foreach ($p in @($server, $gguf)) { if (-not (Test-Path $p)) { throw "없음: $p" } }
& $server -m $gguf --host 127.0.0.1 --port $Port -c 8192 -fa on -ctk q8_0 -ctv q8_0 -np 1 -ngl $Ngl -lv $Lv
