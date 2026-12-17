# MC Agent Server 한국어 시작 안내

[영문 README](../README.md) · [도시 설정 예시](../examples/city.json) · [역할별 지시문](../examples/sample-agent-roles.md)

MC Agent Server는 기존 서버의 블록 배치와 신규 Vanilla Java 1.21.7 서버의 설치, 도시 생성, 상시 관리를 지원합니다.

## 클론한 뒤 바로 시작하기

Git과 Python 3.11 이상이 설치된 PC에서 실행하세요.

```sh
git clone https://github.com/Protocol314/MC-Agent-Server.git
cd MC-Agent-Server
python -m pip install -r requirements-check.txt
```

Codex에서 `MC-Agent-Server` 폴더를 열고 [프로젝트 스킬](../.agents/skills/mc-server/SKILL.md)과 [역할 6개](../.codex/agents/)를 확인한 뒤 채팅에 입력하세요. 별도로 복사할 필요가 없습니다.

```text
$mc-server로 프로젝트 에이전트 6명과 examples/city.json을 검토하세요.
--dry-run으로만 확인하고 city_sha256, 생성 대상과 보호 청크 수, 가용 자원,
배포를 막는 문제를 알려주세요. 서버를 설치하거나 시작하지 마세요.
```

## 신규 서버와 도시

서버를 설치할 PC에서 `python -B -m mcagent deploy examples/city.json --dry-run`으로 [도시 명세](../examples/city.json)를 확인하세요. 이 명령은 설치나 월드 생성을 수행하지 않습니다. `java_source`와 `blockers`에서 Java, 포트, 디스크 여유 4 GiB, 가용 메모리 2 GiB 조건을 확인하고 문제를 해결하세요. 크기는 128~4,096 블록 사이의 32 배수이며 백업 간격은 1~168시간입니다.

