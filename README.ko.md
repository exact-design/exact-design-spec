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

**1. 플러그인 설치**

```bash
# Claude Code
claude plugin marketplace add joonseong11/exact-spec
claude plugin install exact-spec@exact-spec

# Codex
codex plugin marketplace add joonseong11/exact-spec
codex plugin add exact-spec@exact-spec
```

**2. Figma 토큰.** `file_content:read` 스코프만 가진 personal access token 을 만들어 `~/.figma-token` 에 넣습니다(토큰만 적거나 `FIGMA_TOKEN=figd_...`, `export FIGMA_TOKEN=figd_...` 모두 됩니다). 다른 서비스의 시크릿이 섞인 파일(예: `.env` 전체)은 추측하지 않고 거부합니다.

**3. 에이전트에게 요청**

```text
/exact-spec 이 Figma 프레임의 구현 사양을 뽑아줘: <Figma URL>
```

에이전트가 프레임을 수집·컴파일해 `spec.md` 를 건넵니다. 나중에 검증을 돌릴 의무는 생기지 않습니다.

## 터미널

git 에서 한 번 설치합니다(PyPI·npm 패키지는 없습니다).

```bash
pipx install git+https://github.com/joonseong11/exact-spec
# 또는: uv tool install git+https://github.com/joonseong11/exact-spec
# 설치 없이 실행하려면 아래 명령마다 앞에 이것을 붙입니다:
#   uvx --from git+https://github.com/joonseong11/exact-spec
```

명령은 세 개입니다. URL 의 `node-id=22137-49538` 은 `22137:49538` 로 바꿉니다.

```bash
exact-spec collect --file-key <file key> --node-ids "22137:49538,22137:49564" \
  --output evidence --include-images
exact-spec compile --rest-input evidence --output bundle --feature-id my-feature
exact-spec export-design --bundle bundle --output spec.md \
  --exclude "Status Bar,Home Indicator"
```

소스 체크아웃에서는 `exact-spec` 대신 `PYTHONPATH=src python3 -m exact_spec` 을 씁니다. 다국어 카탈로그와 대조할 문구만 뽑으려면 `exact-spec export-copy --bundle bundle --output copy.json` (`--format csv` 도 됩니다).

## 결과물

| 파일 | 내용 |
|---|---|
| `evidence/` | 파일 버전 하나에 고정한 Figma REST 원본과 SHA-256, 렌더 PNG. 기대한 것을 다 받았다는 증명입니다. |
| `bundle/` | 컴파일된 Design IR 과 속성 회계. 기계용 형태이고 내보내기의 입력입니다. |
| `spec.md` | 읽을 수 있는 문서 하나. Figma 의 부모/자식 순서대로 요소 트리, 노드마다 정확한 문구, 치수·색·폰트·효과·디자인 토큰. 시안에서 숨긴 레이어는 "must not render" 로 명시합니다. |
| `copy.json` | 노드 id·화면과 함께 모든 문구. i18n 카탈로그와 diff 할 때 씁니다. |

`evidence/`·`bundle/` 에는 로컬 경로와 임시 URL 이 들어갑니다. `collect` 와 `compile` 이 그 디렉터리에 `*` 만 적은 `.gitignore` 를 써서 실수로 커밋되지 않게 합니다(이미 있으면 건드리지 않습니다).

## 종료 코드

| 명령 | `0` | `2` | `1` |
|---|---|---|---|
| `collect` | 고정한 버전에서 기대한 것을 모두 수집 | 불완전: 노드·이미지 실패, 또는 노드 응답이 고정한 것과 다른 파일 버전을 보고함 | 입력 오류 |
| `compile` | 컴파일됨. 출력의 `accountingViolations` 를 확인 | | 입력 오류 |
| `export-design` | spec 작성 | 거부: 회계 위반이 있는데 `--allow-incomplete` 가 없음 | 입력 오류 |
| `export-copy` | 작성 | | 입력 오류 |

