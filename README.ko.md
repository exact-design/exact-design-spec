# Exact Design Spec

[English](./README.md)

<p align="center">
  <strong>Figma 시안의 값을 정확하게 뽑아 코딩 에이전트에게 넘기는 사양서로 만듭니다.</strong>
</p>

<p align="center">
  Claude Haiku 5.5 의 아이콘·박스 검사 통과율은 <strong>100%</strong> 였고, Figma MCP 를 쓰면 <strong>65&#8288;–&#8288;71%</strong> 였습니다.<br>
  Opus 5.5 는 Figma MCP 보다 정확했지만 REST JSON 보다는 덜 정확했습니다.<br>
  화면 3개, 화면마다 5회의 중앙값입니다. <a href="#평가">평가</a>
</p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-1.0.0-blue">
  <img alt="license" src="https://img.shields.io/badge/License-MIT-yellow.svg">
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-brightgreen">
</p>

Figma 시안의 값을 정확하게 뽑는 도구입니다. Claude Code·Codex 플러그인으로, 또는 터미널 CLI 로 씁니다. 주 경로는 Python 3.9+ 표준 라이브러리만 쓰므로 따로 설치할 패키지가 없습니다.

## 빠른 시작

**1. 플러그인 설치.** Claude Code 에서는:

```bash
claude plugin marketplace add exact-design/exact-design-spec
claude plugin install exact-design-spec@exact-design-spec
```

Codex 에서는:

```bash
codex plugin marketplace add exact-design/exact-design-spec
codex plugin add exact-design-spec@exact-design-spec
```

