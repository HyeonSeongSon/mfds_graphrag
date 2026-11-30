# AMENDMENTS 11 초안: 기준 4B Q4 · 8B Q4 파일 해시 · llama.cpp 빌드 (PREREG 4-6 TBD 세 곳)

- 채우는 TBD: PREREG 4-6 "기준 4B Q4_K_M 파일 sha256", "8B 공식 Q4_K_M 파일 sha256", "llama.cpp 빌드 번호"(모두 "2주차 D2, AMENDMENTS에 기록")
- 기록 조건: 파일 생성 · 해시 확인 뒤, 이 파일들로 평가를 돌리기 전. 기록 전에 블록 전문을 사용자에게 보이고 확정받는다.
- 기록: `python eval/prereg.py amend --kind output --content "<아래 한 줄>"` (`--files` 없음: 모델 · 빌드는 git 밖 `models/` · `tools/`라 문구에 전체 해시를 남긴다)
- 백업: 기준 4B Q4 파일 자체는 PLAN 백업 표 3(12-02 밤 동결 직후)에 넣는다.

## 항목 11 기록할 문구

```
추론 모델 파일 · llama.cpp 빌드 고정(PREREG 4-6의 TBD 세 곳, 평가 실행 전 2026-11-30(KST) 사용자 확인): (1) 기준 4B: Hugging Face Qwen/Qwen3-4B 리비전 1cfa9a7208912126459214e8b04321603b3df60c(Apache 2.0)의 safetensors 3개(model-00001-of-00003 sha256 328a91d3122359d5547f9d79521205bc0a46e1f79a792dfe650e99fc2d651223, model-00002-of-00003 6cd087b316306a68c562436b5492edbcf6e16c6dba3a1308279caa5a58e21ca5, model-00003-of-00003 e4bf436957184f4eeb86a80e9db394503f1f56446b2e6b7edeac5b81470f4ca1, Hugging Face LFS 해시와 같음)를 llama.cpp b11913 소스의 convert_hf_to_gguf.py(sha256 c9f5f413dcb7, conda env mfds-train: transformers 5.17.0 · torch 2.14.1+cu126)로 --outtype f16 변환해 qwen3-4b-f16.gguf(8,051,285,376바이트, sha256 8a5340078ec503c635e9cc3f79d6d684c4ccd6903651e800376a0ba3c4d44f26)를 만들고, b11913 llama-quantize로 imatrix 없이 Q4_K_M으로 양자화했다. 기준 4B Q4_K_M 파일 qwen3-4b-Q4_K_M.gguf: 2,497,280,896바이트, sha256 6c80e5d6c69239bc5208893489ac2ca62001356a5f5cb8e47a78b9b492f99bee, GGUF general.file_type 15(Q4_K_M), imatrix 메타데이터 키 없음, 텐서 398. 이 파일 하나를 2주차 기준선 · 3주차 채택 판정 · 8B 비교에 쓴다. fp16 GGUF는 3주차 Q8_0 · Q5_K_M · Q3_K_M · 도메인 imatrix Q4의 베이스다. (2) 8B 공식 Q4_K_M: Qwen/Qwen3-8B-GGUF 리비전 7c41481f57cb95916b40956ab2f0b139b296d974(Apache 2.0)의 Qwen3-8B-Q4_K_M.gguf, 5,027,783,488바이트, sha256 d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785(Hugging Face LFS 해시와 같음), general.file_type 15, imatrix 메타데이터 키 없음(1주차 D1 확인과 같음), 텐서 399. (3) llama.cpp 빌드: b11913(커밋 7aca0d2ea, CUDA 12.4 Windows 빌드, docs/d1-checks.md). 평가에 쓰는 llama-server.exe sha256 a554941be7c4639dd8d9cddb529b0e92f634f225aaad4dcc6be537da28d8ea26, 양자화에 쓴 llama-quantize.exe sha256 3624e5efdb0aeb4f2e5fdd0d38d55f626013757b681784521a77ae28c2268bcc. 4주차 Docker 이미지도 같은 빌드 번호로 맞춘다. 파일은 git 밖(models/qwen3-4b/ · models/qwen3-8b/ · tools/llama.cpp/)이다.
```
