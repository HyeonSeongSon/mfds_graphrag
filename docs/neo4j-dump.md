# Neo4j 평가용 그래프 dump · 복원 절차

> **지금 DB(2026-12-15 17:56부터)는 시연용 전체 그래프예요(노드 48,032).** 평가를 다시 돌리려면 `data/neo4j/backups/w4d3/` dump를 먼저 복원하고, 결과 해시 `e7e6810aa821`과 내용 해시 `77c915368730`을 확인해요.

1주차 D5(2026-11-26)에 연습한 절차예요(PLAN 1주차 D5 4단계). 2주차 D4 저녁 평가용 그래프 동결, 4주차 D3 재적재 전 보관, 그 뒤 평가용 그래프 복원이 모두 이 절차를 따라요.

## 원칙

- **그래프 상태는 dump 파일 해시가 아니라 결과 해시로 비교해요.** dump 파일에는 메타데이터가 들어 있어서, 같은 그래프라도 파일 해시가 달라질 수 있어요(PLAN 변경 이력 3 반영).
- **해시 두 개를 같이 봐요.**
  - 결과 해시: 정답 템플릿 결과
  - 내용 해시: 노드 · 엣지의 모든 속성
- **Neo4j Community는 실행 중인 DB를 dump할 수 없어요.** 컨테이너를 멈춘 뒤, 같은 볼륨을 붙인 별도 컨테이너에서 `neo4j-admin`을 실행해요.
- **dump 파일은 `data/neo4j/backups/`에 둬요.** 이 폴더는 `.gitignore` 대상(`data/neo4j/`)이라 저장소에 올라가지 않아요. 외장 백업은 PLAN 백업 표를 따라요.

## 절차 (PowerShell, 저장소 루트)

Git Bash에서 실행하면 `-v` 인자의 `/data` 같은 경로가 Windows 경로로 바뀌어 버려요. 그래서 PowerShell을 써요. Docker Desktop이 켜져 있어야 하고, `docker.exe`가 PATH에 없으면 `C:\Users\<사용자>\AppData\Local\Programs\DockerDesktop\resources\bin`을 PATH에 더해요.

1. **dump 전 해시를 재요.** 두 번 돌려 같은지 확인해요.
   ```powershell
   python scripts/graph_hash.py --content
   ```
2. **컨테이너를 멈춰요.**
   ```powershell
   docker compose stop neo4j
   ```
3. **dump해요.** 덮어쓰지 않도록 `--overwrite-destination=false`를 줘요. 같은 이름의 파일이 이미 있으면 다른 폴더를 쓰거나, 기존 파일을 먼저 옮겨요.
   ```powershell
   $data = (Resolve-Path data\neo4j\data).Path; $bk = (Resolve-Path data\neo4j\backups).Path
   docker run --rm -v "${data}:/data" -v "${bk}:/backups" neo4j:5.26.32-community neo4j-admin database dump neo4j --to-path=/backups --overwrite-destination=false
   ```
4. **dump 파일 해시를 기록해요.** 동결 기록에서 그 dump 파일을 식별하는 용도예요. 그래프 같음은 이 값이 아니라 결과 해시로 판단해요.
   ```powershell
   (Get-FileHash data\neo4j\backups\neo4j.dump -Algorithm SHA256).Hash.ToLower()
   ```
5. **복원해요.** 지금 DB를 dump 내용으로 덮어써요.
   ```powershell
   docker run --rm -v "${data}:/data" -v "${bk}:/backups" neo4j:5.26.32-community neo4j-admin database load neo4j --from-path=/backups --overwrite-destination=true
   ```
6. **다시 기동하고, 접속되면 해시를 다시 재요.** 결과 해시와 내용 해시가 1번과 같아야 해요.
   ```powershell
   docker compose start neo4j
   ```
   ```powershell
   python scripts/graph_hash.py --content
   ```
7. **함께 확인해요.**
   - 제약 조건 수가 `schema/constraints.cypher`와 같은지
   - `python scripts/check_leak.py --graph` 통과
   - `python scripts/check_templates.py --evalset eval/evalset/v1`에서 불일치 0

## 1주차 D5 연습 결과 (2026-11-26)