`compile` 은 회계 위반이 있어도 `0` 으로 끝나므로 출력의 `accountingViolations` 를 보세요. 막는 쪽은 `export-design` 입니다.

## Fidelity 요약 읽는 법

`spec.md` 맨 위에 Fidelity 블록이 있습니다.

```text
- Compiled: 30 property kinds across 3 nodes; values below are exact.
- Not compiled: 3 — each is marked `⚠ Not compiled` on its node; implement it from the raw evidence.
- Preserved opaque: 1 property kinds kept verbatim in the evidence (no visual contract).
- Accounting violations: 0
```

- **Compiled** 는 정확한 값입니다. 적힌 그대로 구현합니다.
- **Not compiled** 는 Figma 가 돌려줬고 컴파일러도 아는 값인데 아직 표현하지 못하는 것입니다(예: `GRADIENT_RADIAL` fill, 기본이 아닌 `blendMode`). 해당 노드에 `⚠ Not compiled: ...` 줄로 남습니다. 화면 제목 아래에 적힌 원본 증거 파일에서 값을 읽거나, 시안 담당자에게 미결이라고 알리세요. 이 숫자가 0 보다 크면 spec 을 완결본으로 취급하지 마세요.
- **Preserved opaque** 는 시각 계약이 없는 속성(예: `isFixed`)이라 증거에 그대로 보존한 것입니다. 사라진 게 아닙니다.
- **Accounting violations** 는 컴파일러가 아예 분류하지 못한 속성입니다. 하나라도 있으면 `export-design` 이 거부합니다. `--allow-incomplete` 를 주면 spec 을 쓰되 각 위반을 문서와 해당 노드에 나열합니다.

REST 경로가 내려받지 않는 이미지 fill 도 같은 방식으로 표시합니다. `assets` 가 비어 있다고 시안에 이미지가 없다는 뜻은 아니기 때문입니다.

## 알려진 한계

- 추출은 Figma 데이터만큼만 완전합니다. 안 그린 상태, 반응형 의도, 로케일 규칙은 파일에 없으니 PRD 나 사람이 정해야 합니다.
- 일부 값은 표현하지 못하고 `Not compiled` 로 나열합니다(방사형 등 비선형 그라디언트, 기본이 아닌 blend mode, 벡터 fill). 드러낼 뿐 해결한 것은 아닙니다.
- 이미지 fill 은 감지하지만 이미지 바이트는 받지 않습니다.
- 변수(디자인 토큰) 이름은 Figma MCP `get_variable_defs` 결과가 필요합니다. REST Variables API 는 Enterprise 전용입니다.
- MCP 폴백(`compile --input`)은 스타일 계약이 좁고 수집 완전성 증명이 없습니다.
- 검증 모드(아래): "슬롯에 실제 데이터가 들어갔다"는 검사는 진짜 API 에 연결됐다는 증명이 아닙니다. 로케일마다 형식이 바뀌는 데이터(`1` / `1개`)는 고정 문구로 잘못 판정될 수 있습니다. 동작은 사람이 쓴 E2E 가 검증하는 만큼만 확인합니다. 픽셀 비교는 허용치 기반의 보조 수단입니다.

## 검증 모드 (실험)

잠겨 있는 실험적 검증 모드도 있습니다. 구현물을 Playwright 로 캡처해 컴파일된 계약과 12개 게이트로 대조합니다. 기본은 꺼져 있고, 지원하는 제품의 범위 밖이며, 바뀔 수 있습니다. 검증이 끝날 때까지 세션을 붙잡던 Claude Code·Codex 강제 훅은 1.0 에서 은퇴했습니다. 내부 A/B 실험에서 강제가 비용을 대략 두 배로 늘렸는데도 일반 리뷰가 놓치던 제품 결함을 더 잡아내지는 못했습니다. 훅은 태그 `v0.7.1` 에 남아 있습니다. 잠금을 푸는 방법은 [docs/verification.md](./docs/verification.md) 를 보세요(Pillow 용 `verify` extra 가 필요합니다).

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
