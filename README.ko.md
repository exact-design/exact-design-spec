# Exact Spec for Figma

[English](./README.md)

<p align="center">
  <strong>Figma 프레임을 에이전트가 그대로 구현할 수 있는 사양서로 바꿉니다. 값 하나도 조용히 빠지지 않습니다.</strong>
</p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-1.0.0-blue">
  <img alt="license" src="https://img.shields.io/badge/License-MIT-yellow.svg">
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-brightgreen">
</p>

Claude Code·Codex 플러그인으로, 또는 터미널 CLI 로 씁니다. 주 경로는 Python 3.9+ 표준 라이브러리만 쓰므로 따로 설치할 패키지가 없습니다.

이전 이름은 `figma-lossless` 입니다. 1.0 에서 이름을 모두 바꾸고 강제 훅을 은퇴시켰습니다. [변경 이력](./CHANGELOG.md)을 보세요.

"Figma" 는 이 도구가 무엇을 읽는지 설명하려고만 씁니다. 이 프로젝트는 Figma, Inc. 가 만들거나 보증한 것이 아닙니다.

## 왜 필요한가

에이전트에게 Figma 링크를 주고 "이대로 만들어 줘"라고 하면 시안은 말로 요약되는 순간 뭉개집니다. `#F7F8F9`는 "연한 회색"이 되고, 8px 간격은 "약간의 여백"이 됩니다. 이 도구는 지정한 프레임의 Figma REST 데이터를 파일 버전 하나에 고정해 받고, Figma 가 돌려준 속성을 하나하나 회계 처리해 정확한 값이 담긴 문서를 만듭니다. 값으로 바꾸지 못한 것은 못 바꿨다고 적습니다. 그래서 표현하지 못한 그라디언트가 "원래 없던 그라디언트"로 오해되지 않습니다.

## 빠른 시작

**1. 플러그인 설치.** Claude Code 에서는:

```bash
claude plugin marketplace add joonseong11/exact-spec
claude plugin install exact-spec@exact-spec
```

Codex 에서는:

```bash
codex plugin marketplace add joonseong11/exact-spec
codex plugin add exact-spec@exact-spec
```

