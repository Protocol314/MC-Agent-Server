# MC Agent Server 한국어 시작 안내

[MC Agent Server v1.0.0](https://github.com/Protocol314/MC-Agent-Server/releases/tag/v1.0.0) · `python -B -m mcagent --version`으로 프로그램 버전을 확인하세요. `deploy`, `install`, `generate` 뒤의 `--version`은 마인크래프트 버전을 선택하는 옵션입니다.

[영문 README](../README.md) · [서버 유형별 예제](#서버-유형별-예제) · [역할별 지시문](../examples/sample-agent-roles.md)

**MC Agent Server로 도시·마을·서바이벌·퀘스트 등 다양한 마인크래프트 Java 서버를 설계하고 관리할 수 있습니다.** Codex 에이전트 6명이 작업 범위와 보호 구역을 검토합니다. 새 바닐라 서버에서는 설치, 맵 생성, 상태 감시와 예약 백업을 자동화할 수 있고, 기존 서버에서는 조사한 구역에 한해 블록 배치를 제안할 수 있습니다.

## 서버 유형별 예제

`python -B -m mcagent catalog`로 로컬 예제 목록을, `python -B -m mcagent catalog farmstead`로 공동 농장 터 설정을 확인하세요. [형식 2 안내](map-presets.md)에서 지원 단계를 구분합니다. 설계 전용 항목은 설치할 수 없습니다. 기존 예제의 승인 해시는 유지됩니다.

`python -B -m mcagent deploy examples/farmstead.json --dry-run`으로 동쪽 51×51 부지를 검토하세요. 작업 범위 2,601열과 가장자리의 보존 대상 1,495열을 구분합니다. 웹의 생성 면적과 디스크 계산 및 CLI의 `minimum_bytes`는 리전 파일의 최소 용량입니다. 임시 복사본과 백업에는 추가 공간이 필요합니다.

**비공개 시험용**(`trial`)으로 [공동 농장 터](../examples/farmstead.json), [항구 도시](../examples/harbor.json), [세 거점 도시](../examples/three_centers.json), [산비탈 마을](../examples/hillside.json), [구조물 없는 야생](../examples/wild_no_structures.json)을 선택할 수 있습니다. `--dry-run`에서 차단 사유와 통행 검사 결과를 확인하세요. [시험 기동 절차](map-presets.md#private-trials)는 운영자 전용입니다. 새 계정의 격리된 환경에서 검토한 해시와 EULA 동의에 `--private-trial`을 추가합니다. 실제 스폰, 출입구, 물길과 복구 여부를 확인하기 전에는 플레이어를 받지 마세요.

평화로움 모험 모드의 [갈림길 순례](../examples/forked_trail.json)는 필수 3곳 또는 6곳과 선택 최대 3곳, [회랑 미궁](../examples/courtyard_maze.json)은 방 7개와 분기 2개, [옥상 코스](../examples/roof_walk.json)는 표지 5곳과 계단 2곳을 갖춘 비공개 시험용 예제입니다. `python -B -m mcagent deploy examples/courtyard_maze.json --dry-run`에서 `markers`에 나온 발 좌표와 데이터팩 해시를 확인하세요. 노란 표지는 순서대로, 파란 표지는 선택해서 중앙 조명에서 몇 초간 멈춘 뒤 스폰으로 돌아옵니다. 보상, 전투 목표, 순간 이동, 파티별 공간은 없습니다. [코스 검증](map-presets.md#checking-a-course) 시 두 플레이어의 진행과 재접속, 백업 복구 후 진행 상태는 운영자가 따로 확인합니다.

| 서버 유형 | 예제 | 서버 없이 확인할 내용 |
| --- | --- | --- |
| 도시 | [강변 도시](../examples/city.json) | 도로, 주택, 시장, 성이 있는 1,024 × 1,024 맵 미리보기 |
| 마을 | [장터 마을](../examples/village.json) | 중앙을 보호하고 주변에 길과 집, 시장을 배치하는 128 × 128 맵 미리보기 |
| 서바이벌 | [자연 지형 서바이벌](../examples/survival.json) | 시드, 자연 지형과 구조물 생성 설정, 서바이벌 모드와 난이도 확인 |
| 퀘스트 | [유적 탐사](../examples/quest.json) | 표식 세 곳과 유적이 있는 256 × 256 모험 맵과 바닐라 발전 과제 데이터 팩 확인 |

네 가지 예제 모두 [새 바닐라 서버를 생성하고 비공개로 배포](#신규-서버-배포-예시)할 수 있습니다. 새 서버마다 운영 계정의 홈 디렉터리를 분리하세요. 기존 월드를 변경하려면 [작업 계획 검토](#서버-없이-계획-검토하기)부터 시작하세요. [서버 유형별 안내](server-types.md)에서 채광·자원 서버와 복합 서버의 검수 기준도 확인할 수 있습니다.

## 웹에서 맵 설계하기

[나만의 맵 설계](https://protocol314.github.io/MC-Agent-Server/?lang=ko#example)에서 생활·건축·탐험별로 예제 12개를 찾아보세요. 각 예제의 버전과 설정은 페이지를 닫기 전까지 별도로 유지됩니다. 기본값 복원은 현재 예제에만 적용됩니다. **JSON 불러오기**로 64 KiB 미만 파일을 브라우저에서 다시 편집할 수 있습니다.

모든 예제의 시드(`seed`)는 부호 있는 64비트 정수입니다. 백업 간격(`backup_hours`)은 1시간부터 168시간까지 설정할 수 있습니다. 기존 평지 예제 3종은 기본적으로 중앙 4청크를 보호합니다. 보호 범위를 바꾸기 전에 스폰과 필수 동선을 확인하세요. [비공개 시험 8종](map-presets.md#private-trials)은 직사각형 부지, 지구, 도로 연결, 경로, 지형 등 예제마다 다른 설정을 지원합니다.

- **도시·마을**은 한 변을 128블록부터 4,096블록까지 32블록 단위로 설정하세요. 산맥, 강, 도로, 주택, 시장, 성을 각각 선택하거나 모두 해제해 평지만 만들 수 있습니다.
- **서바이벌**은 바닐라가 자연 지형과 구조물을 생성합니다. 목록에서 난이도를 고르세요.
- **퀘스트**는 한 변을 256블록부터 4,096블록까지 32블록 단위로 바꿀 수 있습니다. 평화로움 난이도의 모험 모드와 [탐사 경로](#퀘스트-진행-방법)는 고정입니다.

**실시간 맵 미리보기**는 관리형 생성 규칙에 맞춰 지표면의 블록과 높이를 계산합니다. 시드는 브라우저에서만 처리합니다. 지도를 눌러 확대하고 드래그나 방향키로 이동하세요. +, -, Home 키로 확대, 축소, 전체 보기가 가능합니다. **중심부**로 큰 경계 안의 생성 구역을 확인하세요. 가까이 확대하면 **청크 경계**로 16블록 격자를 표시할 수 있습니다.

한 축에서 최대 512개 지점을 계산하고 확대하면 다시 표본을 뽑습니다. 좌표, 배율, 계산 해상도를 확인하세요. 색과 음영은 지표면을 나타냅니다. 건물 내부, 실제 플레이와 서버 기동은 따로 검증합니다. 버전과 백업 간격은 배치에 영향을 주지 않습니다. 자연 지형과 한도를 초과한 대형 구역은 계획도로 표시합니다.

**원본과 비교**를 확인하고 화면에 나온 이름으로 JSON을 저장소 최상위 폴더에 저장하세요. 설정을 바꿀 때마다 `--dry-run` 명령을 다시 실행하고 새 `city_sha256`을 검토하세요. `.review.json`은 다시 편집할 수 있는 검토용 파일입니다. 검토 전용 설정에는 배포 명령을 표시하지 않습니다. 잘못된 입력은 수정할 때까지 복사와 다운로드가 차단됩니다.

시드 잠금으로 무작위 변경을 막을 수 있습니다. 지도 아래의 지점 목록을 누르면 해당 발 좌표로 확대합니다. [편집기 검증 기록](map-presets.md#browser-verification)에는 기본 관리형 108개와 비공개 시험 216개의 정적 조합, 한·영 화면 크기별 검사와 갱신 시간 측정 조건을 정리했습니다. 실제 서버의 성능은 별도 검증이 필요합니다.

**이동 경계와 용량**은 [시험 및 복구 안내](generation-trials.md)에서 확인하세요. 형식 2에서는 1.21.9 이상, 중심 [0, 0], 한 변 10,000블록인 경우에만 새 비공개 서버의 세 차원에 같은 경계를 적용합니다. 서버 시작 시 지름을 다시 검사합니다. 실제 중심, 포털 이동, 접속과 복원은 운영자가 확인해야 합니다. 다른 경계는 검토용입니다. 8,192블록 실험은 메모리에서만 검증했고 운영 생성 한도는 4,096블록입니다.

설치 전 `disk_budget`에서 후보·백업·복구 사본과 임시 파일을 포함한 여유 공간을 확인하세요. 리전 작업이 중단되면 처음에 검토한 설정으로 재검사합니다. 원본 또는 승인 결과와 다른 내용이 발견되면 격리합니다. 보류 표시를 임의로 지우거나 원본을 덮어쓰지 마세요. `status`와 `daemon status`의 `backup_schedule`에서 마지막 성공, 다음 예정, 지연과 점검 필요 여부를 확인합니다. 접속자가 있어 지연되면 빈 시간대를 예약하세요.

## 서버 운영 설계와 모의 실행

[서버 운영 설계](https://protocol314.github.io/MC-Agent-Server/?lang=ko#scenarios)에서 생활·건축·탐험·경쟁·복합 필터로 24개 설계를 고릅니다. 기존 관리형 4개, 비공개 시험 8개와 합쳐 후보는 36개입니다. **운영 설계 24개는 검토 전용**입니다. 게임 버전과 Paper·Velocity·모드팩은 검증할 대상입니다. 실제 플러그인, 프록시, 월드, 계정이나 재화를 변경하지 않습니다.

1. 시나리오를 선택하고 팀 인원, 필지 너비, 교체 주기 등을 조절합니다. 저장한 `.review.json` 파일은 같은 영역의 **설계 불러오기**로 다시 편집합니다. 파일은 64 KiB 미만이어야 합니다. 맵 설정, Plan v1 작업 파일과 구별하세요.
2. 아래 예제나 저장한 파일을 검사합니다. `ops-rehearse`는 가상 참가자로 메모리에서 이벤트를 재전송합니다. 허브에서는 권한 회수, 이동 실패와 원복을, 점령전에서는 팀 균형, 중단·재개와 중복 지급 방지를 연습합니다. `sample_open`에 나오는 빌드와 식별값은 연습용입니다.
3. 실제 서버와 연동하려면 운영자가 해당 환경에서 기동, 다중 사용자 플레이, 복구를 각각 확인합니다. 보유한 증거를 [운영 기록 절차](operations.md)에 따라 별도로 관리하세요.

```sh
python -B -m mcagent designs
python -B -m mcagent design-check examples/designs/build_hub.review.json
python -B -m mcagent ops-rehearse examples/designs/build_hub.review.json
python -B -m mcagent ops-rehearse examples/designs/capture.review.json
```

### 운영자 전용 기록

비공개 계정과 터미널을 사용합니다. `ops trial_a EVENT.json --dry-run`을 `python -B -m mcagent` 뒤에 붙여 변경을 먼저 검토합니다. 실제로 로컬 기록을 남길 때만 `--dry-run`을 `--approve OPS_SHA256`으로 바꾸고 방금 확인한 `ops_sha256`을 씁니다. 입력 변경이나 다른 이벤트가 먼저 기록되면 새 검토값을 받아야 합니다. 같은 이벤트 재전송은 이전 영수증을 반환합니다. 현재 상태는 `python -B -m mcagent ops-status trial_a`로 확인합니다.

- **필지**는 블록 단위로 시작 좌표를 포함하고 끝 좌표를 제외합니다. 보호지와 공용 도로를 비워 두고, 확장할 때는 기존 필지와 변을 공유합니다. `ops-status trial_a --access quay p2`로 방문·편집 여부를 확인합니다.
- **회차**는 참가 자격과 귀환지, 원본을 고정합니다. 동시 완료와 재접속에도 회차·목표·수령자별 지급 의사를 한 번 기록합니다. 불명확한 결과는 보류하고 외부 자료를 대조해 지급 또는 취소를 기록합니다. 자동 지급은 없습니다.
- **월드 이동과 교체**는 영구 본거지 1곳과 채집지 1곳을 기준으로 검토합니다. 예고 후 신규 이동을 잠그고 대피와 진행 중인 이동을 확인합니다. 본거지·채집지·플레이어 상태·인벤토리·귀환지·연동 저장소를 함께 백업합니다. 원복 후 전부 대조하기 전에는 잠금을 유지합니다.
- **기동 근거**는 `python -B -m mcagent ops-pack PACK_FOLDER PROBE.json`으로 비공개 모드팩 설치 파일과 기동 보고서를 대조합니다. 게임·Java·로더 빌드와 콘텐츠·연동 구성·기능별로 구분합니다. 다른 조합으로 결과를 옮기거나 설계를 자동 공개하지 않습니다.
- **보관**은 사용자 홈의 `.mcagent/operations/records.sqlite3`에서 이뤄집니다. 운영 기록은 저장소와 채팅에 올리지 마세요. 이름과 실제 사용자 ID 대신 `p1` 같은 임시 번호를 씁니다. 사본과 대응표는 분리 보관하고 필요한 기간만 유지합니다. 기록이 손상되면 쓰기를 중단하고 기존 기록과 백업, 외부 증거를 대조합니다. 검토값은 인증 수단이 아닙니다.
- **직전 상태**는 두 번째 변경부터 같은 폴더의 `previous.sqlite3`에 함께 기록합니다. `python -B -m mcagent ops-status trial_a --previous`로 직전 기록을 조회하세요. 두 파일의 영수증이 맞지 않으면 현재 권한 확인과 기록을 중단합니다. 두 파일과 SQLite 부속 파일을 모두 보존하세요. 직전 사본은 대조용이며 별도 장치의 백업도 필요합니다.

## 버전 선택

도시·마을·서바이벌·퀘스트 예제의 기본 버전은 **26.4.1**입니다. 네 유형 모두 아래 27개 버전 중 하나를 선택할 수 있습니다. 자동 검사는 메모리에서 만든 청크와 모의 응답으로 진행합니다. 실제 기동, 플레이와 복원은 운영자가 비공개 환경에서 별도로 검증해야 합니다.

| 바닐라 자바 에디션 | 필요한 Java | 상태 확인 |
| --- | --- | --- |
| 1.19.4, 1.20\~1.20.2 | 17 이상 | 게임 시간 변화로 초당 틱 수 추정 |
| 1.20.3\~1.20.4 | 17 이상 | 틱 시간 및 백분위수 |
| 1.20.5\~1.20.6, 1.21\~1.21.11 | 21 이상 | 틱 시간 및 백분위수 |
| 26.1, 26.1.1, 26.1.2, 26.2, 26.3, 26.4, 26.4.1 | 25 이상 | 틱 시간 및 백분위수 |

[전체 정식판별 Java·DataVersion·프로토콜 대조표](server-provisioning.md#managed-versions)는 2026년 12월 20일 기준입니다. 로드된 청크를 확인하는 명령이 [1.19.4](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-19-4)부터 제공되므로 그보다 오래된 버전은 지원 범위에서 제외했습니다. 26.1\~26.4.1은 모두 Java 25 이상이 필요합니다. 스냅샷, `latest` 및 다른 배포판의 자동 설치는 지원하지 않습니다.

설정 JSON에 `"minecraft_version": "1.20.1"`처럼 정확한 버전을 지정하세요. 서바이벌과 퀘스트는 이 필드가 필수입니다. `deploy`와 `generate`에서 `--version`을 쓰면 원본 파일을 수정하지 않고 그 명령에만 지정한 버전을 우선 적용합니다. 아래에서 한 줄을 골라 미리 본 뒤 배포·재개 명령에도 같은 옵션을 붙이세요. 버전이 바뀌면 `city_sha256`도 달라집니다.

```sh
python -B -m mcagent deploy examples/city.json --version 1.20.1 --dry-run
python -B -m mcagent deploy examples/village.json --version 26.1.2 --dry-run
python -B -m mcagent deploy examples/survival.json --version 1.20.1 --dry-run
python -B -m mcagent deploy examples/quest.json --version 26.3 --dry-run
```

- 버전이 없는 예전 도시·마을 파일은 1.21.7로 해석하며 기존 해시를 유지합니다. 작업을 이어갈 때는 당시 검토한 원본을 사용하세요. 기존 월드를 자동 변환하지 않습니다. 다른 버전으로 새로 설치할 때는 운영 계정의 홈을 분리하세요.
- 단독 설치의 기본값은 26.4.1입니다. `python -B -m mcagent install --version 1.20.1 --dry-run`처럼 도시와 같은 버전을 지정하세요. 1.21.7 설치를 재개할 때도 `--version 1.21.7`을 붙이세요. 버전 기록이 없는 기존 백업은 1.21.7 전용이며 다른 버전의 백업은 복원할 수 없습니다. Alpine Linux ARM64에서 Java 17을 쓸 때는 설치된 Java를 `JAVA_HOME`으로 지정하세요.
- `health_probe`가 `gametime`이면 약 1초 간격으로 게임 시간을 확인해 `estimated_tps`를 계산합니다. 18\~22 범위를 벗어나면 자동 작업을 보류합니다. 개별 틱 지연 시간인 `mspt`와 `p95_mspt`는 측정할 수 없어 `null`입니다. 1.20.3부터는 `tick_query`로 직접 확인합니다.

## 기존 멀티플레이 모드팩 확인

CurseForge 또는 Modrinth에서 받은 파일을 저장소 밖에 두고 해당하는 명령을 실행하세요. 압축을 풀거나 모드를 실행하거나 다운로드하지 않습니다.

```sh
python -B -m mcagent modpack ../pack.zip
python -B -m mcagent modpack ../pack.mrpack
```

최상위에 `manifest.json` 또는 `modrinth.index.json` 하나가 있는 v1 형식에서 Forge, NeoForge, Fabric, Quilt 중 로더 하나를 확인합니다. 압축 파일이 256 MiB를 넘으면 해당 JSON을 직접 지정하세요. JSON은 최대 4 MiB까지 읽습니다.

- `minecraft_version`, `loader`, `loader_version`은 모드팩에서 지정한 버전입니다. 오래된 미지원 게임 버전도 이 정보는 확인할 수 있습니다.
- `vanilla_profile`과 `vanilla_java_minimum`은 바닐라 기준입니다. `managed_modpack_install: false`는 바닐라 관리 대상에서 제외된다는 뜻입니다. 모드팩 파일은 아래 전용 명령으로 설치하세요.
- 모드 월드에는 바닐라 서버 설치·생성·배포 명령을 사용하지 마세요. 기존 서버의 블록 배치는 아래 예제로 연습하고, 실사용 전 비공개 복사본에서 영문 명령 응답, 블록 상태, 소유권 보호, 백업과 모드의 영향을 검증하세요.

## 모드팩 자동 설치와 호환성 검사

신뢰하는 서버용 모드팩 원본을 준비하고 팩 형식에 맞는 한 줄을 선택하세요. `--with-runtime`을 붙이면 전용 Java와 팩에서 지정한 모드 로더까지 설치합니다. 모드와 지원하는 설정 파일만 설치하려면 양쪽 명령에서 이 옵션을 빼세요. 미리보기는 다운로드하거나 파일을 쓰지 않습니다.

```sh
python -B -m mcagent modpack-install ../pack.mrpack ../modded-server --with-runtime --dry-run
python -B -m mcagent modpack-install ../pack.zip ../modded-server --with-runtime --dry-run
```

- 저장소와 `~/.mcagent` 밖에 있는 기존 상위 폴더 아래에 새 폴더 이름을 지정하세요. 기존 서버 폴더를 덮어쓰지 않습니다. 압축을 푼 JSON만으로는 설치할 수 없습니다.
- `downloads`, `curseforge_files`, `overrides`, `skipped`, `blockers`를 확인하세요. `runtime_plan`에서 Java 후보와 로더, 게임 다운로드 경로를 검토하세요. 미리보기는 `mods_checked: false`로 표시합니다. 실제 JAR 검사는 파일을 받은 후에 진행합니다.
- 선택 항목도 받으려면 미리보기와 설치 양쪽에 `--include-optional`을 추가하세요. 서버 미지원 항목과 명시적인 Fabric·Quilt 클라이언트 전용 모드는 제외합니다.
- [Modrinth](https://support.modrinth.com/en/articles/8802351-modrinth-modpack-format-mrpack)는 공식 CDN의 파일 크기와 SHA-512·SHA-1을 대조합니다. 일반 설정 위에 `server-overrides`를 적용합니다.
- [CurseForge](https://docs.curseforge.com/rest-api/)는 운영자 전용 터미널에 환경 변수 `CURSEFORGE_API_KEY`를 설정해야 다운로드할 수 있습니다. 키를 채팅이나 명령 인수, 저장소에 남기지 마세요. 공식 API가 제공하는 배포 허용 파일만 받고 크기와 SHA-1을 대조합니다. 배포 제한이나 해시 불일치가 있으면 중단합니다.

검토한 운영자는 같은 명령의 `--dry-run`을 `--approve PACK_SHA256`으로 바꾸고 `PACK_SHA256` 자리에 미리보기의 `pack_sha256`을 입력하세요. 원본, 경로, Java, 선택 옵션이 달라지면 다시 미리 봐야 합니다.

```sh
python -B -m mcagent modpack-install ../pack.mrpack ../modded-server --with-runtime --approve PACK_SHA256
```

임시 폴더에서 다운로드와 호환성 검사를 마친 뒤 차단 항목이 없으면 새 폴더에 모드, 지원하는 설정과 스크립트, 파일별 해시를 담은 `mcagent-pack.json`을 남깁니다. 설치할 수 없는 구성 파일이 `skipped`에 있으면 사용 전에 확인하세요. 설치 단계에서 게임을 실행하거나 약관에 동의하지 않습니다.

### Java와 모드 로더 자동 설치

- [지원하는 게임 버전](server-provisioning.md#managed-versions)에서 **1.19.4\~1.20.4는 Java 17, 1.20.5\~1.21.11은 Java 21, 26.1\~26.4.1은 Java 25**부터 검사합니다. 미리 검토한 17·21·25 중 모드 선언 검사에 통과한 가장 낮은 버전을 선택합니다. 팩 설명에 특정 Java가 필요하다고 적혀 있다면 양쪽 명령에 `--java 21`처럼 지정하세요. 조건에 맞는 후보가 없으면 중단합니다. 선언만으로 판단하기 어려운 항목은 `warnings`를 확인하세요.
- 운영체제와 CPU에 맞는 Temurin 배포본과 Mojang 서버 파일의 SHA-256을 대조합니다. Java는 `.mcagent-runtime/` 안에만 설치합니다. 시스템 Java와 `JAVA_HOME`은 그대로 유지합니다. 지원하지 않는 게임 버전이나 플랫폼에서는 모드 파일 설치와 오프라인 검사를 이용하세요.
- [Fabric](https://fabricmc.net/use/server/)과 [Quilt](https://quiltmc.org/en/install/server/)는 고정한 공식 설치 프로그램의 해시를, [Forge](https://files.minecraftforge.net/)와 [NeoForge](https://docs.neoforged.net/user/docs/server/)는 공식 Maven의 SHA-256과 설치 파일 내부의 게임·로더 버전을 확인합니다. 팩이 지정한 조합이 실제로 배포되어 있어야 합니다. 파일이나 해시가 없거나 설치 구조가 맞지 않으면 중단합니다.
- 지원 범위에서 Forge는 1.20.5와 1.21.2를 제외하며, NeoForge는 1.20.1부터 지원합니다. 1.20.1용 NeoForge는 CurseForge의 `neoforge-1.20.1-47.1.106`과 Modrinth의 `47.1.106` 표기를 같은 버전으로 인식합니다.
- 공식 로더 설치 프로그램은 모드와 분리된 폴더에서 실행되며 추가 라이브러리를 받을 수 있습니다. 팩에 포함된 실행 스크립트는 사용하지 않습니다. 설치 결과에서 `java_installed`, `loader_installed`, 선택된 `java`와 설치 폴더 기준 실행 경로·인수인 `runtime.java`, `runtime.launch_args`를 확인하세요. **설치 시 출력된 `installation_sha256`은 검증용으로 따로 보관하세요.**
- **비밀 정보가 없는 일회용 가상 머신이나 격리된 저권한 계정을 사용하세요.** 설치 프로그램과 모드는 해당 계정 권한으로 파일과 네트워크에 접근하고 다른 포트를 열 수 있습니다. 임시 복사본과 로컬 포트 설정만으로 운영체제까지 격리되지는 않습니다.

### 복사본으로 실제 기동 검사하기

`--with-runtime`으로 설치한 직후 운영자 전용 터미널에서 진행하세요. 모드만 설치했거나 이미 기동한 폴더라면 새 경로에 다시 설치하세요.

```sh
python -B -m mcagent modpack-verify ../modded-server --dry-run
```

미리보기는 Java를 실행하지 않고 설치 기록과 파일 목록, 해시, Java 및 로더 실행 인수를 확인합니다. 설치 기록은 서명되어 있지 않으므로 `installation_sha256`이 따로 보관한 값과 다르면 중단하세요. `copy_bytes` 외에 월드 생성에 필요한 여유 공간도 확보하세요. 기본 설정은 `--port 25565 --memory-mb 4096 --timeout 300`입니다. 사용할 수 있는 로컬 포트, 최대 힙 용량(MiB), 기동 제한 시간(초)을 바꾸려면 두 명령에 동일하게 지정하세요.

운영자가 팩의 코드를 검토하고 [Minecraft 이용 약관](https://www.minecraft.net/en-us/eula)에 동의한 경우에만 아래 명령을 실행하세요. `VERIFY_SHA256` 자리에 기동 미리보기의 `verify_sha256`을 입력하세요. 설치용 승인 값으로는 기동할 수 없습니다.

```sh
python -B -m mcagent modpack-verify ../modded-server --approve VERIFY_SHA256 --accept-eula
```

임시 복사본을 다시 검증하고 그 안에만 약관 동의를 기록합니다. 서버는 온라인 인증, 빈 접속 허용 목록, `127.0.0.1` 바인딩, 원격 관리 비활성화 설정으로 시작하며 임시 월드를 생성할 수 있습니다. 서버 스레드의 `Done` 메시지와 해당 JVM의 로컬 포트 수신을 함께 확인한 뒤 표준 입력으로 `stop`을 전송합니다. 60초 내 정상 종료해야 하며 프로세스 확인 실패, 충돌 보고서, 치명적인 오류, 시간 초과가 있으면 통과하지 못합니다.

`runtime_verified: true`는 이번 기동과 종료가 확인됐다는 뜻입니다. 접속, 플레이, 추가 지형 생성과 재시작은 따로 시험하세요. 검사 후 임시 파일은 정리되며 설치 원본에는 약관 동의가 남지 않습니다. 중간에 강제 종료됐다면 남아 있는 프로세스와 `.mcagent-probe-*` 폴더를 확인하세요.

### 기존 서버의 로그 분석하기

```sh
python -B -m mcagent modpack-log ../server/logs/latest.log
```

32 MiB 이하의 일반 텍스트 콘솔 로그, 디버그 로그 또는 충돌 보고서 한 개를 오프라인으로 검사합니다. 기동 검사에서도 같은 분석기로 콘솔, 최신 로그, 디버그 로그와 충돌 보고서를 살펴봅니다. 믹스인 적용·주입 실패, 의존성 오류, 클라이언트 전용 클래스, Java 버전 불일치와 메모리 부족 등을 분류하고 덮어쓰기 충돌 등의 경고를 구분합니다. `mod_ids`와 `mixin_configs`는 원인을 추적할 단서입니다. 로그 원문은 공유하지 마세요. 로그만으로는 `Done`이 있어도 `runtime_verified`가 항상 `false`입니다. 누락된 로그나 비표준 형식의 오류는 감지하지 못할 수 있습니다.

### 이미 설치된 모드끼리 검사하기

첫 번째 명령은 팩에서 게임과 로더 버전을 읽고, 두 번째 명령은 직접 지정한 버전을 사용합니다. 두 명령 모두 지정한 `mods` 폴더의 JAR을 실행하지 않고 검사합니다. 원본 팩의 전체 파일 목록과 대조하는 명령은 아닙니다.

```sh
python -B -m mcagent modpack-check ../modded-server/mods --pack ../pack.mrpack --java 21
python -B -m mcagent modpack-check ../server/mods --minecraft 1.20.1 --loader forge --loader-version 47.2.0 --java 17
```

Fabric·Quilt·Forge·NeoForge의 선언 정보를 읽어 필수 모드 누락, 버전 불일치, 중복 ID, 명시적 충돌과 로드 순환을 검사합니다. `blockers`가 있으면 종료 코드 2로 설치를 중단합니다. 선택 모듈, 권장 의존성, 해석할 수 없는 조건 등은 `warnings`로 보고합니다. 정적 검사에 통과해도 `runtime_verified`는 `false`입니다. 실제 기동 검사는 위의 `modpack-verify`를 사용하세요. [지원 경로와 크기 제한, 실패 시 복구 안내](modpacks.md)를 참고하세요.

## 클론한 뒤 바로 시작하기

Git과 Python 3.11 이상이 설치된 PC에서 실행하세요.

```sh
git clone https://github.com/Protocol314/MC-Agent-Server.git
cd MC-Agent-Server
python -m pip install -r requirements-check.txt
```

아래는 도시 예제입니다. 채팅과 명령의 `examples/city.json`을 선택한 예제나 [웹에서 편집한 파일](#웹에서-맵-설계하기)의 경로로 바꾸세요. 버전을 따로 지정했다면 같은 `--version` 옵션도 전달하세요.

Codex에서 `MC-Agent-Server` 폴더를 열고 [프로젝트 스킬](../.agents/skills/mc-server/SKILL.md)과 [역할 6개](../.codex/agents/)를 확인한 뒤 채팅에 입력하세요. 별도로 복사할 필요가 없습니다.

```text
$mc-server로 프로젝트 에이전트 6명과 examples/city.json을 검토하세요.
--dry-run으로만 확인하고 city_sha256, 생성 대상과 보호 청크 수, 가용 자원,
배포를 막는 문제를 알려주세요. 서버를 설치하거나 시작하지 마세요.
```

## 신규 서버 배포 예시

서버를 설치할 PC에서 웹 편집기의 미리보기 명령이나 아래 예제 중 한 줄을 실행하세요. [버전 선택](#버전-선택)에서 이미 미리 봤다면 해당 파일과 버전을 그대로 사용하세요. 미리보기는 서버를 설치하거나 월드를 만들지 않습니다.

```sh
python -B -m mcagent deploy examples/city.json --dry-run
python -B -m mcagent deploy examples/village.json --dry-run
python -B -m mcagent deploy examples/survival.json --dry-run
python -B -m mcagent deploy examples/quest.json --dry-run
```

모든 유형에서 `version`, `java_source`, `capacity`와 `blockers`를 확인하세요. 게임과 RCON에 각각 빈 포트가 필요하며 최소 여유 디스크는 4 GiB, 가용 메모리는 2 GiB입니다. 백업 공간을 별도로 준비하세요. 아래는 기본 예제 기준이며 맵 크기에 따라 생성 청크 수가 달라집니다.

- **도시·마을**은 새 평지 월드에 각각 4,092청크와 60청크를 생성하고 중앙 4청크를 보호합니다. `features`에서 `mountains`, `river`, `roads`, `houses`, `market`, `castle` 중 원하는 항목만 선택합니다.
- **서바이벌**은 `server_type`이 `survival`입니다. 시드 42로 바닐라가 자연 지형과 구조물을 생성하므로 오프라인 생성 청크 수는 0입니다. `size`, `features`, `protected_chunks`는 생략하세요. `difficulty`에는 `peaceful`, `easy`, `normal`(기본값), `hard` 중 하나를 지정합니다.
- **퀘스트**는 `server_type`이 `quest`입니다. 중앙 4청크를 보호하고 252청크를 생성합니다. `features`는 `mountains`, `roads`, `quest_route` 세 가지를 유지하세요. 경로를 지나는 청크(X=1부터 7, Z=-1과 0)는 보호 구역에서 제외하세요.

서바이벌과 퀘스트 예제의 백업 간격은 12시간입니다. 미리보기에서 `server_properties`로 게임 모드와 난이도를 확인하세요. 퀘스트는 `quest_pack`에서 데이터 팩과 해시도 확인하세요.

### 운영자 전용 배포

`blockers`가 비어 있고 설계를 승인한 운영자가 [마인크래프트 약관](https://www.minecraft.net/en-us/eula)에 동의한 경우에만 전용 터미널에서 실행하세요. 미리보기의 `--dry-run`을 `--approve CITY_SHA256 --accept-eula`로 바꾸고 `CITY_SHA256`에 해당 미리보기의 `city_sha256` 64자리를 넣으세요. 파일, 버전, 포트가 바뀌면 다시 검토하세요.

예를 들어 [버전 선택](#버전-선택)에서 서바이벌 1.20.1 또는 퀘스트 26.3을 검토했다면 아래에서 일치하는 명령 하나만 사용하세요.

```sh
python -B -m mcagent deploy examples/survival.json --version 1.20.1 --approve CITY_SHA256 --accept-eula
python -B -m mcagent deploy examples/quest.json --version 26.3 --approve CITY_SHA256 --accept-eula
```

`~/.mcagent/managed`에 로컬 전용 서버를 설치하고 호환 Java가 없으면 전용 JRE를 받습니다. 서버마다 별도 운영 계정의 홈을 사용하세요. 포트만 바꿔서는 같은 홈에 다른 서버를 설치할 수 없습니다. 서버와 RCON의 외부 접근을 차단하고 운영 폴더를 비공개로 유지하세요.

### 퀘스트 진행 방법

바닐라 발전 과제는 플레이어별로 기록합니다. NPC나 보상은 제공하지 않습니다. 서버를 공개하기 전에 일반 플레이어 권한으로 직접 확인하세요.

1. **동쪽 길**은 자동으로 시작합니다. 오버월드에서 Z=0, Y=65인 길을 따라 동쪽(+X)으로 이동하세요.
2. **태양의 문**은 표식 세 곳(X=24, 56, 88)과 유적(X=104)을 모두 방문하면 달성합니다. 순서는 자유입니다. 각 지점에서 X와 Z가 목표 좌표에서 각각 3블록 이내이고 Y가 65부터 67인 곳에 1초에서 2초 정도 머무세요.
3. **귀환**은 태양의 문을 달성한 뒤 원점으로 돌아와 잠시 멈추면 달성합니다. X와 Z는 각각 -8부터 8, Y는 65부터 67 사이여야 합니다.

### 운영과 복원

- 서바이벌과 퀘스트는 처음부터 `deploy`를 사용하세요. 도시·마을만 `install --version 26.4.1 --accept-eula --seed 42`, `generate examples/city.json --approve CITY_SHA256`, `start`, `daemon` 순으로 분리할 수 있습니다. 각 명령 앞에 `python -B -m mcagent`를 붙입니다. 생성이 중단되면 같은 파일과 버전, 승인 값으로 다시 배포해 검증한 구역부터 이어가세요.
- 1.21.9부터 스폰 정보 형식이 바뀌었습니다. 26.1부터는 오버월드와 월드 생성 설정의 저장 경로가 달라집니다. 26.3은 블록 상태 키로 `id`와 `properties`를 사용하며, 26.4부터는 청크의 `Status`가 `status`로 바뀌고 `noise_biomes`가 추가됩니다. [버전별 저장 형식](external-generation.md)을 확인하세요.
- 1.21.9 이상 지원 버전에서는 최초 교차로 검사에 필요하면 접속자가 없는 상태로 (0, 0) 청크를 임시 강제 로드하고 직접 추가한 경우에만 해제합니다. 응답이 불명확하면 복구 전에 강제 로드 상태를 확인하세요.
- `backup`은 플레이어가 없는 서버를 정지하고 복사한 뒤 원래 실행 상태로 되돌립니다. `status`에서 최근 백업 ID를 확인하세요. 같은 서버 유형과 버전의 백업을 고르세요. **퀘스트는 데이터 팩이 포함된 생성 완료 백업만 복원할 수 있습니다.** 생성 전 빈 평지 백업은 복원 대상에서 제외됩니다.
- 복원할 때는 등록한 자동 복구 작업을 대조하고 `unwatch`로 철회한 뒤 `stop`과 `restore BACKUP_ID`를 차례로 실행하세요. 복원된 서버는 정지 상태입니다. 복원 결과를 확인하고 `start`로 기동하세요.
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

1. 운영 권한이 있는 비공개 테스트 복사본에서 먼저 확인하세요. 기준 환경은 영문 응답을 보내는 Vanilla Java 1.19.4\~1.21.11과 26.1\~26.4.1입니다. `--build`는 운영자가 입력하는 식별자이며 서버 버전을 자동으로 확인하지 않습니다. [운영 가이드](controller.md)에서 지원 범위와 중단 조건을 확인하세요.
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

[산길 조명](../examples/survival-plan.json)과 [유적 탐사 경로](../examples/quest-plan.json)는 기존 월드용 Plan v1 검토 예제입니다. 이 파일에서 `server_type`은 계획의 용도만 표시합니다. 새 서버 배포에는 [서버 유형별 예제](#서버-유형별-예제)를 사용하세요.

Python 3.11 이상에서 아래 명령을 저장소 최상위 폴더에서 실행합니다. 첫 줄은 검증에 필요한 패키지를 설치합니다. 설치 후 검사는 네트워크나 게임 계정 없이 동작합니다.

```sh
python -m pip install -r requirements-check.txt
python -B tools/check_plan.py examples/sample-city-config.json
python -B tools/check_plan.py examples/survival-plan.json
python -B tools/check_plan.py examples/quest-plan.json
python -B -m unittest discover -s tests
```

도시 계획에서는 `quay`가 부두 길을 먼저 준비합니다. 서로 떨어진 구역에서 `lamps`와 `market`을 동시에 진행한 뒤 `walk`에서 전체 경로를 검수합니다. 서바이벌은 조명 배치 후 보호 구역을 확인하고, 퀘스트는 표식 배치 후 왕복 경로를 검수하는 순서입니다. 출력은 예정된 순서이며 실제 월드에는 아무것도 배치하지 않습니다.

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
