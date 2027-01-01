# MC Agent Server 한국어 시작 안내

[MC Agent Server v1.0.0](https://github.com/Protocol314/MC-Agent-Server/releases/tag/v1.0.0) · `python -B -m mcagent --version`으로 프로그램 버전을 확인하세요. `deploy`, `install`, `generate` 뒤의 `--version`은 마인크래프트 버전을 선택하는 옵션입니다.

[영문 README](../README.md) · [서버 유형별 예제](#서버-유형별-예제) · [역할별 지시문](../examples/sample-agent-roles.md)

**MC Agent Server로 도시·마을·서바이벌·퀘스트 등 다양한 마인크래프트 Java 서버를 설계하고 관리할 수 있습니다.** Codex 에이전트 6명이 작업 범위와 보호 구역을 검토합니다. 새 바닐라 서버에서는 설치, 맵 생성, 상태 감시와 예약 백업을 자동화할 수 있고, 기존 서버에서는 조사한 구역에 한해 블록 배치를 제안할 수 있습니다.

## 서버 유형별 예제

바닐라 서버로 생성하고 배포할 수 있는 예제는 **36개**입니다. `python -B -m mcagent catalog`로 전체 목록을, `python -B -m mcagent catalog farmstead`로 공동 농장 터 설정을 확인하세요. 기존 12개 파일의 승인 해시는 유지됩니다. [추가 게임 유형 24개](#바닐라-시나리오-24개)는 단일 월드용 데이터팩을 함께 설치합니다. 플러그인·모드·프록시가 필요하면 [외부 기능 자동 설치](#외부-기능-자동-설치)를 선택하세요.

`python -B -m mcagent deploy examples/farmstead.json --dry-run`으로 동쪽 51×51 부지를 검토하세요. 작업 범위 2,601열과 가장자리의 보존 대상 1,495열을 구분합니다. 웹의 생성 면적과 디스크 계산 및 CLI의 `minimum_bytes`는 리전 파일의 최소 용량입니다. 임시 복사본과 백업에는 추가 공간이 필요합니다.

**일반 배포 예제**로 [공동 농장 터](../examples/farmstead.json), [항구 도시](../examples/harbor.json), [세 거점 도시](../examples/three_centers.json), [산비탈 마을](../examples/hillside.json), [구조물 없는 야생](../examples/wild_no_structures.json)을 선택할 수 있습니다. `--dry-run`에서 차단 사유와 통행 검사 결과를 확인하세요. [기본 배포 절차](map-presets.md#managed-maps)를 따르세요. 시험용 플래그 없이 같은 설정의 검토 해시와 EULA 동의로 배포합니다. 기존 스크립트의 `--private-trial`도 허용합니다. 실제 스폰과 물길, 출입구와 복구를 검증한 뒤 플레이어를 받으세요.

평화로움 모험 모드의 [갈림길 순례](../examples/forked_trail.json)는 필수 3곳 또는 6곳과 선택 최대 3곳, [회랑 미궁](../examples/courtyard_maze.json)은 방 7개와 분기 2개, [옥상 코스](../examples/roof_walk.json)는 표지 5곳과 계단 2곳을 갖춘 관리형 예제입니다. `python -B -m mcagent deploy examples/courtyard_maze.json --dry-run`에서 `markers`에 나온 발 좌표와 데이터팩 해시를 확인하세요. 노란 표지는 순서대로, 파란 표지는 선택해서 중앙 조명에서 몇 초간 멈춘 뒤 스폰으로 돌아옵니다. 보상, 전투 목표, 순간 이동, 파티별 공간은 없습니다. [코스 검증](map-presets.md#checking-a-course) 시 두 플레이어의 진행과 재접속, 백업 복구 후 진행 상태는 운영자가 따로 확인합니다.

| 서버 유형 | 예제 | 서버 없이 확인할 내용 |
| --- | --- | --- |
| 도시 | [강변 도시](../examples/city.json) | 도로, 주택, 시장, 성이 있는 1,024 × 1,024 맵 미리보기 |
| 마을 | [장터 마을](../examples/village.json) | 중앙을 보호하고 주변에 길과 집, 시장을 배치하는 128 × 128 맵 미리보기 |
| 서바이벌 | [자연 지형 서바이벌](../examples/survival.json) | 시드, 자연 지형과 구조물 생성 설정, 서바이벌 모드와 난이도 확인 |
| 퀘스트 | [유적 탐사](../examples/quest.json) | 표식 세 곳과 유적이 있는 256 × 256 모험 맵과 바닐라 발전 과제 데이터 팩 확인 |

36개 예제 모두 [새 바닐라 서버를 생성하고 비공개로 배포](#신규-서버-배포-예시)할 수 있습니다. 새 서버마다 운영 계정의 홈 디렉터리를 분리하세요. 기존 월드를 변경하려면 [작업 계획 검토](#서버-없이-계획-검토하기)부터 시작하세요. [서버 유형별 안내](server-types.md)에서 채광·자원 서버와 복합 서버의 검수 기준도 확인할 수 있습니다.

## 웹에서 맵 설계하기

[나만의 맵 설계](https://protocol314.github.io/MC-Agent-Server/?lang=ko#example)에서 생활·건축·탐험·경기·거점별로 예제 36개를 찾아보세요. 각 예제의 버전과 설정은 페이지를 닫기 전까지 별도로 유지됩니다. 기본값 복원은 현재 예제에만 적용됩니다. **JSON 불러오기**로 64 KiB 미만 파일을 브라우저에서 다시 편집할 수 있습니다.

모든 예제의 시드(`seed`)는 부호 있는 64비트 정수입니다. 백업 간격(`backup_hours`)은 1시간부터 168시간까지 설정할 수 있습니다. 기존 평지 예제 3종은 기본적으로 중앙 4청크를 보호합니다. 보호 범위를 바꾸기 전에 스폰과 필수 동선을 확인하세요. [형식 2 예제](map-presets.md#managed-maps)은 직사각형 부지, 지구, 도로 연결, 경로, 지형 등 예제마다 다른 설정을 지원합니다.

- **추가 시나리오**는 섬 간격, 경기장 수, 필지 수 등 유형별 설정에 따라 평지 부지를 자동으로 조정합니다. 크기나 중심을 편집하면 지정한 값을 유지합니다. **설정에 맞춰 부지 배치 · X 32**로 자동 배치를 다시 적용하고 보호 청크를 확인하세요.
- **도시·마을**은 한 변을 128블록부터 4,096블록까지 32블록 단위로 설정하세요. 산맥, 강, 도로, 주택, 시장, 성을 각각 선택하거나 모두 해제해 평지만 만들 수 있습니다.
- **서바이벌**은 바닐라가 자연 지형과 구조물을 생성합니다. 목록에서 난이도를 고르세요.
- **퀘스트**는 한 변을 256블록부터 4,096블록까지 32블록 단위로 바꿀 수 있습니다. 평화로움 난이도의 모험 모드와 [탐사 경로](#퀘스트-진행-방법)는 고정입니다.

**실시간 맵 미리보기**는 관리형 생성 규칙에 맞춰 지표면의 블록과 높이를 계산합니다. 시드는 브라우저에서만 처리합니다. 지도를 눌러 확대하고 드래그나 방향키로 이동하세요. +, -, Home 키로 확대, 축소, 전체 보기가 가능합니다. **중심부**로 큰 경계 안의 생성 구역을 확인하세요. 가까이 확대하면 **청크 경계**로 16블록 격자를 표시할 수 있습니다.

한 축에서 최대 512개 지점을 계산하고 확대하면 다시 표본을 뽑습니다. 좌표, 배율, 계산 해상도를 확인하세요. 색과 음영은 지표면을 나타냅니다. 건물 내부, 실제 플레이와 서버 기동은 따로 검증합니다. 버전과 백업 간격은 배치에 영향을 주지 않습니다. 자연 지형과 한도를 초과한 대형 구역은 계획도로 표시합니다.

**원본과 비교**를 확인하고 화면에 나온 이름으로 JSON을 저장소 최상위 폴더에 저장하세요. 설정을 바꿀 때마다 `--dry-run` 명령을 다시 실행하고 새 `city_sha256`을 검토하세요. `.review.json`은 다시 편집할 수 있는 검토용 파일입니다. 검토 전용 설정에는 배포 명령을 표시하지 않습니다. 잘못된 입력은 수정할 때까지 복사와 다운로드가 차단됩니다.

시드 잠금으로 무작위 변경을 막을 수 있습니다. 지도 아래의 지점 목록을 누르면 해당 발 좌표로 확대합니다. [편집기 검증 기록](map-presets.md#browser-verification)에는 맵 36종과 버전 27종의 정적 조합 972개, 한·영 화면 크기별 검사와 갱신 시간 측정 조건을 정리했습니다. 실제 서버의 성능은 별도 검증이 필요합니다.

**이동 경계와 용량**은 [생성 및 복구 안내](generation-trials.md)에서 확인하세요. 국경 탐험은 1,024–400,000블록, 순환 채집지는 512–100,000블록의 원점 중심 이동 경계를 적용합니다. 1.21.9 이전에는 공통 경계를, 이후에는 세 차원을 각각 검사합니다. 그 외 형식 2 예제에서는 1.21.9 이상, 원점 중심 10,000블록인 경계를 선택할 수 있습니다. 다른 경계는 검토용입니다. 한 부지는 축당 4,096블록 이하, 전체는 65,536청크 이하입니다. 경계 안 전체를 미리 생성하지 않습니다.

설치 전 `disk_budget`에서 후보·백업·복구 사본과 임시 파일을 포함한 여유 공간을 확인하세요. 리전 작업이 중단되면 처음에 검토한 설정으로 재검사합니다. 원본 또는 승인 결과와 다른 내용이 발견되면 격리합니다. 보류 표시를 임의로 지우거나 원본을 덮어쓰지 마세요. `status`와 `daemon status`의 `backup_schedule`에서 마지막 성공, 다음 예정, 지연과 점검 필요 여부를 확인합니다. 접속자가 있어 지연되면 빈 시간대를 예약하세요.

## 서버 운영 설계와 모의 실행

[서버 운영 설계](https://protocol314.github.io/MC-Agent-Server/?lang=ko#scenarios)에서 시나리오를 고르고 **바닐라 맵으로 열기**를 누르세요. 마인크래프트 버전과 숫자 설정 3개를 새 맵에 반영합니다. 경계는 `play_border`, 나머지 값은 `options`에 들어갑니다. 시드 42, 백업 간격 12시간으로 시작합니다. 필요한 크기가 달라지면 **설정에 맞춰 부지 배치**로 X 32부터 부지를 다시 잡고 보호 청크를 확인하세요.

저장한 운영 설계는 새 파일로 변환할 수 있습니다. 출력 이름은 아직 존재하지 않는 파일로 정하세요. 검토용 원본과 운영 기록은 그대로 남습니다.

```sh
python -B -m mcagent catalog --from-design examples/designs/capture.review.json --output my-match.json
python -B -m mcagent deploy my-match.json --dry-run
```

제공된 배포 예제를 그대로 사용해도 됩니다. 아래 첫 명령으로 생성 범위, 디스크, Java, 차단 사유, `gameplay`와 `quest_pack`을 검토합니다. 운영자가 Minecraft EULA에 동의하고 차단 사유를 모두 해결한 뒤 비공개 터미널에서만 두 번째 명령을 실행하세요. `CITY_SHA256`은 첫 검토에서 나온 `city_sha256`으로 바꾸세요. 설계 검토 해시로는 설치할 수 없습니다.

```sh
python -B -m mcagent deploy examples/solo_sky.json --dry-run
python -B -m mcagent deploy examples/solo_sky.json --approve CITY_SHA256 --accept-eula
```

### 바닐라 시나리오 24개

오른쪽 열은 바닐라 예제에 포함되지 않는 기능입니다. 이 중 [설계별 구성](#설계별-구성)에서 지원하는 항목을 확인하세요.

| 배포 파일 | 기본 플레이 | 바닐라 범위 밖 |
| --- | --- | --- |
| [어촌 군도](../examples/fishing_isles.json) | 목조 부두에서 낚시하고 배를 타고 수변 마을과 시장을 방문합니다. | 특수 어종과 거래 경제 |
| [국경 탐험](../examples/frontier.json) | 구조물이 있는 자연 지형을 탐험합니다. 원점 주위 정사각형에서 저항 효과가 적용되며 스폰 위치는 다를 수 있습니다. | 토지 보호와 파티 권한 |
| [무역로 조사](../examples/trade_route.json) | 무역로의 금색 발판을 차례로 밟고 파란 우회 지점은 선택합니다. | NPC 거래와 화폐 지급 |
| [지하 수로 퍼즐](../examples/canal_puzzle.json) | 지하 수로에서 금색 열쇠와 주황색 잠금 발판을 짝지어 다음 층 이동을 엽니다. 물리적인 문은 열리지 않습니다. | 잠금문 플러그인과 던전 초기화 |
| [수호자 원정](../examples/guardian_raid.json) | 서로 떨어진 경기장에 입장해 허스크를 처치합니다. 공격 단계는 경기장마다 따로 기록됩니다. | 모드 보스와 독립 인스턴스 |
| [부지 확장 농장](../examples/growing_farm.json) | 물길이 있는 밭을 일구고 첫 밭의 표지를 순서대로 밟아 씨앗과 작물을 받습니다. | 부지 매매와 소유권 강제 |
| [계절 목장](../examples/seasonal_ranch.json) | 시작 알로 가축을 기르고 주민을 등록합니다. 주기에 따라 먹이 보급품이 바뀝니다. | 계절 기후와 가축 모드 |
| [낙하 코스](../examples/drop_course.json) | 현재 발판에서 출발해 고리 안쪽으로 낙하한 뒤 물에 착지합니다. 목숨을 모두 잃으면 처음부터 다시 시작합니다. | 매치메이킹과 순위 기록 |
| [연속 파쿠르](../examples/parkour_chain.json) | 제한 시간 안에 공중 발판을 순서대로 통과합니다. 1번 이동으로 마지막 체크포인트에 복귀합니다. | 부정행위 방지와 순위표 |
| [단독 하늘섬](../examples/solo_sky.json) | 1인 서버에서 시작 재료를 받아 금색 표지를 밟고 다음 섬으로 이동합니다. | 개인 섬 분양과 초기화 |
| [협동 군도](../examples/coop_isles.json) | 서로 떨어진 공중섬에 도착할 때 인원을 확인하고 함께 건축합니다. | 팀 소유권과 섬 출입 통제 |
| [단계형 자원섬](../examples/tiered_isle.json) | 서로 다른 높이의 광물섬에서 개인별로 표지를 밟아 다음 섬의 이동을 엽니다. | 모드 자원 등급과 파티 권한 |
| [공동 건축구](../examples/commons.json) | 공동 도로에 접한 필지를 방문하고 주민 명부에 등록합니다. | 블록 보호와 필지 복원 |
| [영지 연합](../examples/town_alliance.json) | 성벽과 출입구가 있는 영지를 골라 주민 명부에 등록합니다. | 외교와 영지 권한 |
| [상업 지구](../examples/market_district.json) | 지붕이 있는 가판대에서 플레이어끼리 거래합니다. | 상점 결제와 잔액 관리 |
| [순환 채집지](../examples/resource_cycle.json) | 고정 경계 안의 네 광구를 채굴합니다. 추천 광구가 주기별로 바뀝니다. | 월드 자동 삭제와 재생성 |
| [층별 광산](../examples/layer_mine.json) | 계단을 내려가 층별로 20 × 20 광맥을 채굴합니다. 광물 비율은 광맥 부피를 기준으로 계산합니다. | 광물별 특수 보상과 재생성 |
| [성장형 채석장](../examples/growth_quarry.json) | 월드에서 돌을 채광한 수량에 따라 다음 채석장 이동을 엽니다. 개인 카운터가 주기마다 초기화됩니다. | 자원 모드와 지형 초기화 |
| [대칭 점령전](../examples/capture.json) | 팀을 골라 중앙을 단독으로 점령하는 동안 초당 1점을 얻습니다. | 등급 매칭과 경제 보상 |
| [축소 경계전](../examples/closing_ring.json) | 안전지대 안에 팀원이 있으면 초당 1점을 얻습니다. 1분씩 다섯 단계로 좁아지며 밖에서는 피해를 받습니다. | 대회 대기열과 관전 서비스 |
| [협동 방어전](../examples/coop_defense.json) | 제한 시간 안에 허스크를 처치합니다. 시간이 끝나면 해당 공격의 적을 정리하고 스폰으로 돌아갑니다. | 특수 적과 파티 매칭 |
| [건축·채집 허브](../examples/build_hub.json) | 금색 관문으로 건축구와 채집구를 오갑니다. 주기마다 추천 거점이 바뀝니다. | Velocity 전송과 별도 월드 |
| [모험 도시권](../examples/adventure_region.json) | 지역을 옮겨 다니며 각 도시의 도전 관문을 순서대로 통과합니다. | 프록시 라우팅과 독립 인스턴스 |
| [계절별 원정망](../examples/season_network.json) | 이동 번호와 금색 관문으로 여러 캠프를 오갑니다. 주기마다 추천 캠프가 바뀝니다. | 서버 장애 조치와 서버 간 인벤토리 |

- **이동과 안내** · 처음 접속하면 진행 안내를 받습니다. 오버월드에서 `/trigger mc_hint`로 다시 읽고 `/trigger mc_go set 1`로 1번 지점에 이동하세요. 다른 지점은 번호를 바꿉니다. `/trigger mc_home`은 평지 스폰으로 귀환합니다. 자연 지형인 국경 탐험에서는 나침반을 사용하세요. 시작 물품은 한 번 지급되며 사망 시 잃을 수 있습니다.
- **주민과 경기** · 공동 건축구·영지 연합·계절 목장에서는 `/trigger mc_join set 1`로 1번 명부에 등록하고 `/trigger mc_leave`로 탈퇴합니다. 명부는 블록 편집 권한을 제한하지 않습니다. 낙하·파쿠르에서는 `/trigger mc_reset`으로 다시 도전합니다. 팀전은 이동 번호로 팀을 고르고 두 팀 이상이 참여하면 시작됩니다. 귀환 또는 이탈 시 자리가 비고, 종료 시 최고 득점 팀을 모두 알립니다.
- **규모와 주기** · 거점 수(`worlds`)와 관문 수(`channels`)는 한 오버월드 안의 구역과 이동 통로입니다. `instances`는 수호자 원정의 경기장 수 또는 모험 도시권의 거점별 도전 수입니다. 주기 하루는 오버월드에 참가자가 있는 20분입니다. 추천 거점·보급품·개인 채광 기록은 주기별로 바뀌지만 월드와 인벤토리는 초기화하지 않습니다. 하늘섬은 부지 안의 공중 지형과 Y=-64 바닥을 사용하고, 바깥은 평지입니다. 물리적 이동으로 단계를 건너뛸 수 있어 별도 접근 통제가 필요할 수 있습니다.
- **한도** · 수호자 원정과 협동 군도는 그룹 정원에 경기장 또는 섬 수를 곱해 전체 접속 정원을 정하고 입장 지점의 인원도 검사합니다. 나머지 `party` 값은 서버 정원입니다. 팀전은 팀 수 × 팀 정원, 단독 하늘섬은 1명, 나머지는 기본 20명입니다. 층별 광산의 총 깊이는 120블록 이내이며 상점마다 최소 3 × 3칸이 필요합니다. 축소 경계전의 경기 지름은 최종값보다 32블록 크게 시작합니다. 서바이벌·웨이브 모드의 난이도 선택 범위는 예제에 따라 다릅니다.
- **기동과 복구** · 컨트롤러가 평지의 블록 배치와 데이터팩 파일 해시를 승인에 포함합니다. 자연 지형은 게임에서 직접 생성합니다. `--dry-run`의 `gameplay`에서 사용 가능한 명령과 접속 정원, 임시 로드 한도를 확인하세요. 시작·백업·복구 전 파일을 대조하고 추가 데이터팩은 차단합니다. 국경 탐험 설치를 재개하면 검토와 일치하는 파일만 재사용합니다. 기동 후 활성화 상태와 틱 신호를 확인합니다. 운영 중 신호가 멈추면 `daemon status`에 `gameplay_active`가 false로 표시되고 예약 작업은 보류됩니다. 서바이벌 이동은 목적지 바닥과 위 두 칸을 검사합니다. 필요하면 동시에 한 청크를 최대 60틱 동안 임시 로드하고 직접 추가한 로드만 해제합니다. 하늘섬 추락 시 착지 가능한 섬과 스폰을 순서대로 검사합니다. 임시 로드 해제를 확인하지 못하면 `#held_gate`에 지점을 기록하고 이동과 틱 신호 갱신을 중단합니다. 잔여 로드를 확인하고 필요하면 검증된 백업으로 복구하세요. 입장 허용 전 실제 명령, 사망, 재접속, 인원 제한, 백업 복구를 운영자가 점검해야 합니다.

### 외부 연동 모의 실행

`ops-rehearse`는 `operations_format` 설계로 운영 절차를 연습하며 플러그인, 프록시, 월드, 계정이나 재화를 변경하지 않습니다. 같은 파일을 [외부 기능 자동 설치](#외부-기능-자동-설치)에 사용할 때는 새 설치 계획을 별도로 검토하고 승인합니다.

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
- **정식 Fabric 구성**은 설치 폴더의 `design.review.json`과 `runtime.json`을 함께 사용합니다. 기존 Paper 설계도 단독 Fabric 서버를 택하면 `pack/`의 기동 근거가 필요합니다. Velocity는 별도로 프록시(`boot`)와 전체 개별 서버(`backend_boot`)의 기동을 기록합니다. 플레이 단계에서는 직접 접속 거부(`direct_login_rejected`)와 대체 경로(`fallback`)도 확인하세요. 단독 모드팩 기동 결과는 네트워크 검증에 사용할 수 없습니다.
- **보관**은 사용자 홈의 `.mcagent/operations/records.sqlite3`에서 이뤄집니다. 운영 기록은 저장소와 채팅에 올리지 마세요. 이름과 실제 사용자 ID 대신 `p1` 같은 임시 번호를 씁니다. 사본과 대응표는 분리 보관하고 필요한 기간만 유지합니다. 기록이 손상되면 쓰기를 중단하고 기존 기록과 백업, 외부 증거를 대조합니다. 검토값은 인증 수단이 아닙니다.
- **직전 상태**는 두 번째 변경부터 같은 폴더의 `previous.sqlite3`에 함께 기록합니다. `python -B -m mcagent ops-status trial_a --previous`로 직전 기록을 조회하세요. 두 파일의 영수증이 맞지 않으면 현재 권한 확인과 기록을 중단합니다. 두 파일과 SQLite 부속 파일을 모두 보존하세요. 직전 사본은 대조용이며 별도 장치의 백업도 필요합니다.

## 외부 기능 자동 설치

[서버 운영 설계](https://protocol314.github.io/MC-Agent-Server/?lang=ko#scenarios)와 [나만의 맵 설계](https://protocol314.github.io/MC-Agent-Server/?lang=ko#example)에서 24개 시나리오 중 하나를 선택하세요. **외부 기능 자동 설치**에서 지원 버전과 구성품을 확인하고 JSON을 저장합니다. 웹페이지는 파일과 명령을 준비합니다. 실제 설치는 운영자 전용 터미널에서 진행합니다.

1. `python -B -m mcagent extensions`로 전체 목록을 보거나 뒤에 `guardian_raid` 같은 시나리오 ID를 붙입니다. **1.20.1과 26.3**은 기본 구성, **26.4와 26.4.1**은 정식 Fabric 구성으로 각각 24개 모두 선택할 수 있습니다. 동일한 설계와 게임 버전을 한 번씩 세면 총 648개 중 정식 선택지가 398개, 시험 빌드만 가능한 조합이 59개, 미지원이 191개입니다. 실제 기동은 별도 확인이 필요합니다.
2. 복제한 프로젝트와 `~/.mcagent` 바깥에 새 설치 이름을 정하세요. 상위 폴더는 운영자 전용으로 미리 준비합니다. 맵 JSON은 편집한 시드·난이도·부지·보호 구역을 유지합니다. 운영 설계 JSON은 숫자 설정 3개와 게임 버전을 바탕으로 시드 42의 새 맵을 만듭니다. 게임 버전은 원본 값을 유지하며 `--version`으로만 바꿀 수 있습니다.
3. 아래 예처럼 파일과 설치 위치를 지정합니다. `--dry-run`은 파일을 내려받거나 실행하지 않습니다. `blockers`가 있으면 `available_versions`와 설정을 확인하세요. 기본 구성의 시험 빌드는 비공개 시험에만 사용하고 검토와 승인 양쪽에 `--allow-preview`를 명시합니다. `alternative`가 있으면 같은 버전에서 다른 구성품을 쓰는 `--profile fabric`도 선택할 수 있습니다. 두 옵션은 함께 쓸 수 없습니다.

```sh
python -B -m mcagent extension-install examples/market_district.json ../market-server --version 1.20.1 --dry-run
python -B -m mcagent extension-install examples/guardian_raid.json ../raid-server --version 26.4.1 --profile fabric --dry-run
python -B -m mcagent extension-install examples/designs/build_hub.review.json ../hub-network --version 26.4 --profile fabric --port 25565 --dry-run
```

배포처와 이용 조건, 서버·Java·플러그인·모드 버전, 다운로드 해시, 서버별 생성 범위(`scope_per_server`), 포트(`routes`), 프로세스 수와 최대 힙 합계(`process_budget`), 디스크 여유 공간(`free_required_mb`)을 검토하세요. 게임 서버당 최대 힙은 4GiB, 프록시는 1GiB입니다. 운영체제와 JVM의 추가 메모리, 실제 포트 점유는 별도로 확인합니다.

아래 예는 수호자 원정의 검토 결과에서 `extension_sha256`을 복사해 `EXTENSION_SHA256`에 넣습니다. 최초 설치 결과의 `installation_sha256`은 외부에 따로 보관하고 `INSTALLATION_SHA256` 자리에 넣습니다. 두 번째 명령은 **설정 변경·약관 동의·첫 실행 전에** 사용하세요. 빠진 파일, 추가된 파일, 링크와 변경된 해시를 검사합니다. 검토한 입력이나 빌드, 대상 경로, 실행 설정이 바뀌면 다시 승인해야 합니다.

```sh
python -B -m mcagent extension-install examples/guardian_raid.json ../raid-server --version 26.4.1 --profile fabric --approve EXTENSION_SHA256
python -B -m mcagent extension-check ../raid-server --expect INSTALLATION_SHA256
```

### 26.4와 26.4.1의 정식 Fabric 구성

두 편집기의 **외부 기능 자동 설치 → 설치 구성**에서 **Fabric · 정식 빌드**를 고르세요. 프록시 설계에는 **Velocity + Fabric · 정식 빌드**가 표시됩니다. CLI에서는 검토와 승인 명령 모두에 `--profile fabric`을 붙입니다. 설정을 바꾸면 다시 검토하세요. 이 선택은 설치 명령에만 반영됩니다. JSON을 다시 불러온 경우 구성을 다시 선택하세요. 두 Tech Reborn 설계와 26.4.1 계절 목장은 기본 구성이 이미 동일해 선택 메뉴가 생략됩니다.

| 게임 | 기본 정식 | 기본 시험 | 기본 미지원 | 새 정식 선택지 | 정식 구성 가능 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 26.4 | 2 | 13 | 9 | 22 | 24 |
| 26.4.1 | 3 | 12 | 9 | 21 | 24 |

여기서 정식은 서버·로더와 직접 설치하는 모드의 배포처가 지정한 정식 파일 기준입니다. 두 버전 모두 Java 25와 Fabric Loader 0.20.1을 사용합니다. 기본 구성에는 Paper 26.4 알파, 26.4.1 베타가 유지됩니다. AdventureZ 등 기존 구성품이 필요한 경우 아래의 **기본 구성** 표와 버전 목록을 확인하세요. `--allow-preview`로 누락된 파일을 대신할 수 없습니다.

| 운영 설계 | 정식 Fabric 구성에서 달라지는 점 |
| --- | --- |
| 어촌 군도, 무역로 조사, 대칭 점령전 | [EcoBal](https://modrinth.com/mod/ecobal)로 잔액 확인과 송금을 지원합니다. `/trigger mc_hint`에서 번호를 확인하고 `/trigger mc_sell set 번호`로 한 번에 한 개씩 판매합니다. 대구·연어·복어·열대어는 각각 5·8·10·12, 에메랄드는 무역로에서 50, 점령전에서 10입니다. |
| 상업 지구 | EcoBal과 [ShopShelves](https://modrinth.com/mod/shopshelves)를 설치합니다. 시작 잔액은 100입니다. 웅크린 채 상자에 선반을 붙이고 가격과 재고를 정합니다. 1인당 선반 수는 `shops`를 따릅니다. 밀과 참나무 판자는 각각 2와 1에 판매합니다. |
| 부지 확장 농장 | EcoBal과 [ClaimMod](https://modrinth.com/mod/claimmod)를 사용합니다. 기본 면적은 너비의 제곱이며 `/claim buy`로 블록당 1에 늘립니다. 밀·당근·감자는 각 2, 비트는 3, 호박은 4에 판매합니다. |
| 국경 탐험, 단독 하늘섬, 협동 군도, 공동 건축구, 영지 연합 | [GriefPrevention3D](https://modrinth.com/plugin/griefprevention-3d)에서 금 삽으로 영역을 지정합니다. 주민 명부와 별개로 이웃 부지, 공용 도로, 상자 접근과 권한 회수를 확인합니다. |
| 지하 수로 퍼즐 | 편집한 부지 양쪽 끝을 포함하는 GriefPrevention3D 관리자 보호 구역을 만듭니다. 소유자는 없습니다. 건축·폭발 피해 차단과 퍼즐 진행을 확인하세요. WorldEdit 편집 기능은 포함하지 않습니다. |
| 수호자 원정, 협동 방어전 | 서버와 참가자에게 [Icy Foes](https://modrinth.com/mod/icy-foes)가 필요합니다. 마지막 웨이브는 서리 황제입니다. 부하 소환·이탈·경기장 간 간섭을 확인하세요. 제한 시간 종료 시 42블록 안의 해당 경기장 태그가 붙은 보스만 정리합니다. |
| 계절 목장 | 26.4는 서버 전용 [Feeding Trough](https://modrinth.com/mod/feeding-trough), 26.4.1은 참가자 설치도 필요한 Animal Feeding Trough를 씁니다. 시작 여물통과 사료 주기를 확인합니다. |
| 단계형 자원섬, 성장형 채석장 | 기존 Tech Reborn을 유지합니다. 참가자에게도 동일한 모드팩이 필요합니다. |
| 낙하 코스, 연속 파쿠르, 축소 경계전 | 서버에 [GrimAC 2.3.75](https://modrinth.com/plugin/grimac/version/EL2HfjI0)와 권장 권한 모드 [LuckPerms 5.5.98](https://modrinth.com/plugin/luckperms/version/v5.5.98-fabric)를 설치합니다. 참가자용 모드팩은 필요하지 않습니다. |
| 순환 채집지, 층별 광산 | Fabric용 Veinminer와 Fabric Language Kotlin을 사용합니다. 연쇄 채굴 상한은 `ore`의 두 배이며 최대 100개입니다. 도구 종류와 내구도 소모를 확인합니다. |
| 건축·채집 허브, 모험 도시권, 계절별 원정망 | 정식 Velocity와 [FabricProxy-Lite](https://modrinth.com/mod/fabricproxy-lite)를 구성합니다. 각 서버 기동과 프록시를 통한 이동, 직접 접속 거부, 대체 경로와 재접속을 시험합니다. |

**세 코스의 이동 판정과 권한 확인**

- 26.4와 26.4.1에서 `--profile fabric`으로 새 폴더에 설치할 때 `extension_sha256`을 다시 검토하세요. 기존 서버와 기본 Paper 구성은 유지됩니다.
- `review_notes`에 안내된 Cloud 베타와 PacketEvents 스냅샷은 GrimAC에 그대로 들어 있습니다. 해당 게임 버전용 어댑터와 내장 라이브러리, LuckPerms의 권한 API를 대조합니다. 설치 후 `mod_warnings`와 제외 사유가 담긴 `inactive_mods`를 구분해서 확인하세요.
- LuckPerms는 로컬 H2에 저장하고 권한 관리 명령은 콘솔에서만 받도록 설정합니다. 관리자 권한과 검사 면제 권한은 부여하지 않습니다. `config/luckperms/luckperms.conf`와 `mods/luckperms/`의 플레이어 식별 정보·권한 데이터는 접근을 제한하고 서버 전체 백업과 복구 시험에 포함하세요.
- 공개 전에 실제 기동 로그를 확인하세요. 일반 계정으로 고리 통과 후 물에 착지하기, 파쿠르 체크포인트 복귀, 안전 구역 축소와 원점 복귀를 시험합니다. 정상 이동이 되돌려지지 않는지, 참가자가 권한을 바꿀 수 없는지도 확인하세요.

판매 명령은 품목만 선택합니다. 지급 대상은 명령을 쓴 플레이어로 고정하고, 이름이나 사용자 데이터가 지정된 아이템은 받지 않습니다. 비공개 계정으로 차감·입금과 권한을 확인하세요. 차감 후 입금이 확인되지 않으면 `mc_due`가 후속 판매를 보류합니다. 서버 중단 시 아이템과 잔액 기록이 엇갈릴 수 있으므로 운영자가 대조한 후 보류를 해제하세요. 플레이어 식별 정보·거래 기록·잔액 순위의 공개 범위와 보관 기간도 확인합니다.

### 설계별 구성

아래는 `--profile original`을 지정하거나 `--profile`을 생략할 때의 기본 구성입니다.

| 운영 설계 | 자동 구성 | 확인할 동작 |
| --- | --- | --- |
| 어촌 군도, 무역로 조사, 대칭 점령전 | Paper와 EssentialsX | `/sell hand`로 생선을 판매합니다. 무역로 완주 시 에메랄드 1개를 50에, 점령전 양수 최고 득점 팀의 보상을 10에 판매합니다. 동점도 포함합니다. |
| 상업 지구 | EssentialsX, VaultUnlocked, QuickShop-Hikari | 시작 잔액 100, 플레이어별 상점 개설 한도 `shops`와 상자 상점 거래를 확인합니다. 상품은 플레이어가 채웁니다. |
| 부지 확장 농장 | EssentialsX, VaultUnlocked, GriefPrevention | 작물을 판매하고 `/buyclaimblocks`로 블록당 1에 보호 면적을 추가합니다. |
| 국경 탐험, 단독 하늘섬, 협동 군도, 공동 건축구, 영지 연합 | GriefPrevention | 금 삽으로 두 모서리를 지정하고 `/trust`로 권한을 부여합니다. 주민 명부와 실제 보호 권한은 따로 관리합니다. |
| 지하 수로 퍼즐 | WorldEdit과 WorldGuard | 퍼즐 부지의 건축·폭발 제한과 열쇠 진행 순서를 확인합니다. |
| 낙하 코스, 연속 파쿠르, 축소 경계전 | GrimAC | 이동 오탐을 점검합니다. 낙하 최고 착지 수와 파쿠르 완주 시 최다 잔여 시간을 표시합니다. |
| 순환 채집지, 층별 광산 | Veinminer | 곡괭이로 연결된 광맥을 채굴합니다. 한 번의 상한은 광물 설정값의 두 배이며 최대 100개입니다. |
| 수호자 원정, 협동 방어전 | Fabric, AdventureZ와 필수 모드 | 마지막 웨이브에 골렘 또는 블레이즈 수호자가 등장합니다. 소환 실패 시 재시도합니다. 클리어 판정은 경기장 중심 42블록 안에 대상이 남았는지 확인하므로 이탈과 소멸도 시험하세요. |
| 계절 목장 | Fabric과 Animal Feeding Trough | 시작 여물통과 주기별 사료를 확인합니다. 지원 파일이 있는 버전에서는 Fabric Seasons도 설치합니다. 기후 주기는 별도로 동작합니다. |
| 단계형 자원섬, 성장형 채석장 | Fabric과 Tech Reborn | 고무나무 묘목과 표지·채광 목표별 주석 주괴를 지급합니다. 내장 RebornCore를 검사합니다. |
| 건축·채집 허브, 모험 도시권, 계절별 원정망 | Velocity와 독립 Paper 서버 | `home`과 `resource2`, `expedition2` 또는 `camp2` 등으로 이동합니다. 서버 중단 시 대체 경로를 확인합니다. |

### 첫 실행과 복구

- 신규 폴더 안의 `map.json`, `design.review.json`, `runtime.json`과 실행 파일을 확인합니다. 관리형 바닐라 서버와 분리되며 설치 시 실행·약관 동의·접속 허용은 이루어지지 않습니다. 설치 중 끊기면 미완료 폴더를 확인하고 기존 서버에 덮어쓰지 마세요.
- 운영자가 [마인크래프트 EULA](https://www.minecraft.net/en-us/eula)에 동의한 경우에만 각 게임 서버의 `eula.txt`에 `eula=true`를 설정합니다. 단일 구성은 `server/`, 프록시 구성은 개별 게임 서버 폴더에서 먼저 시작한 뒤 `proxy/`를 시작합니다. 폴더별로 Windows는 `.\start.cmd`, Unix는 `./start.sh`를 실행하세요. 전용 Java를 사용하므로 상위 폴더 구조를 유지합니다.
- Fabric에서 `client_pack`이 참이면 참가자도 `client.mrpack`을 설치합니다. 서버 전용 모드만 쓰면 `server.mrpack`만 생성합니다. 두 파일은 배포본 주소와 해시를 담은 목록입니다. 서버 폴더는 배포하지 마세요. 별도 보관한 원본 팩은 `python -B -m mcagent modpack-verify ../raid-server/pack --dry-run`으로 [기동 시험을 검토](#모드팩-자동-설치와-호환성-검사)할 수 있습니다. 실행용 맵의 믹스인 충돌, 레지스트리와 보스 동작은 실제 테스트 서버에서 따로 확인합니다.
- Velocity 구성에서 `worlds`는 `home`을 포함한 게임 서버 수입니다. 프록시는 지정 포트에서 인증하고 백엔드는 그다음 번호부터 연속 사용합니다. 비공개 루프백 주소, 허용 목록과 최신 전달 방식으로 시작하며 RCON과 쿼리는 끕니다. Paper 백엔드는 `online-mode=false`를 쓰고 Fabric 백엔드는 설정 파일의 `online-mode=true`를 유지한 채 FabricProxy-Lite로 인증 정보를 전달받습니다. 어느 경우에도 백엔드를 외부에 노출하지 마세요. 설치할 때마다 생성하는 `proxy/forwarding.secret`과 각 `config/paper-global.yml` 또는 `config/FabricProxy-Lite.toml`을 보호하세요. 직접 접속 차단을 확인한 뒤 프록시를 통해 `/server`로 이동합니다. 금색 관문은 서버 이동 명령을 안내하고 `/trigger mc_go`는 현재 월드 안에서 이동합니다.
- 서버별 월드·소지품·진행도는 독립적입니다. 파티 전용 인스턴스 생성, 서버 간 소지품 동기화, NPC 상점 운영, 기존 월드 삭제·이전은 포함하지 않습니다. 관리형 바닐라의 자동 감시와 예약 백업은 이 폴더에 적용되지 않습니다. `backup_hours`는 요청값으로 보관합니다. 운영자가 모든 서버를 정지한 뒤 경제·권한·저장 데이터와 인증 설정을 같은 시점에 백업하고 복구를 시험하세요.
- 외부 구성품과 추가 라이브러리의 출처·통신·로그 보관을 확인하고 운영자 전용 계정에서 최소 권한으로 시험합니다. 접속자 기록과 비밀값을 저장소나 채팅에 올리지 마세요. `python -B tools/check_extensions.py --online`은 배포처 메타데이터만 다시 대조합니다. `--inspect-fabric`을 추가하면 26.4와 26.4.1용 모드를 메모리에서만 읽어 파일 크기·해시·내장 모드·필수 의존성·설정 항목을 검사하고 경고가 있는 조합을 표시합니다. 전체 다운로드는 128MiB로 제한되며 Java는 실행하지 않습니다. [구성별 원문 안내](extensions.md)도 참고하세요.

## 버전 선택

배포 예제 36개의 기본 버전은 **26.4.1**입니다. 모든 예제에서 아래 27개 버전 중 하나를 선택할 수 있습니다. 자동 검사는 메모리에서 만든 청크와 모의 응답으로 진행합니다. 실제 기동, 플레이와 복원은 운영자가 비공개 환경에서 별도로 검증해야 합니다.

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

Fabric·Quilt·Forge·NeoForge의 선언 정보를 읽어 필수 모드 누락, 버전 불일치, 중복 ID, 명시적 충돌과 로드 순환을 검사합니다. `blockers`가 있으면 종료 코드 2로 설치를 중단합니다. Fabric은 내장 JAR을 3단계까지, 다른 로더는 2단계까지 검사합니다. 개수와 해제 용량 한도도 적용합니다. Fabric에서 게임·로더의 필수 조건이나 명시적 충돌로 제외되는 내장 모듈, 직접 설치한 모드와 ID가 겹치는 내장 모듈 및 그 하위 항목은 `inactive_mods`에 기록합니다. 파일은 삭제하지 않습니다. 다른 유효한 경로의 복사본은 계속 검사합니다. 필수 모듈이 한 상위 모듈에만 들어 있다면 그 상위 모듈의 필수 의존성도 확인합니다. 필수 모드·별칭 누락은 차단합니다. 권장 의존성 누락, 같은 ID와 버전이지만 내용이 다른 파일, 해석할 수 없는 조건은 `warnings`로 보고합니다. 정적 검사에 통과해도 `runtime_verified`는 `false`입니다. 실제 기동 검사는 위의 `modpack-verify`를 사용하세요. [지원 경로와 크기 제한, 실패 시 복구 안내](modpacks.md)를 참고하세요.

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