**2. Figma 토큰.** personal access token 을 만들어 `~/.figma-token` 에 저장합니다. 스코프는 `file_content:read`(필수)와 `file_metadata:read`(권장, 실행마다 [횟수 제한이 있는 요청](#figma-요청-제한)을 한 번 아낍니다)입니다. 토큰만 적어도 되고 `FIGMA_TOKEN=figd_...` 한 줄로 적어도 됩니다(`export` 를 붙여도 됩니다).

**3. 에이전트에게 요청.** 링크 자리에 구현할 프레임의 URL 을 붙입니다. Claude Code 에서는:

```text
/exact-design-spec 이 Figma 프레임의 구현 사양을 뽑아줘: https://www.figma.com/design/AbC123/Shop?node-id=12-34
```

Codex 에서는:

```text
$exact-design-spec:exact-design-spec 이 Figma 프레임의 구현 사양을 뽑아줘: https://www.figma.com/design/AbC123/Shop?node-id=12-34
```

에이전트가 프레임을 수집·컴파일해 `spec.md` 를 건넵니다. 나중에 검증을 돌릴 의무는 생기지 않습니다.

## 평가

결과는 모델마다 따로 적었습니다. 정확도 숫자는 아이콘·박스 검사 통과율이고, 화면 3개에서 화면마다 5회 실행한 중앙값입니다.

- **Haiku 5.5: Figma MCP 보다 정확합니다.** 세 화면 모두 100% 였고 MCP 는 65–71% 였습니다. 글자와 픽셀 차이도 더 좋았습니다.
- **Haiku 5.5: 비용은 REST JSON 의 약 절반입니다.** 입력 토큰은 78–86% 적습니다. 정확도는 아이콘·박스에서 한 화면만 앞섰고 나머지는 차이를 찾지 못했습니다. MCP 보다는 비용이 27–37% 적었습니다.
- **Opus 5.5: Figma MCP 보다 정확합니다.** 72–99% 였고 MCP 는 37–45% 였습니다. 글자와 픽셀 차이도 더 좋았습니다.
- **Opus 5.5: REST JSON 보다 덜 정확합니다.** 72–99% 였고 REST JSON 은 98–100% 였습니다. 글자도 덜 정확했고, 픽셀 차이는 한 화면에서 뒤졌습니다.
- **GPT-6.3 Astra: 뚜렷한 차이를 찾지 못했습니다.** 아이콘·박스에서 한 화면만 MCP 보다 앞섰습니다.

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="./docs/evaluation/img/accuracy-haiku.ko.dark.svg"><img alt="아이콘·박스 검사 통과율. Claude Haiku 5.5 · 5회 중앙값 · 높을수록 좋음. 쇼핑 화면, Figma MCP: 64.8%; 쇼핑 화면, REST JSON: 100%; 쇼핑 화면, Exact Design Spec: 100%; 소개 화면, Figma MCP: 70.8%; 소개 화면, REST JSON: 100%; 소개 화면, Exact Design Spec: 100%; 가격 화면, Figma MCP: 71.1%; 가격 화면, REST JSON: 97.9%; 가격 화면, Exact Design Spec: 100%." src="./docs/evaluation/img/accuracy-haiku.ko.light.svg" width="400"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="./docs/evaluation/img/cost-haiku.ko.dark.svg"><img alt="화면 하나의 추정 API 비용. Claude Haiku 5.5 · 5회 중앙값 · 낮을수록 좋음. 쇼핑 화면, Figma MCP: $0.031; 쇼핑 화면, REST JSON: $0.041; 쇼핑 화면, Exact Design Spec: $0.020; 소개 화면, Figma MCP: $0.029; 소개 화면, REST JSON: $0.044; 소개 화면, Exact Design Spec: $0.021; 가격 화면, Figma MCP: $0.026; 가격 화면, REST JSON: $0.038; 가격 화면, Exact Design Spec: $0.018." src="./docs/evaluation/img/cost-haiku.ko.light.svg" width="400"></picture>
</p>

"100%" 는 아이콘과 박스의 위치, 배경색, 테두리, 모서리, 그림자 검사를 모두 통과했다는 뜻입니다. 시안과 완전히 똑같다거나 매번 만점이라는 뜻은 아닙니다. spec 을 받은 Haiku 실행 15회 중 11회가 모든 검사를 통과했고, 가장 낮은 실행은 89.7% 였습니다. 비용은 Claude Code 가 API 요금으로 추정한 값입니다.

### 화면으로 보면

<picture><source media="(prefers-color-scheme: dark)" srcset="./docs/evaluation/img/comparison.ko.dark.png"><img alt="소개 화면의 같은 카드. Figma 시안, Figma MCP 로 만든 화면, Exact Design Spec(커밋 45f1c51)으로 만든 화면. Figma MCP 로 만든 카드는 3px 위에 있습니다. Exact Design Spec 으로 만든 카드는 제자리에 있지만 안의 그림이 너무 흐립니다." src="./docs/evaluation/img/comparison.ko.light.png" width="800"></picture>

Haiku 5.5 가 만든 소개 화면의 같은 카드입니다. 아래는 카드 모서리를 키운 것이고 점선은 시안에서 카드 윗선이 있는 자리입니다.

- **Figma MCP:** 카드가 3px 위에 있습니다. 원래 크기에서는 알아보기 어려운 차이입니다. 이 화면의 카드 6개는 1–3px 씩 위에 있고, 이 카드는 3px 밀린 둘 중 하나입니다.
- **Exact Design Spec:** 카드는 제자리에 있지만 안의 그림이 너무 흐립니다. 평가한 버전 `45f1c51` 의 결함이고 점수에는 드러나지 않습니다. [그 뒤에 고쳤고](./docs/evaluation.ko.md#버전), 확인해 보니 그림 60개 중 흐린 것은 0개였습니다.

두 화면 모두 점수를 매긴 실행이고 규칙으로 골랐습니다. 아이콘·박스 점수가 중앙값인 실행이며, 여럿이면 첫 번째입니다.

### 모델별 결과

통과한 아이콘·박스 검사(%)입니다. 쇼핑 / 소개 / 가격 화면 순서입니다.

| 모델 | Figma MCP | REST JSON | Exact Design Spec |
|---|---:|---:|---:|
| Haiku 5.5 | 64.8 / 70.8 / 71.1 | 100 / 100 / 97.9 | 100 / 100 / 100 |
| Opus 5.5 | 37.2 / 44.6 / 43.3 | 100 / 98.5 / 97.9 | 71.7 / 84.6 / 99.0 |
| GPT-6.3 Astra | 98.6 / 100 / 97.9 | 100 / 100 / 100 | 100 / 100 / 100 |

실행 전에 정한 규칙으로 세 지표를 판정한 결과입니다.

| 모델 | 비교한 상대 | 아이콘·박스 | 글자 | 픽셀 차이 |
|---|---|---|---|---|
| Haiku 5.5 | Figma MCP | **더 정확함** | **더 정확함** | **더 정확함** |
| Opus 5.5 | Figma MCP | **더 정확함** | **더 정확함** | **더 정확함** |
| GPT-6.3 Astra | Figma MCP | 한 화면만 앞섬 | 차이를 찾지 못함 | 차이를 찾지 못함 |
| Haiku 5.5 | REST JSON | 한 화면만 앞섬 | 차이를 찾지 못함 | 차이를 찾지 못함 |
| Opus 5.5 | REST JSON | **덜 정확함** | **덜 정확함** | 한 화면만 뒤짐 |
| GPT-6.3 Astra | REST JSON | 차이를 찾지 못함 | 차이를 찾지 못함 | 차이를 찾지 못함 |

"차이를 찾지 못함" 은 똑같다는 뜻이 아닙니다.

### 측정 방법

| 항&#8288;목 | 내용 |
|---|---|
| 과&#8288;제 | 새 React 프로젝트에 화면 하나를 추가합니다. 답은 한 번만 내고 만든 화면을 볼 수 없습니다 |
| 화&#8288;면 | Figma 의 Simple Design System 에서 플러그인 개발에 쓰지 않은 프레임 3개: 쇼핑·가격(폭 1200px), 소개(375px) |
| 시&#8288;안 자&#8288;료 | 저장해 둔 Figma MCP 의 `get_design_context` 응답 하나, Figma 편집기에서 REST API 형식으로 내보낸 JSON, `spec.md` 중 하나. 각각 이미지 파일을 함께 줬습니다. 요청문·화면 이미지·글꼴은 같습니다 |
| 횟&#8288;수 | 모델·화면·자료마다 5회, 모두 135회. 실패한 실행은 없습니다 |
| 채&#8288;점 | 프로그램이 Figma 의 렌더 이미지와 비교합니다. 모델은 채점에 쓰지 않습니다 |
| "더 정&#8288;확&#8288;함" | 세 화면 중 두 화면 이상에서 2점(픽셀은 0.5점) 이상 앞서고, 뒤진 화면이 없을 때 |

결과를 참고하기 전에 알아 둘 점입니다.

- 세 화면은 모두 같은 디자인 시스템입니다. 다른 디자인에서는 결과가 다를 수 있습니다.
- 에이전트가 일하면서 MCP 를 여러 번 부르는 방식은 시험하지 않았습니다.
- 작은 밀림 하나가 그 아래 요소를 모두 틀린 것으로 만듭니다. 그래서 MCP 와의 점수 차이는 눈에 보이는 차이보다 큽니다.
- Haiku 는 spec 이나 REST JSON 을 받으면 대부분의 실행에서 요소를 좌표로 고정했습니다. 그림은 시안과 맞지만 고치기 어려운 코드입니다. 유지보수성과 다른 화면 폭은 재지 않았습니다.
- 점수는 커밋 `45f1c51` 의 것입니다. 그 뒤 결함 두 가지를 고쳤고, [고친 것을 확인한 실행](./docs/evaluation.ko.md#버전)은 새 점수가 아닙니다.

[자세한 방법, 전체 결과, 실행별 자료](./docs/evaluation.ko.md)

<sub>화면: Figma 의 [Simple Design System](https://www.figma.com/community/file/1380235722331273046), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). 비교 그림은 시안과, 시안으로 만든 화면을 잘라 낸 것입니다.</sub>

## 이름에 대해

이전 이름은 `figma-lossless` 입니다. 1.0 에서 이름을 모두 바꾸고 강제 훅을 은퇴시켰습니다. 0.7.1 에서 옮겨 오는 명령은 [변경 이력](./CHANGELOG.md)에 있습니다.

"Figma" 는 이 도구가 무엇을 읽는지 설명하려고만 씁니다. 이 프로젝트는 Figma, Inc. 가 만들거나 보증한 것이 아닙니다.

## 왜 필요한가

에이전트에게 Figma 링크를 주고 "이대로 만들어 줘"라고 하면 시안은 말로 요약되는 순간 뭉개집니다. `#F7F8F9`는 "연한 회색"이 되고, 8px 간격은 "약간의 여백"이 됩니다. 이 도구는 지정한 프레임의 Figma REST 데이터를 파일 버전 하나에 고정해 받고, 정확한 값만 담은 짧은 문서를 만듭니다. 레이어 하나가 한 줄입니다. 표현하지 못하는 값에는 `⚠` 를 붙이고 Figma 가 보낸 값을 그대로 적습니다. 그래서 CSS 에 없는 다이아몬드 그라디언트가 "그라디언트 없음"으로 오해되지 않습니다.

## 결과 미리보기

지어낸 작은 화면을 이 도구로 내보낸 결과의 일부입니다.

```markdown
## Before you start

- Graphics to export from Figma (3): `5:01` Mail, `5:11` Mail, `5:21` Mail. A `graphic` line gives place, size and colors, never the shape: export the node it names. The file already has its colors, opacity, effects and rotation.
- Layers filled with an image (1): `1:7`. The image is not in this spec; `imageRef` on the line is Figma's id for it. A picture exported from the layer already has the opacity, radius, shadows and rotation on its line, and the layers inside it: do not add those again. The original image has none of them.
- Fonts: Rubik 500, 600, 700.

## Layers

- frame "Create account" 393×852 at (0, 0): background #FFFFFF
  - frame "Form" 353×200 at (20, 60): column; gap 24; padding 4 0 0 0; width hug; height hug
    - text "Create account" 250×44 at (20, 64): Rubik 600 36/44; tracking -0.36; #404040
    - text "First line\nsecond\u00a0line" 120×24 at (20, 132): Rubik 500 16/24; #404040
    - text "Questions? Contact support" 120×24 at (20, 180): Rubik 500 16/24; #404040
      - "Contact support" → weight 700; #7797F0
  - rectangle "Card" 160×80 at (20, 280): background top linear-gradient(153.43deg, rgba(0, 0, 0, 0.5) 0%, rgba(255, 255, 255, 0) 100%), below #FF8383; border-bottom 2 solid rgba(0, 0, 0, 0.1) outside; radius 12 12 0 0; filter blur(4px) (Figma blur 8); shadow 0 4 12 rgba(0, 0, 0, 0.25)
  - rectangle "Photo" 80×80 at (200, 280): image fill cover (imageRef 0a1b2c); radius 40; opacity 0.8, which an export of this layer already has; `1:7`
  - frame "Row" 353×48 at (20, 400): row; gap 12; align center; padding 12 16; width fill; height hug; background #FFFFFF; border 1 solid #E6E6E6 inside, takes no room; radius 8
    - graphic "Mail" 16×16 at (36, 416): stroke #808080 1.5; export `5:01`
    - text "Email" 120×24 at (64, 412): Rubik 500 16/24; #404040
  - same as above at (20, 460); texts: "Phone"; ids: `5:11`
  - same as above at (20, 520); texts: "Password"; ids: `5:21`
```

위치는 화면 왼쪽 위 모서리에서 잰 값이고 크기는 CSS px 입니다. 문구는 따옴표 안에 원문 그대로 적습니다. 문서에 쓰인 낱말은 매번 문서 머리에서 설명합니다. [읽는 법 더 보기](#spec-읽는-법).

## 터미널

git 에서 한 번 설치합니다(PyPI·npm 패키지는 없습니다).

```bash
pipx install git+https://github.com/exact-design/exact-design-spec
```

`uv tool install` 도 같은 주소를 받습니다. 명령은 세 개입니다. 두 값 모두 프레임 URL 에서 가져옵니다. 파일 키는 `/design/` 다음 부분이고, `node-id=12-34` 는 `12:34` 로 바꿉니다. 프레임이 여럿이면 쉼표로 잇습니다.

```bash
FILE_KEY="AbC123"
NODE_IDS="12:34,12:56"
OUT="figma-spec/$FILE_KEY"

exact-design-spec collect --file-key "$FILE_KEY" --node-ids "$NODE_IDS" --output "$OUT/evidence" --include-images &&
exact-design-spec compile --rest-input "$OUT/evidence" --output "$OUT/bundle" --feature-id my-feature &&
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md"
```

`&&` 를 빼지 마세요. 빼면 `collect` 가 실패해도 이전 실행이 남긴 증거로 spec 이 만들어집니다. 같은 이유로 디렉터리는 Figma 파일마다 따로 두세요.

렌더 이미지만 받지 못했을 때도 `collect` 는 `2` 로 끝나고, 출력에 `"complete": true` 와 `"imagesComplete": false` 가 나옵니다. spec 은 그 이미지를 쓰지 않으니 나머지 두 명령을 그대로 실행하면 됩니다. 이미지가 필요하면 나중에 `collect` 를 다시 실행하세요.

설치 없이 실행하려면 모든 `exact-design-spec` 앞에 `uvx --from git+https://github.com/exact-design/exact-design-spec` 을 붙입니다. 아래 예시도 마찬가지입니다.

```bash
FILE_KEY="AbC123"
NODE_IDS="12:34,12:56"
OUT="figma-spec/$FILE_KEY"

uvx --from git+https://github.com/exact-design/exact-design-spec exact-design-spec collect --file-key "$FILE_KEY" --node-ids "$NODE_IDS" --output "$OUT/evidence" --include-images &&
uvx --from git+https://github.com/exact-design/exact-design-spec exact-design-spec compile --rest-input "$OUT/evidence" --output "$OUT/bundle" --feature-id my-feature &&
uvx --from git+https://github.com/exact-design/exact-design-spec exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md"
```

구현할 필요가 없는 레이어를 안쪽까지 통째로 빼려면:

```bash
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --exclude "Status Bar,Home Indicator"
```

일부 화면만 내보내려면(spec 에 번들의 화면 중 몇 개를 다루는지 적힙니다):

```bash
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/home.md" --screens "12:34"
```

JSON 으로 받으면 숨은 레이어와 컴파일된 값이 모두 들어 있습니다. Markdown 에 줄마다 Figma 노드 id 를 붙이거나, 디버깅용으로 Figma 가 준 속성을 줄마다 모두 적을 수도 있습니다.

```bash
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.json" --format json
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --node-ids
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/debug.md" --all-properties
```

spec 이 가리키는 아이콘과 일러스트를 spec 과 같은 버전의 SVG 로 받으려면 다음 명령을 씁니다. 그 버전으로 이미 받은 파일은 다시 요청하지 않습니다. 사진이면 `--format png` 를 붙입니다.

```bash
exact-design-spec collect-graphics --bundle "$OUT/bundle" --node-ids "5:01,I12:40;3:4" --output "$OUT/graphics"
```

메시지 카탈로그와 대조할 문구만 JSON 이나 CSV 로 뽑으려면:

```bash
exact-design-spec export-copy --bundle "$OUT/bundle" --output "$OUT/copy.json"
exact-design-spec export-copy --bundle "$OUT/bundle" --output "$OUT/copy.csv" --format csv
```

설치하지 않고 소스 체크아웃에서 실행하려면:

```bash
PYTHONPATH=src python3 -m exact_design_spec --help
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
| 그래픽(`collect-graphics` 를 쓸 때) | 1 |

프레임이 아주 많으면 더 듭니다. 응답 하나에 담기에 너무 클 때도 그렇습니다. Figma 가 크기 때문에 거부하거나 제때 답하지 않으면 `collect` 가 반으로 나눠 다시 요청합니다. 현재 파일 버전으로 이미 수집한 프레임과 이미지는 그사이 다른 프레임을 수집했어도 다시 요청하지 않습니다. 중간에 끊긴 실행은 멈춘 곳부터 이어집니다. 필요한 프레임은 `--node-ids` 하나에 모두 적으세요. 프레임마다 명령을 따로 실행하면 그 횟수만큼 듭니다.

한도에 닿으면 `collect` 는 멈추고 Figma 가 언제 다시 받아 주는지 알려 줍니다. 며칠 뒤일 수도 있습니다. 그때까지 수집한 것은 남아 있으니, 그 시간이 지난 뒤 같은 명령을 다시 실행하면 나머지만 요청합니다. 더 일찍 실행해도 소용없습니다. 60초까지는 기다렸다가 다시 시도하고, 이 값은 `--max-wait` 로 바꿉니다. 실행 한 번에 기다리는 시간은 모두 합해 5분을 넘지 않으므로 300보다 큰 값은 효과가 없습니다. 5분을 넘기게 되면 그 사실을 알리고 멈추며, 같은 명령을 다시 실행하면 이어집니다. 한도는 Figma 가 언제든 바꿀 수 있으니 [Figma 의 안내](https://developers.figma.com/docs/rest-api/rate-limits/)를 확인하세요.

## 결과물

| 파일 | 내용 |
|---|---|
| `evidence/` | 파일 버전 하나에 고정한 Figma REST 응답(프레임마다 파일 하나)과 SHA-256, 렌더 PNG(헤더만 검사하고 픽셀은 읽지 않습니다). 무엇을 요청했고 무엇이 왔는지 기록합니다. |
| `bundle/` | 컴파일된 Design IR 과 속성 회계. 기계용 형태이고 내보내기의 입력입니다. |
| `spec.md` | 보고 구현할 문서. 보이는 레이어마다 한 줄씩, Figma 의 순서대로 문구 원문·크기·위치·레이아웃·색·글꼴·효과를 적습니다. 문서에 없는 것(내보낼 그래픽, 이미지, 표현하지 못한 값)은 맨 앞에 모아 적습니다. |
| `copy.json` | Figma 에 저장된 그대로의 모든 문구(공백·줄바꿈 포함)와 노드 id·화면·`visible`. 숨은 레이어의 문구도 `visible: false` 로 들어갑니다. |

`evidence/`·`bundle/` 에는 로컬 경로와 임시 URL 이 들어가므로 `collect` 와 `compile` 이 그 디렉터리에 `*` 만 적은 `.gitignore` 를 씁니다. 이미 있는 `.gitignore` 는 고치지 않고, git 저장소 루트에는 쓰지 않습니다. 그래서 출력이 무시되지 않는 상태로 남으면 stderr 로 경고합니다.

## 종료 코드

| 명령 | `0` | `2` | `1` |
|---|---|---|---|
| `collect` | 고정한 버전에서 기대한 것을 모두 수집 | 불완전: 노드·이미지 실패, Figma 요청 한도에 닿음, 또는 응답이 고정한 것과 다른 파일 버전을 보고함 | 입력 오류, 쓸 수 있는 토큰 없음, Figma 가 파일 요청을 거부, 또는 아무것도 쓰기 전에 한도에 닿아 멈춤(이전 증거는 그대로) |
| `collect-graphics` | 요청한 파일이 모두 있음 | 받지 못한 그래픽이 있거나 Figma 요청 한도에 닿음. 받은 것은 남음 | 입력 오류, 쓸 수 있는 토큰 없음, REST 증거로 컴파일한 번들이 아님 |
| `compile` | 컴파일됨. 빠진 화면은 stderr, 출력의 `accountingViolations` 는 이 버전이 모르는 속성의 수 | | 입력 오류, 또는 manifest 와 다른 파일 버전의 증거 |
| `export-design` | spec 작성 | 거부: 요청한 화면이 수집되지 않음, 번들에 화면이 없음, 수집이 완료됐다는 표시가 없음(`--screens` 를 쓰면 확인하지 않음) | 입력 오류 |
| `export-copy` | 작성 | 거부: 위와 같은 이유 | 입력 오류 |

옵션을 잘못 쓰거나 필수 인자를 빠뜨린 사용법 오류는 어느 명령이든 `2` 로 끝나고 `usage:` 로 시작하는 줄을 출력합니다.

`compile` 은 화면이 빠져도 `0` 으로 끝납니다. 막는 쪽은 내보내기입니다. 그래도 내보내려면 아래처럼 합니다. 빠진 화면은 spec 에 적히고, 문구 내보내기에서는 stderr 와 출력 요약에 남습니다.

```bash
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --allow-incomplete
exact-design-spec export-copy --bundle "$OUT/bundle" --output "$OUT/copy.json" --allow-incomplete
```

이 버전이 모르거나 표현하지 못하는 속성은 내보내기를 막지 않습니다. spec 에 표시합니다. 모르는 속성의 개수는 stderr 로 알리고, 표현하지 못한 값이 있는 레이어의 수는 표준 출력 JSON 의 `layersNotFullyExpressed` 에 있습니다.

## spec 읽는 법

**Before you start** 에는 레이어 줄에 없는 것이 모여 있습니다.

- **Graphics to export.** 아이콘·로고·일러스트는 `graphic` 한 줄로 적습니다. 위치, 크기, 색이 있고 `export` 뒤에 노드 id 가 옵니다. 모양은 spec 에 없습니다. `collect-graphics` 가 요청 한 번(수백 개면 몇 번)으로 전부 SVG 로 받습니다. Figma 에서 직접 내보내도 됩니다(레이어를 고르고 오른쪽 패널의 *Export*).
- **Layers filled with an image.** 이미지가 상자를 채우는 방식과 Figma 의 `imageRef` 를 줄에 적습니다. 이미지 자체는 내려받지 않습니다. 레이어를 내보낸 PNG 에는 레이어의 투명도가 이미 들어 있어, 다시 넣지 말라고 줄에 적습니다. 원본 이미지에는 들어 있지 않습니다. 네모가 아닌 벡터면 외곽선을 `outline` 뒤에 SVG path 로, 부채꼴·고리면 각도와 구멍 크기를 적습니다.
- **⚠ Properties unknown to this version.** Figma 가 이 버전이 전혀 모르는 속성을 돌려줬습니다. 레이어에 원본 JSON 을 200자까지 적습니다. 그림을 바꿀 수도, 아닐 수도 있습니다.
- **⚠ Layers with a value this version cannot express.** 마스크나 채움 하나에만 걸린 blend mode 같은 값입니다. 레이어에 `⚠ not expressed:` 와 Figma 의 값을 적습니다. 하나하나 어떻게 할지 정하세요. 정하기 전에는 spec 이 완결된 것이 아닙니다.
- **⚠ Text that could not be read.** Figma 가 글자 없이 돌려준 텍스트입니다. 그 문구는 따로 물어봐야 합니다.
- **Variables.** 값은 정확하고 이름만 모르는 변수입니다. 문서 끝의 표에 id, 값, 쓰인 곳이 있습니다.

화면이 빠졌거나 `--screens` 로 일부만 내보냈다면 그 사실도 여기에 적습니다. 고르지 않은 화면이라도 문제가 있으면 이름을 적습니다.

**Layers** 가 화면입니다. `same as above` 는 바로 앞 레이어를 새 위치에, 문구가 다르면 새 문구로 되풀이한다는 뜻입니다. 숨은 레이어는 부모 아래에 `hidden, not drawn` 으로 이름만 적고, 구현하면 안 됩니다. 자세한 값은 JSON 내보내기에 있습니다.

`16/22 (Figma 22.4)` 는 글자 크기와 줄 높이입니다. Figma 의 원래 값은 22.4 지만 그 글을 한 줄에 22px 로 그립니다. 네 줄이면 상자 높이가 89.6 이 아니라 88 입니다. 22 를 쓰세요. CSS 에 22.4 를 쓰면 한 줄마다 아래가 0.4px 씩 밀립니다. 글자 상자의 높이로 확인되는 곳에만 이렇게 적습니다.

### 변수 이름

Figma 의 REST API 는 변수의 id 만 주고 이름은 주지 않습니다(Enterprise 플랜 제외). 이름을 안다면 JSON 파일에 적어 `compile` 에 `--variable-defs` 로 넘기세요. spec 끝의 표에 나오는 id 마다 이름을 적습니다.

```json
{"VariableID:12:34": {"name": "primary/500"}}
```

그러면 spec 에 `#FF8383 (primary/500)` 처럼 나옵니다. Figma MCP 의 `get_variable_defs` 가 돌려주는 것처럼 id 없이 이름과 값만 있는 목록은 레이어와 짝지을 수 없습니다.

## 알려진 한계

- 추출은 Figma 데이터만큼만 완전합니다. 안 그린 상태, 반응형 의도, 로케일 규칙은 파일에 없으니 PRD 나 사람이 정해야 합니다.
- 소수점이 있는 줄 높이는 글자 상자의 높이로 다른 답이 나올 수 없을 때만 Figma 가 그린 정수로 적습니다. 높이가 고정됐거나, 그 높이에 문단 간격이나 다른 줄 높이가 섞여 있으면 Figma 의 원래 값(예: 22.4)을 그대로 적습니다.
- 일부 값은 `⚠ not expressed` 로 표시할 뿐 풀지 못합니다(마스크, 채움 하나에만 걸린 blend mode, CSS 로 똑같이 칠할 수 없는 그라디언트).
- 그래픽의 모양과 이미지 채움의 원본은 spec 에 없고, 받아야 할 노드가 적힙니다. 안에 다른 레이어가 있는 레이어의 이미지 채움은 그 레이어들과 함께 렌더되므로 원본을 따로 받아야 합니다.
- 밑줄의 색은 Figma REST 데이터에 없습니다. 밑줄이 있는 곳에 그 사실을 적습니다.
- 렌더 PNG 는 헤더(시그니처, IHDR 청크, 크기)만 검사합니다. 픽셀은 읽지 않습니다.
- MCP 폴백(`compile --input`)은 스타일 계약이 좁고, 문구가 원문 그대로가 아니라 앞뒤 공백을 잘라낸 것이며, 수집 완전성 증명이 없습니다.
- 검증 모드(아래): "슬롯에 실제 데이터가 들어갔다"는 검사는 진짜 API 에 연결됐다는 증명이 아닙니다. 로케일마다 형식이 바뀌는 데이터(`1` / `1개`)는 고정 문구로 잘못 판정될 수 있습니다. 동작은 사람이 쓴 E2E 가 검증하는 만큼만 확인합니다. 픽셀 비교는 허용치 기반의 보조 수단입니다.

## 검증 모드 (실험)

잠겨 있는 실험적 검증 모드도 있습니다. 구현물을 Playwright 로 캡처해 컴파일된 계약과 12개 게이트로 대조합니다. 기본은 꺼져 있고, 지원하는 제품의 범위 밖이며, 바뀔 수 있습니다. 검증이 끝날 때까지 세션을 붙잡던 Claude Code·Codex 훅은 1.0 에서 은퇴했습니다. 이 도구에서 이점이 확인되지 않은 채 마찰과 설정 단계만 늘렸기 때문입니다. 훅은 태그 `v0.7.1` 에 남아 있습니다. 잠금을 푸는 방법은 [docs/verification.md](./docs/verification.md) 를 보세요(Pillow 용 `verify` extra 가 필요합니다).

## 문서

| 문서 | 언제 읽나 |
|---|---|
| [스킬](./skills/exact-design-spec/SKILL.md) | 에이전트가 따르는 절차 |
| [평가](./docs/evaluation.ko.md) | 정확도와 비용을 잰 방법, 전체 결과, 실행별 자료 |
| [보조 지표](./docs/evaluation/details.ko.md) | 밀린 거리, 허용 오차, CSS 값, spec 에서 빠지는 값 |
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

[전준성](https://jujeon42.github.io)이 만들었습니다.