[약관](https://www.minecraft.net/en-us/eula)을 검토하고 동의한 운영자는 전용 터미널에서 `python -B -m mcagent deploy examples/city.json --approve CITY_SHA256 --accept-eula`의 `CITY_SHA256`을 미리보기에서 검토한 `city_sha256` 64자리로 바꿔 실행합니다. `~/.mcagent/managed`에 로컬 전용 서버를 설치하고 호환 Java가 없으면 전용 JRE를 받습니다. 서버와 RCON의 외부 접근을 차단하고 운영 폴더를 비공개로 유지하세요.

- 단계별 실행은 `install --accept-eula --seed 42`, `generate examples/city.json --approve CITY_SHA256`, `start`, `daemon` 순입니다. 각 명령 앞에 `python -B -m mcagent`를 붙입니다. 지형 생성은 처음 설치한 미사용 평지 월드가 정지된 상태에서만 가능하며 같은 명세로 다시 실행하면 검증한 구역부터 이어집니다.
- `backup`은 플레이어가 없는 서버를 정지하고 복사한 뒤 원래 실행 상태로 되돌립니다. `status`에서 최근 백업 ID를 확인하세요. 복원할 때는 등록한 자동 복구 작업을 대조하고 `unwatch`로 철회한 뒤 `stop`과 `restore BACKUP_ID`를 차례로 실행하세요.
- `daemon status`에서 1분 간격의 상태 검사와 예약 백업을 확인합니다. 비정상 종료 시 시간당 최대 3회 재시작합니다. `daemon stop`으로 감시를 중단합니다. OS 재부팅 후에는 다시 실행해야 합니다.
- [자동 복구](maintenance.md)는 별도 `watch` 승인으로 등록한 블록만 관리합니다. 접속자, 운영자 목록, 허용 목록이 비어 있고 대상 청크가 로드되어야 합니다. 플레이어 기록 변경, 반복 손상, 승인 만료 시 작업을 보류합니다. `unwatch`로 철회하고 실제 결과를 대조한 뒤 `daemon resume`으로 보류를 해제합니다.

## 기존 서버의 블록 배치 연습

`python -B -m mcagent demo`는 [예제 작업](../examples/live/)의 석재 벽돌과 랜턴 배치 4건을 서버나 계정 없이 메모리에서 검증합니다.

## 내 서버용 작업 만들기

아래 예시는 (24, 67, -30)에 랜턴 하나를 놓습니다. 서버, 월드, 조사 리비전, 좌표와 받침을 실제 조사 값으로 바꾸세요. `draft`는 새 폴더에 `plan.json`과 `steps.json`을 만듭니다. 실제 좌표와 운영 자료는 저장소 밖에 보관하세요.

```sh
python -B -m mcagent draft ../lamp-job --server harbor --world old-town --revision survey-0042 --at 24 67 -30 --support stone_bricks --block lantern
python -B -m mcagent preview ../lamp-job
```

예시에서는 바로 아래 (24, 66, -30)가 석재 벽돌이어야 하며 설치할 칸, 그 위, 동서남북 네 칸이 모두 공기여야 합니다. `preview`는 모의 실행 결과와 작업 해시를 출력합니다. 여러 블록을 제안하려면 [작업 형식](controller.md#job-contract)을 따르세요. 한 번에 최대 128개까지 지원하며 아래 받침을 먼저 배치해야 합니다. 독립적인 실시간 작업을 순서대로 수행하고 최종 검수는 별도로 남깁니다.

## 실제 서버 준비

1. 운영 권한이 있는 비공개 테스트 복사본에서 먼저 확인하세요. 기준 환경은 영문 응답을 보내는 Vanilla Java 1.21.7입니다. 저장소의 자동 검사는 가상 블록과 모의 통신으로 진행하며, 실서버 빌드 호환성은 별도 확인이 필요합니다. [운영 가이드](controller.md)에서 지원 범위와 중단 조건을 확인하세요.
2. 복구를 시험한 백업, 월드와 리비전, 보호 구역, 변경 권한을 대조하세요. 일반 접속을 차단하고 플레이어를 모두 내보낸 다음 다른 편집 작업을 중단하세요. 물, 레드스톤, 엔티티, 조명 등 주변 영향도 확인하세요. 컨트롤러는 소유권 플러그인이나 백업 상태를 조회하지 않습니다.
3. [RCON](https://minecraft.wiki/w/Server.properties)은 비밀번호까지 평문으로 전송합니다. 방화벽으로 외부 접근부터 막고 서버의 비공개 `server.properties`에 `enable-rcon=true`, `rcon.port=25575`, `broadcast-rcon-to-ops=false`와 고유한 인쇄 가능 ASCII 비밀번호 `rcon.password`를 설정하세요. 인증은 유지합니다. 컨트롤러는 `127.0.0.1`로만 연결합니다. 원격 서버에는 인증된 암호화 터널을 사용하세요.
4. 빈 서버에서도 틱이 진행되도록 해당 빌드에서 지원하면 점검 중 `pause-when-empty-seconds=-1`로 설정하고 서버를 재시작하세요. 대상과 주변 청크가 모두 로드되어야 합니다. 예시 좌표라면 서버 콘솔의 `execute in minecraft:overworld run forceload query 24 -30`으로 강제 로드 상태를 확인하세요. 이미 생성하고 조사한 청크에 한해 필요하면 `execute in minecraft:overworld run forceload add 24 -30`을 실행하고 로드를 기다리세요. 인수는 블록 X와 Z입니다.

## 운영자가 승인하고 실행하기

운영자 전용 터미널에서 검토한 저장소를 사용하세요. 아래 빌드, 백업, 소유권 조사 ID와 보호 구역은 예시입니다. `--protect`는 시작을 포함하고 끝을 제외한 청크 좌표이며 여러 번 지정할 수 있습니다. 조사 결과 보호 구역이 없을 때만 대신 `--clear`를 사용하세요. `--limit`은 기본 16, 최대 128입니다. 포트가 다르면 `--port`로 지정하세요.

```sh
python -B -m mcagent run ../lamp-job --build vanilla-1.21.7 --backup backup-42 --protection claims-17 --protect -1 -1 1 1 --limit 1
```

1. 출력된 `Job SHA-256`을 미리보기와 대조하고 실제 대상, 전체 좌표, 재료, 정책, 만료 시각을 검토하세요. 작업은 준비 시점의 사본으로 고정됩니다.
2. 승인할 때만 화면의 `data merge storage mcagent:control ...` 한 줄을 **대상 서버 콘솔**에 입력하세요. 이 표시는 세이브에 남습니다. 복제, 복원, 재시작, 정책 변경 뒤에 재사용하지 마세요.
3. **운영자 터미널**에 `Ticket` 값 64자리만 붙여넣고 숨김 프롬프트에 RCON 비밀번호를 입력하세요. 비밀번호를 Codex, 명령줄 인수, 저장소에 넣지 마세요. 비공개 운영자 프로세스에서는 `MCAGENT_RCON_PASSWORD` 환경 변수도 지원합니다.
4. 컨트롤러가 전체 사전 검사를 마친 뒤 매번 승인 표시, 접속자 부재, 청크 로딩과 블록 상태를 조건으로 배치합니다. 각 결과를 즉시 읽고 2초 뒤 다시 연결해 전체 결과를 대조합니다. 지연된 물리 효과와 이용 가능 여부는 따로 검수하세요.
5. 완료, 취소, 비상 중단 시 **서버 콘솔**에서 아래 명령으로 승인을 철회하고 처리 중인 명령까지 끝났는지 확인하세요.

```text
data remove storage mcagent:control ticket
```

이번에 추가한 강제 로드만 `execute in minecraft:overworld run forceload remove 24 -30`처럼 해제하고 RCON과 일시 정지 설정을 원래대로 돌리세요. `python -B -m mcagent status`로 기록을 확인하고 별도 검수자가 실제 결과와 주변 영향을 확인한 뒤 아래 명령에서 `TICKET`을 실제 값으로 바꿔 종료하세요. 종료 기록은 서버 공개 권한을 부여하지 않습니다.

```sh
python -B -m mcagent close --revoked TICKET --outcome reviewed
```

### 개별 실행과 장애 대응

- 단계별 실행은 `run` 대신 같은 인수로 `prepare`를 실행하고 서버에 승인 표시를 설정한 뒤 `python -B -m mcagent probe`, `python -B -m mcagent apply --approve TICKET`, `python -B -m mcagent verify` 순으로 진행하세요. `probe`는 읽기 전용입니다. 이미 준비한 경우 `prepare`를 반복하지 마세요.
- 작업 기한은 30분입니다. 한 운영 계정에서 `~/.mcagent/ledger.sqlite3`을 보호하고 별도로 백업하세요. `status --ticket TICKET`으로 이전 작업도 확인할 수 있습니다. `prepared` 상태에서 취소하면 승인 철회 후 `close`에 `--outcome cancelled`를 지정합니다.
- 중단 후 `running`, `checking`, `held` 상태 또는 `UNKNOWN` 기록이 보이면 쓰기를 멈추고 승인을 철회하세요. 실제 블록과 기록을 대조하기 전에는 재시도하지 마세요. [복구 절차](safety-and-best-practices.md)에 따라 영향을 확인한 뒤 `--outcome reconciled`로 종료하세요. 쓰기 시도 기록이 있는 기준 리비전은 재사용할 수 없습니다.

## 서버 없이 계획 검토하기

Python 3.11 이상에서 아래 명령을 저장소 최상위 폴더에서 실행합니다. 첫 줄은 검증에 필요한 패키지를 설치합니다. 설치 후 두 검사는 네트워크나 게임 계정 없이 동작합니다.

```sh
python -m pip install -r requirements-check.txt
python -B tools/check_plan.py examples/sample-city-config.json
python -B -m unittest discover -s tests
```

예시에서는 `quay`가 부두 길을 먼저 준비합니다. 그다음 서로 떨어진 구역에서 `lamps`와 `market`을 동시에 진행할 수 있습니다. 마지막 `walk`는 전체 경로를 독립적으로 검수하는 작업입니다. 출력은 예정된 순서이며 실제 월드가 변경되었다는 뜻은 없습니다.

## Codex에 전달할 예시

```text
계획만 작성하세요. 서버 실행, 파일 변경, 봇 접속은 금지합니다.
AGENTS.md와 examples/sample-city-config.json을 읽고 여러 서브에이전트로 검토하세요.
운영 환경 담당은 배포에 필요한 정보 중 빠진 항목을, 계획 담당은 의존성과 보호 구역을,
월드 담당은 부두의 지형 위험과 실제 블록 좌표를 보고하세요.
결과를 모은 뒤 시장과 가로등을 각기 다른 담당에게 배정해 배치안을 받으세요.
독립 검수 담당은 두 작업의 충돌과 누락된 증거를 확인하고,
유지보수 담당은 플레이어가 바꾼 부분을 어떻게 보존할지 제안하세요.
모든 답변을 모아 작업 순서, 중단 조건, 실제 관측이 필요한 항목을 구분해 한국어로 알려주세요.
```

사용자 정의 역할을 지원하지 않는 환경에서는 [역할별 지시문](../examples/sample-agent-roles.md)을 직접 전달할 수 있습니다. 상위 세션에서 권한을 제한하세요. 오프라인 지형 작업과 실시간 배치가 섞인 도시 예시는 계획 검토 전용입니다.

## 운영 단계별 확인 사항

| 단계 | 확인할 내용 |
| --- | --- |
| [서버 준비](server-provisioning.md) | 배포판과 정확한 빌드, Java, 플러그인, 월드 경로, 약관 확인과 접근 정책을 기록합니다. |
| [구역 지정](plan-format.md) | X와 Z는 청크, 높이 Y는 블록 단위입니다. 시작값은 포함하고 끝값은 제외합니다. 시장의 X 청크 범위 -5부터 -1 미만은 블록 -80부터 -17까지입니다. |
| [맵 생성과 편집](external-generation.md) | 기준본을 보존하고 서버가 닫힌 복사본에만 한 작업자가 기록합니다. 기존 건축물과 소유권이 불명확한 구역을 보호합니다. |
| [동시 작업](coordination.md) | 작업 기한이 지나면 기존 작업자의 쓰기를 차단하고 실제 결과를 확인합니다. 응답이 없다는 이유로 보상이나 아이템을 다시 지급하지 않습니다. |
| [검수와 공개](verification.md) | 계획의 유효성과 실제 플레이 가능 여부를 구분합니다. 필수 증거가 없는 항목은 `unknown`으로 남기고 공개를 보류합니다. |
| [유지보수](maintenance.md) | 성능, 백업 시점, 변경 이력과 민원을 확인합니다. 플레이어가 수정한 곳은 자동 복구 대상에서 제외하고 검토합니다. |
| [장애 복구](safety-and-best-practices.md) | 추가 쓰기를 멈추고 복구 시 손실될 진행 상황을 확인합니다. 월드, 설정, 플러그인 데이터와 실행 버전을 같은 시점으로 맞춥니다. |

[배포 기록 예시](../examples/release-record.json)의 빈칸은 아직 확인하지 않은 값입니다. 예시를 복사하거나 검증을 통과해도 서버 실행 권한이 생기지 않습니다.
