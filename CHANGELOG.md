# 변경 이력

형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)를 따르고,
버전은 [유의적 버전](https://semver.org/lang/ko/)을 따릅니다.

<!-- 공개일에: 아래 1.0.0 의 날짜를 머지·태그하는 날로 바꾸고 이 줄을 지웁니다. -->
## [1.0.0] — 2026-12-31

제품 이름을 **Exact Design Spec** 으로 바꾸고(이전 이름 `figma-lossless`), 공개 범위를 추출(`collect` → `compile` → `export-design`·`export-copy`)로 좁혔습니다. 호환성이 깨지는 변경이 많으니 아래 목록을 보세요. 플러그인과 CLI 는 GitHub 저장소에서 설치합니다. PyPI·npm 패키지는 없습니다.

### 0.7.1(`figma-lossless`)에서 옮겨 오기

이름이 다른 플러그인이라 자동으로 갱신되지 않습니다. 예전 것을 지우고 새로 설치합니다. `~/.figma-token` 은 그대로 씁니다.

```bash
# Claude Code
claude plugin uninstall figma-lossless@figma-lossless-dev
claude plugin marketplace remove figma-lossless-dev
claude plugin marketplace add exact-design/exact-design-spec
claude plugin install exact-design-spec@exact-design-spec

# Codex
codex plugin remove figma-lossless@figma-lossless-dev
codex plugin marketplace remove figma-lossless-dev
codex plugin marketplace add exact-design/exact-design-spec
codex plugin add exact-design-spec@exact-design-spec
```

- 스킬 호출은 Claude Code 에서 `/exact-design-spec`, Codex 에서 `$exact-design-spec:exact-design-spec`, 터미널 명령은 `exact-design-spec`, 환경변수는 `EXACT_DESIGN_SPEC_*` 로 바꿉니다.
- `spec.md` 는 새 버전으로 다시 수집하고 컴파일해 뽑습니다. 형식이 바뀌어 예전 파일과 줄 단위로 비교할 수 없습니다.
- 예전 `.figma-lossless/` 와 `~/.cache/figma-lossless` 는 더 이상 읽지 않습니다. 검증 모드를 켜 두었다면
  `exact-design-spec mode --set verify` 를 다시 실행합니다. 강제 훅은 없어졌습니다.

### 변경 (호환성 깨짐)

- **이름 변경.** 플러그인·마켓플레이스 `exact-design-spec`(설치 id `exact-design-spec@exact-design-spec`), 표시 이름 "Exact Design Spec",
  파이썬 배포 이름 `exact-design-spec`, import 패키지 `exact_design_spec`(`src/figma_lossless` → `src/exact_design_spec`), 콘솔 스크립트
  `exact-design-spec`, `python -m exact_design_spec`. 스킬은 `skills/verify-design` → `skills/exact-design-spec`.
  Figma 의 브랜드 지침이 제품 이름 안의 "Figma"/"Fig" 를 금지해, "for Figma" 는 설명어로만 둡니다.
- **환경변수** `FIGMA_LOSSLESS_*` → `EXACT_DESIGN_SPEC_*`(`MODE`, `CACHE_DIR`, `NO_BOOTSTRAP`). **모드 디렉터리**
  `.figma-lossless/` → `.exact-design-spec/`, **캐시** `~/.cache/figma-lossless` → `~/.cache/exact-design-spec`.
  Figma 자격증명 이름(`~/.figma-token`, `FIGMA_TOKEN`)은 그대로입니다. 호환 shim 은 없습니다.
- **강제 훅을 모두 제거했습니다**(`hooks/` 와 훅 테스트, 매니페스트·문서·스킬의 훅 언급). 세션 종료 차단,
  게이트 허용치 편집 승인 요구, `harness_hook.py pause/reset/scope` 가 사라집니다. 이 도구에서 이점이 확인되지
  않은 채 마찰과 설정 단계만 늘렸기 때문입니다. 구현은 태그 `v0.7.1` 에 남아 있습니다.
- **검증 모드는 잠긴 실험 기능입니다.** 모드 잠금(`mode.py`)·`validate`·캡처 어댑터·`propose-*` 는 그대로이고
  문서에 "experimental" 로 표시했습니다. 훅이 없으므로 `mode --set verify` 는 더 이상 훅을 켜지 않습니다.
- **Pillow 는 선택 의존성입니다.** 추출 경로는 표준 라이브러리만 씁니다. 검증 모드용 `verify` extra
  (`pip install "exact-design-spec[verify] @ git+https://github.com/exact-design/exact-design-spec"`)로 옮겼습니다.
  플러그인 런처(`run_harness.py`)는 검증 명령에서만 격리 가상환경을 만들고, 추출 명령은 일반 `python3` 로 돕니다.
- **`spec.md` 의 형식이 바뀌었습니다.** 레이어 하나가 한 줄입니다. 위치와 크기, 레이아웃, 색, 글꼴, 효과를 CSS
  값과 평범한 낱말로 적고, 기본값과 보이지 않는 값은 적지 않습니다. 공개 파일에서 받은 화면 35개로 재면 합계 크기가
  REST JSON(도형 데이터 제외, 공백 없이 적은 것)의 15.5%(0.7.1)에서 5.7% 로 줄었습니다. 평가와는 별도로 잰 것이고 화면별
  크기는 [spec-size.csv](docs/evaluation/data/spec-size.csv)에 있습니다.
  - 반복되는 레이어는 `same as above` 로 줄이고, 벡터로 그린 아이콘·로고는 내보낼 노드 id 가 있는 `graphic` 한 줄로
    적습니다. 문서 머리에 내보낼 그래픽, 이미지, 글꼴, `⚠` 개수를 모읍니다.
  - 이름을 아는 변수는 값 옆에 적고, 모르는 변수는 문서 끝의 표 하나에 모읍니다.
  - `--node-ids` 는 모든 줄에 노드 id 를 붙입니다. `--all-properties` 는 줄마다 Figma 가 준 속성을 모두 적습니다.
  - JSON 내보내기에는 요소마다 같은 줄(`specLine`·`specNotes`)이 더해집니다.
- **`export-design`·`export-copy` 는 화면이 빠졌으면 `exit 2` 로 거부합니다.** 요청한 화면이 수집되지 않았거나
  번들에 화면이 없을 때입니다. 빠진 화면을 적고 내보내려면 두 명령 모두 `--allow-incomplete` 를 줍니다. 이 버전이
  모르는 속성은 내보내기를 막지 않고 원본 JSON 과 함께 `⚠ Unknown to this version` 으로 적습니다.
- **`copy.json`·CSV 의 `value` 는 Figma 원문 그대로입니다.** 앞뒤 공백과 줄바꿈을 더 이상 다듬지 않습니다. 숨은
  레이어의 문구도 들어가고, 항목마다 `visible` 필드(CSV 는 마지막 열)가 붙습니다. 검증 모드는 지금까지처럼
  다듬은 값을 따로 씁니다.
- **`compile --rest-input` 만 주면 같은 디렉터리의 MCP 캡처를 읽지 않습니다.** 함께 컴파일하려면 `--input` 을 줍니다.
- 저장소 주소는 `https://github.com/exact-design/exact-design-spec` 입니다.

### 수정 — 스펙에서 조용히 빠지던 것

- **표현하지 못한 값.** 마스크나 다이아몬드 그라디언트처럼 CSS 로 옮길 수 없는 값은 레이어에 `⚠ not expressed` 와
  Figma 의 값으로 적습니다. 내려받지 않은 이미지 채움은 채우는 방식과 `imageRef` 를 적습니다. JSON 내보내기에는
  `fidelity` 가 들어갑니다. 채움을 하나도 컴파일하지 못한 노드에 투명 배경색을 적던 것도 없앴습니다.
- **화면을 바꾸는데 메타데이터와 함께 묶이던 속성.** 회전·변형, 클리핑, 테두리 위치와 점선, 오토 레이아웃 정렬과
  크기 방식, 그리드, 여러 겹 채움의 순서, 이미지 채움 방식, 문단 설정 등은 기본값이 아니면 값으로 적습니다. 한 텍스트
  안에서 글자마다 다른 스타일(`styleOverrideTable`)은 범위별로 적습니다. 식별자·프로토타입 연결 같은 메타데이터는
  증거에만 남습니다.
- **틀리게 적던 값.** Figma 가 무시하는 space-between 행의 `itemSpacing` 을 gap 으로 적지 않습니다. 선형 그라디언트는
  레이어의 실제 크기로 CSS 각도와 정지점을 다시 계산하고, 회전한 레이어는 회전하기 전 크기를 씁니다. 글자 범위가 0 이나
  NONE 으로 되돌린 값도 적습니다. 채움이 여럿이면 변수 이름을 그 변수가 묶인 채움 옆에 적습니다.
- **수집하지 못한 화면.** `compile` 이 빠진 화면과 사유를 번들 manifest 의 `collection` 에 남기고 stderr 로 알립니다.
  `--allow-incomplete` 로 내보내면 spec.md 는 머리에, `export-copy` 는 stderr 와 요약에 적습니다.
- **`--screens` 로 고르지 않은 화면.** spec.md 와 stderr 가 전체 중 몇 개를 다루는지 적고, 고르지 않은 화면 가운데
  수집되지 않았거나 모르는 속성이 있는 것을 이름으로 알립니다.
- **`--exclude` 의 집계 불일치.** 본문·개수·JSON 이 같은 노드 집합을 씁니다. 모르는 속성은 제외한 레이어에 있거나 MCP
  화면이 섞여 있어도 목록에서 사라지지 않습니다. 어떤 레이어와도 맞지 않는 이름은 알려 줍니다.
- **읽지 못한 텍스트.** 글자 없이 온 텍스트 레이어를 문서 머리와 그 줄에 표시합니다.
- **이미지를 채운 도형의 모양.** 네모가 아닌 벡터는 외곽선을 CSS `clip-path` 에 쓰는 path 로, 부채꼴·고리 모양 타원은 각도와
  구멍 크기로 적습니다. 외곽선이 증거에 없거나 600자를 넘으면 `⚠` 로 알립니다. 부모에 잘려 내보낸 PNG 가 레이어보다 작으면
  PNG 가 덮는 영역(`drawn`)을 적습니다.
- **크기를 정하는 방식.** 글자에 맞춰지지 않는 텍스트는 `width fixed`·`height fixed` 를 적습니다. 그래픽에도 `fill`·`hug` 를
  적습니다. 비율 잠금은 `aspect ratio locked` 로 적습니다.
- **선에 색이 둘일 때의 순서.** 어느 색이 위인지 적습니다.
- **행렬 없는 회전의 방향.** `relativeTransform` 이 없는 응답에서 회전 부호가 반대로 적히던 것을 고쳤습니다. 지금 `collect` 가
  받는 응답에는 행렬이 있어 영향이 없었습니다.
- **테두리와 안쪽 여백.** 안에 레이어가 있는 테두리에는 `takes no room` 을 붙입니다. CSS 테두리는 안쪽을 그 두께만큼 밀기 때문입니다.
- **눈에 보이지 않는 글자.** spec.md 의 문구는 JSON 문자열이라 앞뒤 공백, 줄바꿈, 줄바꿈 없는 공백이 구별됩니다.
  숨은 레이어의 스타일은 `--all-properties` 와 JSON 에 나옵니다.

### 수정 — 공개 전 2차 벤치마크의 결과를 보고 고친 것

2차 벤치마크는 이 수정 전의 커밋 `45f1c51` 로 돌렸습니다. 아래 둘은 그 결과를 본 뒤에 바꾼
것입니다. 바꾼 커밋 `6e88572` 로는 투명도 결함이 사라졌는지만 다시 확인했습니다(Haiku 5.5, 공개 화면 3개를 5번씩.
그림 12곳을 5번씩 세어 `45f1c51` 은 60개 중 57개, `6e88572` 는 60개 중 0개가 흐렸습니다). 전체 점수는 다시 재지 않았습니다. 이 버전의 `spec.md` 는 제품 이름이 찍히는 줄만 `6e88572` 와 다릅니다.

- **두 번 적용되던 투명도.** 레이어를 내보낸 파일에는 그 레이어의 투명도가 이미 들어 있습니다. 이미지를 채운 레이어에
  대해서는 이 말이 스킬에만 있고 `spec.md` 에는 없어서, `spec.md` 만 받은 모델이 투명도를 한 번 더 넣어 그림이 흐려졌습니다. 세 모델의 화면에서 네 곳을 세면 60개 중 28개입니다. 이제 이미지를 채운
  레이어와 `graphic` 의 투명도에 `which an export of this layer already has` 를 붙이고, 문서 머리에도 다시 넣지 말라고 적습니다.
- **줄마다 밀리던 줄 높이.** Figma 는 줄 높이가 22.4 인 글을 한 줄에 22px 로 그리는데, spec 은 22.4 만 적었습니다. CSS 로 쌓으면
  줄마다 0.4px 씩 아래가 밀립니다. 이제 `16/22 (Figma 22.4)` 처럼 그린 값을 앞에, Figma 의 원래 값을 괄호 안에 적습니다. 글꼴의
  기본 줄 높이는 `14/17 (Figma normal 16.8)` 처럼 적습니다. 글자 상자의 높이로 다른 답이 나올 수 없을 때만 그렇게 적고, 그 밖에는
  원래 값을 그대로 둡니다. JSON 의 `style` 은 지금까지처럼 Figma 의 원래 값입니다.

### 추가

- **`collect-graphics`.** spec 이 가리키는 아이콘·로고·일러스트를 SVG(또는 PNG)로 받습니다. 요청은 보통 한
  번이고, 번들을 만든 파일 버전을 지정해 보냅니다. 토큰은 `api.figma.com` 에만 보내며, 이미 받은 파일은 다시 요청하지 않습니다.

### 수정 — 요청 한도가 작은 플랜에서의 수집

- **며칠씩 말없이 기다리던 문제.** 무료 플랜 파일의 한도에 닿으면 Figma 가 며칠짜리 `Retry-After` 를 보내는데, 그
  시간을 그대로 기다렸습니다. 이제 60초(`--max-wait`)를 넘는 대기는 하지 않고, 실행 한 번의 대기를 모두 합해 5분을
  넘기지 않습니다. 5초 이상 기다릴 때는 stderr 에 알립니다.
- **한도에 닿으면 멈추고 이유를 말합니다.** 남은 요청을 보내지 않고, 플랜과 한도 종류, 다시 시도할 때까지 남은 시간을
  적습니다. 수집한 것은 남고 같은 명령이 나머지만 요청합니다. 버전 조회부터 막혔거나 새 버전에서 아무것도 받지
  못했으면 이전 증거를 건드리지 않습니다(`exit 1`).
- **요청 수를 줄였습니다.** 노드마다 하나씩 보내던 요청을 하나로 모으고, 이미 받은 렌더 PNG 는 다시 요청하지 않습니다.
  Figma 가 크기 때문에 거부하거나 제때 답하지 않으면 반으로 나눠 다시 요청하고, 서버 오류에는 나누지 않습니다. 중단된 실행은 다시
  실행하면 이어집니다. 노드 파일은 지금처럼 노드마다 하나이고, 응답에서 잘라 낸 파일은
  manifest 에 `slice` 와 전체 응답의 해시(`fullResponseSha256`)를 적습니다.
- **다른 프레임을 수집해도 앞서 받은 프레임을 버리지 않습니다.** 같은 버전이면 manifest 의 `keptNodes` 에 남겨 두고,
  다시 필요할 때 그 프레임은 다시 요청하지 않습니다. 새 버전에서 아무것도 받지 못하면 이전 증거가 그대로 남습니다.
- **버전은 `/meta` 에서 먼저 읽습니다.** 한도가 훨씬 넉넉한 엔드포인트입니다. 토큰에 `file_metadata:read` 가 없으면
  이전처럼 파일 엔드포인트를 쓰고, 어느 쪽이었는지 manifest 의 `fileVersionSource` 에 적습니다. `/meta` 응답에 든 사람
  정보는 저장하지 않습니다.

### 수정 — 증거의 정확성

- **다른 파일의 증거 재사용.** `collect` 는 `fileKey` 와 `fileVersion` 이 모두 같을 때만 이전 증거를 재사용하고, 직전
  실행이 통과시킨 노드만 씁니다. 파일이나 버전이 바뀌면 이전 실행이 남긴 파일을 지웁니다.
- **응답 버전 확인.** nodes 응답의 `version` 이 고정한 버전과 다르면 그 노드는 실패입니다(`exit 2`). images 응답은
  필드가 있을 때만 비교합니다. 필드가 없는 노드는 실패가 아니라 `versionUnconfirmedNodeIds` 에 기록합니다.
  `compile` 도 노드 파일마다 다시 대조해 다르면 실패합니다(`exit 1`).
- **남의 파일을 덮어쓰지 않습니다.** 증거 디렉터리에 이 도구가 쓰지 않은 파일이 같은 이름으로 있으면
  `.1.kept` 처럼 번호를 붙여 옮기고 알립니다. 같은 디렉터리에 두 실행이 동시에 쓰는 것도 막습니다. Windows 와
  잠금을 지원하지 않는 파일 시스템에서는 막지 못하고, 뒤의 경우에는 stderr 로 알립니다.
- **PNG 검사.** REST 렌더와 MCP 스크린샷이 같은 헤더 검사(시그니처, 13바이트 IHDR, 양수 크기, 픽셀 수 상한)를 씁니다.
  픽셀을 읽지는 않으므로 "헤더 확인" 까지만 보장합니다.

### 수정 — 안전

- **출력 경로.** `collect`·`compile`·내보내기가 쓰는 모든 경로를 확인합니다. 출력 디렉터리 밖을 가리키는 심볼릭 링크가
  있으면 아무것도 쓰기 전에 거부합니다.
- **토큰.** 토큰 파일 오류가 파일 내용을 인용하지 않습니다. 응답 본문에 토큰이 들어 있으면 디스크에 쓰지 않습니다. JSON·URL·XML
  방식으로 이스케이프한 것도 찾습니다.
  여러 서비스가 함께 쓰는 `.env` 에서는 Figma 줄만 쓰고, 그런 줄이 없으면 거부합니다.
- **생성된 증거의 커밋 방지.** `collect` 와 `compile` 이 출력 디렉터리에 `*` 만 적은 `.gitignore` 를 씁니다. 이미 있으면
  고치지 않고, 저장소 루트에는 쓰지 않습니다. 그래서 출력이 무시되지 않으면 stderr 로 경고합니다.

### 수정 — 실행 환경

- **추출 경로의 제3자 의존성.** 스크린샷 크기를 읽으려고 쓰던 Pillow 를 표준 라이브러리로 바꿨습니다.
- **복사해도 실행되지 않던 예시.** 문서의 셸 예시를 zsh 와 bash 에 그대로 붙일 수 있게 고치고 테스트로 고정했습니다.
  앞 명령이 실패하면 뒤 명령이 이전 증거로 spec 을 만들지 않도록 `&&` 로 이었습니다.
- **다른 버전을 실행하던 스킬.** 스킬은 자기 디렉터리의 실행 파일을 씁니다. 그 경로를 모를 때만 설치된 사본을 찾고,
  마켓플레이스 사본은 설치된 것이 없을 때만 씁니다. `CLAUDE_PLUGIN_ROOT` 가 없는 환경(Codex 등)에서도 동작합니다.
- **버전.** `exact_design_spec.__version__` 이 `0.1.0` 이었습니다. 모든 버전 선언을 `1.0.0` 으로 맞추고
  `scripts/check-version.sh`·CI 가 검사합니다. `vendor-assets` 의 User-Agent 도 이 값을 씁니다.

### 문서

- `README.md` 는 영어, `README.ko.md` 는 한국어입니다. 한 줄 가치 제안, 3단계 빠른 시작, 터미널 경로, 결과물,
  실제 출력 예시, 종료 코드, spec 읽는 법, 알려진 한계를 먼저 두고 검증 모드는 한 단락으로 줄였습니다.
- `docs/`, `SECURITY.md`, 스킬을 새 이름과 추출 중심으로 고쳤습니다. 스킬 설명과 Codex `interface`
  (`shortDescription`·`longDescription`·`defaultPrompt`)·`agents/openai.yaml` 도 추출 중심으로 바꿨습니다.

## [0.7.1] — 2026-09-14

### 수정

- **Codex 에서 훅이 매 이벤트마다 실패하던 문제.** `hooks/hooks.json` 이 `"command": "python3"` + `"args": [...]`
  형식이었는데, Codex 의 훅 스키마에는 `args` 필드가 없어 인자 없는 `python3` 가 실행되고 stdin 의 JSON
  페이로드를 스크립트로 읽다 SyntaxError 로 끝났다(SessionStart·UserPromptSubmit·PreToolUse·PostToolUse·Stop
  전부). 한 줄 명령 문자열 `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/harness_hook.py" <Event>` 로 바꿨다 —
  Claude Code 도 같은 형식을 쓰고, 두 도구 모두 `${CLAUDE_PLUGIN_ROOT}` 를 치환한다.
- **`isFixed`·STAR `count`/`starInnerScale` 를 preserved-opaque 로 분류.** Figma REST 가 legacy `isFixed` 와
  별 모양 기하를 돌려주는데 어느 목록에도 없어 회계 위반이 났다. 게이트 계약이 없는 속성이라 opaque 로 둔다.

### 추가

- 캡처 계획의 `allowedOrigins` 로 localhost 의 다른 포트(mock 백엔드 등)를 허용한다.

### 문서

- "Codex 에는 훅이 없다" 는 옛 안내를 정정했다. Codex 도 플러그인 훅을 실행하며, 세션에서 `/hooks` 로 한 번
  신뢰해야 켜진다.

## [0.7.0] — 2026-09-11

추출은 열고, 검증은 잠갔습니다. 문서를 읽고 바로 써 볼 사람에게 필요한 것은 사양 문서 하나이고,
게이트와 강제 훅은 구현물이 있고 판정에 동의한 뒤에나 의미가 있기 때문입니다.

### 변경 (호환성 깨짐)

- **기본 모드가 `extract` 입니다.** `collect`·`compile`·`export-design`·`export-copy`·`mode` 만 동작하고,
  `propose-slots`·`propose-reuse`·`vendor-assets`·`snapshot-template`·`validate`·`serve-report` 는
  잠금 안내와 함께 `exit 1` 로 거부됩니다(파일을 건드리기 전에).
- **캡처 어댑터(`adapters/playwright-capture.mjs`)도 같은 잠금을 봅니다.** 추출 모드에서는 출력 디렉터리를
  만들기 전에 거부합니다.
- **강제 훅은 검증 모드에서만 동작합니다.** 추출 모드에서는 SessionStart·UserPromptSubmit·PreToolUse·
  PostToolUse·Stop 전부 무반응이고 상태 파일도 만들지 않습니다. `harness_hook.py scope --set` 도 거부됩니다.
  `pause`·`reset` 은 정리용이라 그대로 됩니다. 이미 있던 `state.json` 은 지우지 않으며, 잠금을 풀면
  기존 만료 규칙 아래에서 그대로 재개됩니다.
- 기존처럼 검증을 쓰던 디렉터리는 한 번 `figma-lossless mode --set verify` 를 실행하면 이전과 같습니다.
  `FIGMA_LOSSLESS_MODE=verify` 는 그 프로세스만 풀고 훅은 켜지 않습니다(훅은 Claude Code 를 띄운 환경만 봅니다).

### 추가

- `figma-lossless mode [--set extract|verify] [--clear]` — 모드 확인·해제·잠금.
  파일은 `<cwd>/.figma-lossless/mode.json` 이고 현재 디렉터리에서 위로 가장 가까운 것을 씁니다.
  유효한 환경변수 `FIGMA_LOSSLESS_MODE` 가 파일보다 우선하고, 잘못된 값은 무시하고 다음 출처로 넘어갑니다
  (오타만으로 검증이 풀리지 않습니다). `mode --set` 은 파일에 쓴 값이 아니라 **유효 모드**를 보고합니다.
- `src/figma_lossless/mode.py` 와 훅의 `_resolve_mode` 가 같은 규칙을 쓰는지 테스트로 고정했습니다(`tests/test_mode.py`).

### 문서

- README 를 601줄에서 절반 이하로 줄이고 추출 절차만 남겼습니다. 게이트 12개·검증 절차·설정·승인 편차·
  훅 FSM·설계 근거·알려진 한계·파이프라인 도식은 **[docs/verification.md](./docs/verification.md)** 로
  옮겼습니다. 설치 확인·갱신·제거·부트스트랩 환경변수는 README 에 한 줄씩 남겼고, "이 설계가 나온 실패"·
  "답하는 질문" 표는 검증 문서 머리로 옮겼습니다. 삭제한 것은 옛 README 의 중복 설명뿐입니다.
- `compile` 은 회계 위반이 있어도 `exit 0` 입니다. 옛 README 가 "실패" 로 읽힐 수 있게 적었던 부분을
  "출력의 `accountingViolations` 를 봐야 한다" 로 고쳤습니다(동작 변경 없음).
- 스킬(`SKILL.md`)에 모드 절을 추가했습니다: 기본 산출물은 사양 문서이고, 잠금 해제는 사용자의 결정입니다.

## [0.6.0] — 2026-09-02

첫 공개 릴리스입니다. 동작은 0.5.0과 같고, 이름과 문서 동선만 바뀌었습니다.

### 변경 (호환성 깨짐)

- **이름을 `figma-lossless` 하나로 통일했습니다.** 이전에는 저장소·CLI·파이썬 모듈이 각각
  `figma-lossless-design-harness` / `figma-harness` / `lossless_figma_harness`로 갈라져 있었습니다.
  - CLI: `figma-harness` → **`figma-lossless`**
  - 모듈: `import lossless_figma_harness` → **`import figma_lossless`**
  - 상태 디렉터리: `<cwd>/.figma-harness/` → **`<cwd>/.figma-lossless/`**
  - 환경변수: `FIGMA_HARNESS_*` → **`FIGMA_LOSSLESS_*`**
    (`FIGMA_LOSSLESS_CACHE_DIR`, `FIGMA_LOSSLESS_NO_BOOTSTRAP`, `FIGMA_LOSSLESS_BOOTSTRAPPED`)
  - 캐시: `~/.cache/figma-lossless-design-harness/` → **`~/.cache/figma-lossless/`**
  - 플러그인: `figma-lossless@figma-lossless-dev`로 재설치해야 합니다.

### 문서

- README의 첫 동선을 **추출**(`collect` → `compile` → `export-design`)에서 끝나도록 바꿨습니다.
  Figma 토큰만 있으면 브라우저 캡처나 계약 작성 없이 사양 문서까지 도달합니다.
  `validate`와 게이트 12개는 "더 나아가려면"으로 옮겼습니다. 기능은 그대로입니다.
- 예제를 일반 로그인 화면(`examples/sign-in/`)으로 바꿨습니다.
- **[게이트 설계 근거](./docs/gate-design-rationale.md)** 를 새로 실었습니다. 게이트 판정이 왜 이
  모양인지, 그리고 어떤 "개선"이 실제로는 후퇴인지를 담았습니다.

### 테스트

- 실제 `collect` 번들로 회계를 검증하는 테스트가 하드코딩된 로컬 경로 대신
  `FIGMA_LOSSLESS_REAL_BUNDLE` 환경변수를 읽습니다. 변수가 없으면 건너뜁니다.

## [0.5.0] — 2026-09-02

시안 예시 값이 제품 코드에 남는 것을 검사가 **강요하던** 구조를 뒤집은 릴리스입니다.
이전에는 실제 사용자 데이터를 연결하면 `copy` 게이트에 걸려 떨어졌습니다.

### 추가

- **`data-contract.json`** — 사람이 확정한 "데이터 자리" 계약. 그 자리는 시안과의 정확 일치 대신
  연결 여부를 검사합니다. 캡처된 값이 시안 예시 값과 같으면 `slot-not-bound`(hard),
  비어 있으면 `slot-empty`, 선언한 형식과 다르면 `slot-shape-mismatch`.
- **`propose-slots`** — 어느 텍스트가 데이터 자리인지 후보를 제안합니다. 같은 화면의 여러 벌에서
  끝까지 바뀌지 않는 값을 찾는 방식입니다. 화면 묶기는 프레임 이름이 아니라 구조의 닮은 정도
  (요소 이름 구성의 Jaccard, 기본 0.8)로 합니다.
- **`propose-reuse`** — 레포에 이미 있는 코드를 재사용 후보로 제안합니다. 인덱스는 호출자가
  제공하며 하네스는 어떤 언어도 파싱하지 않습니다.
- **`product-route` 게이트** (12번째) — 데이터 자리가 선언된 화면을 실제 제품 라우트에서도
  캡처했는지 확인합니다. 캡처가 없으면 `product-route-unverified`이며 **승인할 수 없습니다.**
- **`validate --actual-b`** — 서로 다른 데이터로 두 번 캡처해, 값이 바뀌지 않는 자리를 찾습니다.
- 캡처 계획의 화면별 **`routeKind`** (`"fixture"` | `"product"`). 제품 라우트는 Figma 노드 id 대신
  `data-slot="<binding>"`만 수집합니다.
- 게이트 설정 키 `requireDataContract`(기본 `false`), `requireProductRouteCheck`(기본 `false`).
- `LICENSE`(MIT) 파일과 `pyproject.toml`의 `license` 항목. 이전에는 플러그인 매니페스트만
  MIT라고 선언하고 전문이 없었습니다.

### 변경

- **README를 문제 진술로 시작하도록 재구성했습니다.** 이전에는 정의 없는 요약 문장과 내부 구조
  설명이 먼저 나오고, 실행 가능한 명령이 111번째 줄에 있었습니다. 설계 근거는 한 글자도 지우지 않고
  아래로 옮겼습니다.
- 제품 라우트만 캡처된 화면은 **디자인 검증이 끝난 화면으로 세지 않습니다**(`product-verified-only`).
  화면별 통과 표시도 그 화면에서 실제로 측정한 결과만 반영합니다 — 이전에는 다른 화면의 게이트
  상태가 복사됐습니다.
- 데이터 계약은 컴파일 시 **컴파일된 화면과 대조**합니다. 없는 노드를 가리키거나 `designExemplar`가
  시안 원문과 다르면 hard 실패입니다.

### 수정

- 가시성 정보가 없는 과거 캡처를 "숨겨진 슬롯"으로 단정하던 문제. 이제 `slot-visibility-unknown`
  (승인 불가)으로 구분해 보고하고, 값 판정은 그와 무관하게 계속 실행합니다.
- 테스트 픽스처의 이메일을 합성 주소로 바꿨습니다.

### 호환성

- **계약을 주지 않으면 동작이 바뀌지 않습니다.** 기존 번들로 검증하면 이전과 같은 결과가 나옵니다.
  다만 실행당 1회 `data-contract-absent` 경고가 남습니다.
- 캡처 계획에 `routeKind`가 없으면 `"fixture"`로 동작합니다.
- 게이트가 11개에서 **12개**로 늘었습니다. 게이트 수를 세는 자동화가 있다면 갱신이 필요합니다.

### 검증

- 테스트 **471개 통과** (0.4.0 시점 369개).
- 독립 품질 감사 2회에서 나온 BLOCK 지적을 모두 반영했습니다.

## [0.4.0] — 2026-08-12

- 디자인 사양 모드(`export-design`)와 훅의 `design-spec` 스코프.
- 아무것도 측정하지 않은 게이트를 통과로 처리하던 구멍을 막았습니다(`must_evaluate`).
- `flow`·`component` 계약을 기본 필수로 전환했습니다.
- 승인 편차를 denylist에서 **allowlist**로 바꿨습니다. denylist였을 때는 "아직 검증하지 않음"
  종류가 설정 세 줄로 통과됐습니다.
- `copy`·`style` 게이트가 폼 컨트롤(`value`/`placeholder`/`::placeholder`)을 읽습니다.
- 캡처 성능 개선.

## [0.3.0] — 2026-08-05

- 첫 공개 가능 형태. 수집·컴파일·검증 파이프라인과 강제 훅.