**2. Figma 토큰.** personal access token 을 만들어 `~/.figma-token` 에 저장합니다. 스코프는 `file_content:read`(필수)와 `file_metadata:read`(권장, 실행마다 [횟수 제한이 있는 요청](#figma-요청-제한)을 한 번 아낍니다)입니다. 토큰만 적어도 되고 `FIGMA_TOKEN=figd_...` 한 줄로 적어도 됩니다(`export` 를 붙여도 됩니다).

**3. 에이전트에게 요청.** 링크 자리에 구현할 프레임의 URL 을 붙입니다.

```text
/exact-spec 이 Figma 프레임의 구현 사양을 뽑아줘: https://www.figma.com/design/AbC123/Shop?node-id=12-34
```

에이전트가 프레임을 수집·컴파일해 `spec.md` 를 건넵니다. 나중에 검증을 돌릴 의무는 생기지 않습니다.

## 터미널

git 에서 한 번 설치합니다(PyPI·npm 패키지는 없습니다).

```bash
pipx install git+https://github.com/joonseong11/exact-spec
```

`uv tool install` 도 같은 주소를 받습니다. 설치 없이 실행하려면:

```bash
uvx --from git+https://github.com/joonseong11/exact-spec exact-spec --help
```

명령은 세 개입니다. 두 값 모두 프레임 URL 에서 가져옵니다. 파일 키는 `/design/` 다음 부분이고, `node-id=12-34` 는 `12:34` 로 바꿉니다. 프레임이 여럿이면 쉼표로 잇습니다.

```bash
FILE_KEY="AbC123"
NODE_IDS="12:34,12:56"

exact-spec collect --file-key "$FILE_KEY" --node-ids "$NODE_IDS" --output evidence --include-images
exact-spec compile --rest-input evidence --output bundle --feature-id my-feature
exact-spec export-design --bundle bundle --output spec.md
```

구현할 필요가 없는 레이어를 안쪽까지 통째로 빼려면:

```bash
exact-spec export-design --bundle bundle --output spec.md --exclude "Status Bar,Home Indicator"
```

일부 화면만 내보내려면(spec 에 번들의 화면 중 몇 개를 다루는지 적힙니다):

```bash
exact-spec export-design --bundle bundle --output home.md --screens "12:34"
```

같은 내용을 JSON 으로 받거나, 0 인 값과 숨은 레이어의 스타일까지 담은 Markdown 으로 받으려면:

```bash
exact-spec export-design --bundle bundle --output spec.json --format json
exact-spec export-design --bundle bundle --output spec.md --all-properties
```

메시지 카탈로그와 대조할 문구만 JSON 이나 CSV 로 뽑으려면:

```bash
exact-spec export-copy --bundle bundle --output copy.json
exact-spec export-copy --bundle bundle --output copy.csv --format csv
```

설치하지 않고 소스 체크아웃에서 실행하려면:

```bash
PYTHONPATH=src python3 -m exact_spec --help
```

### 토큰 처리

`collect` 는 `~/.figma-token`, `--token-file` 로 지정한 파일, 환경변수 `FIGMA_TOKEN` 중에서 토큰을 읽고 `api.figma.com` 에만 보냅니다. 여러 서비스가 함께 쓰는 `.env` 라면 `FIGMA_TOKEN` 이나 `FIGMA_..._TOKEN` 줄만 쓰고 나머지는 무시합니다. 다른 변수만 있고 그런 줄이 없으면 거부합니다. 다른 서비스의 시크릿을 Figma 로 보내지 않기 위해서입니다. 오류 메시지는 파일 내용을 인용하지 않고, 토큰이 들어 있는 응답은 디스크에 쓰지 않습니다.

### Figma 요청 제한

Figma 는 시안을 돌려주는 엔드포인트의 호출 횟수를 제한합니다. 한도는 파일이 속한 플랜을 따르고, 무료 플랜의 파일은 한 달에 쓸 수 있는 횟수가 적습니다. 그래서 `collect` 는 되도록 적게 요청합니다.

| 횟수 제한이 있는 요청 | 실행 한 번에 |
|---|---|
| 프레임 전부를 한꺼번에 | 1 |
| 렌더 PNG(`--include-images` 를 줄 때) | 1 |
| 파일 버전(토큰에 `file_metadata:read` 가 없을 때) | 1 |

프레임이 아주 많거나 Figma 가 한 번에 돌려주지 못하면 더 듭니다. 현재 파일 버전으로 이미 수집한 프레임과 이미지는 다시 요청하지 않습니다. 필요한 프레임은 `--node-ids` 하나에 모두 적으세요. 프레임마다 명령을 따로 실행하면 그 횟수만큼 듭니다.

한도에 닿으면 `collect` 는 멈추고 Figma 가 언제 다시 받아 주는지 알려 줍니다. 며칠 뒤일 수도 있습니다. 그때까지 수집한 것은 남아 있으니, 그 시간이 지난 뒤 같은 명령을 다시 실행하면 나머지만 요청합니다. 더 일찍 실행해도 소용없습니다. 60초까지는 기다렸다가 다시 시도하고, 이 값은 `--max-wait` 로 바꿉니다. 한도는 Figma 가 언제든 바꿀 수 있으니 [Figma 의 안내](https://developers.figma.com/docs/rest-api/rate-limits/)를 확인하세요.

## 결과물

| 파일 | 내용 |
|---|---|
| `evidence/` | 파일 버전 하나에 고정한 Figma REST 응답(프레임마다 파일 하나)과 SHA-256, 렌더 PNG(헤더만 검사하고 픽셀은 읽지 않습니다). 무엇을 요청했고 무엇이 왔는지 기록합니다. |
| `bundle/` | 컴파일된 Design IR 과 속성 회계. 기계용 형태이고 내보내기의 입력입니다. |
| `spec.md` | 읽을 수 있는 문서 하나. Figma 의 부모/자식 순서대로 요소 트리, 노드마다 정확한 문구, 치수·색·폰트·효과·레이아웃·글자 범위별 스타일·디자인 토큰. 시안에서 숨긴 레이어는 "must not render" 로 명시합니다. |
| `copy.json` | Figma 에 저장된 그대로의 모든 문구(공백·줄바꿈 포함)와 노드 id·화면·`visible`. 숨은 레이어의 문구도 `visible: false` 로 들어갑니다. |

`evidence/`·`bundle/` 에는 로컬 경로와 임시 URL 이 들어가므로 `collect` 와 `compile` 이 그 디렉터리에 `*` 만 적은 `.gitignore` 를 씁니다. 이미 있는 `.gitignore` 는 고치지 않고, git 저장소 루트에는 쓰지 않습니다. 그래서 출력이 무시되지 않는 상태로 남으면 stderr 로 경고합니다.

## 종료 코드

| 명령 | `0` | `2` | `1` |
|---|---|---|---|
| `collect` | 고정한 버전에서 기대한 것을 모두 수집 | 불완전: 노드·이미지 실패, Figma 요청 한도에 닿음, 또는 응답이 고정한 것과 다른 파일 버전을 보고함 | 입력 오류, 쓸 수 있는 토큰 없음, Figma 가 파일 요청을 거부, 또는 아무것도 쓰기 전에 한도에 닿아 멈춤(이전 증거는 그대로) |
| `compile` | 컴파일됨. 빠진 화면은 stderr, `accountingViolations` 는 출력에 | | 입력 오류, 또는 manifest 와 다른 파일 버전의 증거 |
| `export-design` | spec 작성 | 거부: 요청한 화면이 수집되지 않음, 번들에 화면이 없음, 선택한 화면에 회계 위반이 있음 | 입력 오류 |
| `export-copy` | 작성 | 거부: 요청한 화면이 수집되지 않음, 번들에 화면이 없음 | 입력 오류 |

옵션을 잘못 쓰거나 필수 인자를 빠뜨린 사용법 오류는 어느 명령이든 `2` 로 끝나고 `usage:` 로 시작하는 줄을 출력합니다.

`compile` 은 화면이 빠졌거나 회계 위반이 있어도 `0` 으로 끝납니다. 막는 쪽은 내보내기입니다. 그래도 내보내려면 아래처럼 합니다. 빠진 내용은 spec 에 적히고, 문구 내보내기에서는 stderr 와 출력 요약에 남습니다.

```bash
exact-spec export-design --bundle bundle --output spec.md --allow-incomplete
exact-spec export-copy --bundle bundle --output copy.json --allow-incomplete
```

## Fidelity 요약 읽는 법

`spec.md` 맨 위에 Fidelity 블록이 있습니다.

```text
- Compiled: 39 property kinds across 8 nodes; values below are exact.
- Not compiled: 7 — each is marked `⚠ Not compiled` on its node; implement it from the raw evidence.
- Preserved opaque: 17 property kinds kept verbatim in the evidence. Metadata is not repeated here; one that changes the result is stated on its node unless it has its default value.
- Accounting violations: 0
- Unresolved variables: 1 — the value is exact, only the token name is unknown; the variable id is on the node. Compile with `--variable-defs` to name them.
```

- **Compiled** 는 정확한 값입니다. 적힌 그대로 구현합니다.
- **Not compiled** 는 Figma 가 돌려줬고 도구도 아는 값인데 표현하지 못하는 것입니다(예: `GRADIENT_RADIAL` fill, 벡터 외곽선, 마스크). 해당 노드에 `⚠ Not compiled: ...` 줄로 남습니다. 화면 제목 아래에 적힌 원본 증거 파일에서 값을 읽거나, 시안 담당자에게 미결이라고 알리세요. 이 숫자가 0 보다 크면 spec 을 완결본으로 취급하지 마세요.
- **Preserved opaque** 는 증거에 그대로 둔 속성입니다. 식별자 같은 메타데이터는 spec 에 다시 적지 않습니다. 회전·클리핑·점선 테두리처럼 결과를 바꾸는 속성은 기본값이 아니면 해당 노드의 "also set in Figma" 아래에 적습니다.
- **Accounting violations** 는 컴파일러가 아예 분류하지 못한 속성입니다. 하나라도 있으면 `export-design` 이 거부하고, `--allow-incomplete` 를 주면 하나하나 나열합니다.
- **Unresolved variables** 는 디자인 토큰에 묶여 있지만 그 이름이 증거에 없는 값입니다. 값은 정확하고 옆에 변수 id 가 적힙니다.
- **Unreadable text nodes** 는 Figma 가 글자 없이 돌려준 텍스트 노드입니다. 문구가 빠졌다는 뜻이라 있을 때만 이 줄이 나오고 노드마다 나열합니다.

이미지 fill 도 같은 방식으로 표시합니다. 이 도구는 이미지를 내려받지 않으므로, 자산 목록이 비어 있다고 시안에 이미지가 없다는 뜻은 아닙니다.

화면이 빠졌거나 `--screens` 로 일부만 내보냈다면 Fidelity 블록 위에 그 사실을 적습니다. 선택하지 않은 화면이라도 문제가 있으면 이름을 적습니다.

## 알려진 한계

- 추출은 Figma 데이터만큼만 완전합니다. 안 그린 상태, 반응형 의도, 로케일 규칙은 파일에 없으니 PRD 나 사람이 정해야 합니다.
- 일부 값은 표현하지 못하고 `Not compiled` 로 나열합니다(방사형 등 비선형 그라디언트, 레이어 blend mode, 벡터 외곽선, 마스크, 그리드 오토 레이아웃). 드러낼 뿐 해결한 것은 아닙니다.
- 이미지 fill 은 감지하지만 이미지 바이트는 받지 않습니다.
- 변수(디자인 토큰) 이름은 Figma MCP `get_variable_defs` 결과를 `--variable-defs` 로 넘겨야 나옵니다. REST Variables API 는 Enterprise 전용입니다.
- 렌더 PNG 는 헤더(시그니처, IHDR 청크, 크기)만 검사합니다. 픽셀은 읽지 않습니다.
- MCP 폴백(`compile --input`)은 스타일 계약이 좁고, 문구가 원문 그대로가 아니라 앞뒤 공백을 잘라낸 것이며, 수집 완전성 증명이 없습니다.
- 검증 모드(아래): "슬롯에 실제 데이터가 들어갔다"는 검사는 진짜 API 에 연결됐다는 증명이 아닙니다. 로케일마다 형식이 바뀌는 데이터(`1` / `1개`)는 고정 문구로 잘못 판정될 수 있습니다. 동작은 사람이 쓴 E2E 가 검증하는 만큼만 확인합니다. 픽셀 비교는 허용치 기반의 보조 수단입니다.

## 검증 모드 (실험)

잠겨 있는 실험적 검증 모드도 있습니다. 구현물을 Playwright 로 캡처해 컴파일된 계약과 12개 게이트로 대조합니다. 기본은 꺼져 있고, 지원하는 제품의 범위 밖이며, 바뀔 수 있습니다. 검증이 끝날 때까지 세션을 붙잡던 Claude Code·Codex 훅은 1.0 에서 은퇴했습니다. 이 도구에서 이점이 확인되지 않은 채 마찰과 설정 단계만 늘렸기 때문입니다. 훅은 태그 `v0.7.1` 에 남아 있습니다. 잠금을 푸는 방법은 [docs/verification.md](./docs/verification.md) 를 보세요(Pillow 용 `verify` extra 가 필요합니다).

## Benchmark

Benchmark results will be published here.

## 문서

| 문서 | 언제 읽나 |
|---|---|
| [스킬](./skills/exact-spec/SKILL.md) | 에이전트가 따르는 절차 |
| [아키텍처](./docs/architecture.md) | 수집·컴파일·내보내기가 어떻게 나뉘는지 |
| [검증 모드](./docs/verification.md) | 실험적 게이트와 설정 |
| [게이트 설계 근거](./docs/gate-design-rationale.md) | 게이트 판정이 왜 이 모양인지 |
| [예제 계약](./examples/sign-in/) | 검증 모드 계약 파일 4종의 모양 |
| [보안](./SECURITY.md) | 증거에 무엇이 들어 있고 어떻게 다루나 |
| [변경 이력](./CHANGELOG.md) | 릴리스마다 무엇이 바뀌었는지 |

## 개발

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
bash scripts/check-version.sh
```

## 라이선스

[MIT](./LICENSE)