| 항목 | 값 |
|---|---|
| 그래프 | `--mode eval` 평가용 그래프, 노드 46,975 · 엣지 74,428 |
| dump 전 결과 해시 | `8b91d85d94fcd3234a92add337426b7b03baeaaa2253b1ee3d26cefc82336aa7` (정답 템플릿 슬롯 532, 두 번 같음) |
| dump 전 내용 해시 | `46f8ec08b4da79c9b901e6539cd0397b86777f75e0e4c225f2ac567177e24587` (노드 `afbbd4ab06eb…` · 엣지 `558391bdf40b…`, 두 번 같음) |
| dump | 61파일 · 895.9MiB를 처리해 `neo4j.dump` 144,946,474바이트, 25초 |
| dump 파일 sha256 | `e22a3700bc360fa1d3278971204392bd266a314b676d859629d76021c32721ab` |
| 복원 | `load --overwrite-destination=true` 53초, 기동 뒤 6초 안에 접속 |
| 복원 뒤 | 결과 해시 · 내용 해시 · 의도별 해시가 출력 전체로 dump 전과 같음. 제약 조건 13 = `constraints.cypher` 13, 인덱스 20. 누수 검사 통과, 템플릿 대조 불일치 0 / 532 |

## 다음에 쓰는 곳

- **2주차 D4 저녁 동결**
  1. 위 1~4번을 실행해요.
  2. 결과 해시 · 내용 해시 · dump 파일 해시를 AMENDMENTS에 기록해요.
  3. 기록한 뒤 컨테이너를 다시 기동해요(`docker compose start neo4j`).
  4. 동결 뒤 그래프가 바뀌면 베이스 4B · 8B를 다시 돌려요.
- **3주차 D4 · 4주차 D3:** 결과 해시가 동결 값과 같은지 확인해요. 4주차 D3에는 `--mode full`로 다시 적재하기 전에 dump해서 보관해요.
- **임베딩을 노드 속성으로 넣으면** 그때부터 내용 해시가 바뀌어요. 그래서 동결 기준값은 동결 시점에 다시 재요. 결과 해시는 정답 템플릿 결과만 보기 때문에, 템플릿이 벡터를 읽지 않으면 바뀌지 않아요.

## 2주차 D4 평가용 그래프 동결 결과 (2026-12-03 라벨, 시스템 시계 2026-12-02)
`v1-r1` 평가셋 기준. 1주차 연습 dump(`data/neo4j/backups/neo4j.dump`)는 건드리지 않고 새 폴더 `data/neo4j/backups/d4freeze/`에 dump했다.

| 항목 | 값 |
|---|---|
| 그래프 | 노드 46,975 · 엣지 89,292 (AMENDMENTS 13과 같음) |
| 결과 해시(dump 전 2회 · 재기동 뒤) | `e7e6810aa821b59f735078ede1e7e2447b03d88a46c1353470e39a66d20d8b2e` (모두 같음) |
| 내용 해시(dump 전 2회 · 재기동 뒤) | `77c9153687308f5968f24dc24bb0155f22c61058c46a7abb334e7bb23a34e20f` (노드 `afbbd4ab06eb` · 엣지 `e42fc31e606f`, 모두 같음) |
| dump | 60파일 632.7MiB 처리, `neo4j.dump` 130,103,181바이트, 18초, `--overwrite-destination=false` |
| dump 파일 sha256 | `90dd5fc0efe1e2d88bdfacc5eec72574136b85e158cddeb1524bea4870412541` |
| 정답 Cypher 결과 파일 | `data/runs/gold/t2c_gold_v1-r1.json` sha256 `57cac29af9f3ff36d05249fe97b498d5401f92ebb98a641f9fcc1079cdd1f248`, 동결 전 사본(`.pre-freeze`)과 같음, 그래프 천장 불일치 0 |
| 확인 | 제약 조건 13 = `constraints.cypher` 13 · 인덱스 20, `check_leak.py --graph` 통과, `check_templates.py --evalset eval/evalset/v1-r1` 532슬롯 불일치 0 |

복원(`load`)은 하지 않았다(같은 그래프를 멈췄다 켠 것이므로 해시 재확인으로 갈음). 이후 그래프가 바뀌면 베이스 4B · 8B를 다시 돌린다.

## 4주차 재적재 전 dump 결과 (2026-12-15)

| 항목 | 값 |
|---|---|
| 그래프 | 노드 46,975 · 엣지 89,292, 결과 해시 · 내용 해시 모두 2주차 동결 값과 같음 |
| dump | `data/neo4j/backups/w4d3/neo4j.dump` 130,100,473바이트, 20초 |
| dump 파일 sha256 | `e2e4da871a596bc7ac4f66e93f1db5c1f594bd4e6951b4d64552e289dbe965cc` |
| 복원 시험 | 임시 볼륨 · 컨테이너(포트 7688)에 load 8초. `NEO4J_URI`만 바꿔 잰 두 해시가 같음 |
| 외부 사본 | 백업 6(`D:\mfds-backup6`, 업로드용 `mfds-backup6-gdrive`) verify 통과 |
| 그 뒤 | `--mode full --wipe`로 전체 그래프 적재. 노드 48,032 · 엣지 91,285, 결과 해시 `4f61579cf14e` · 내용 해시 `790a8d616f8c` |
