# Exact Spec for Figma 아키텍처

공개 제품의 범위는 수집(`collect`) → 컴파일(`compile`) → 내보내기(`export-design`·`export-copy`)입니다. 아래의 게이트와 완료 기준은 잠겨 있는 **실험적 검증 모드**의 설계이고, 강제 훅은 1.0 에서 은퇴했습니다([검증 모드](./verification.md)).

## 추출 경로

| 단계 | 하는 일 | 빠진 것을 드러내는 방법 |
|---|---|---|
| `collect` | 파일 버전 하나를 고정하고 필요한 노드를 한 요청으로 받아, 노드마다 파일 하나로 SHA-256 과 함께 저장. 여러 노드가 온 응답은 값의 글자를 그대로 잘라 나누고 전체 응답의 해시도 기록 | 기대한 노드와 받은 노드를 대조하고, 실패한 노드와 사유를 `collection-manifest.json` 에 기록. Figma 의 요청 한도에 닿으면 멈추고 언제 다시 되는지 알림 |
| `compile` | 노드 속성을 게이트 계약(`style`·`rect`·`texts`)과 spec 전용 값으로 나눔 | 모르는 속성은 회계 위반으로 기록, 수집되지 않은 화면은 manifest 의 `collection.missingScreens` |
| `export-design`·`export-copy` | 번들 하나를 문서 하나로 펼침 | 화면이 빠졌으면 거부. 모르거나 표현하지 못하는 값은 해당 레이어에 `⚠` 로 적고 개수를 문서 머리와 stderr 에 표시 |

Figma 속성은 세 갈래로 분류합니다(`compiler.py`, `spec_properties.py`).

- **게이트 계약에 들어가는 값.** 색·글꼴·간격처럼 CSS 로 옮겨 구현과 비교할 수 있는 것입니다.
- **계약 밖이지만 화면을 바꾸는 값.** 회전, 클리핑, 점선 테두리, 오토 레이아웃 정렬, 글자 범위별 스타일 등입니다. 기본값이 아니면 spec 에 값으로 적고, CSS 로 옮길 수 없으면(마스크 등) `⚠ not expressed` 로 적습니다. 벡터 외곽선은 적지 않고, 그 레이어를 내보낼 `graphic` 으로 적습니다. 게이트는 이 값을 읽지 않습니다.
- **메타데이터.** 컴포넌트 식별자, 프로토타입 연결, 플러그인 데이터 등입니다. 원본 증거에만 남깁니다.

어느 목록에도 없는 속성은 회계 위반입니다. Figma 가 새 속성을 추가해도 조용히 지나가지 않습니다. 검증 모드의 게이트는 이때 실패하고, 내보내기는 원본 JSON 을 `⚠ Unknown to this version` 으로 적고 계속합니다. 변수 바인딩은 값이 아니라 이름이라 위반으로 세지 않습니다.

spec.md 는 게이트가 읽는 `style` 이 아니라, 컴파일할 때 요소마다 함께 저장하는 Figma 원본 값(`figma`)에서 만듭니다(`spec_tree.py` 가 레이어 트리를, `spec_lines.py` 가 줄을, `css_values.py` 가 CSS 값을 만듭니다). 그래서 문서의 표현을 고쳐도 게이트 판정은 바뀌지 않습니다. `figma` 가 없는 번들(MCP 캡처, 이전 버전)은 `style` 에서 줄을 만듭니다.

문구는 두 벌을 둡니다. 내보내기는 Figma 의 `characters` 를 한 글자도 바꾸지 않은 `copy` 를 쓰고, 게이트는 앞뒤 공백을 다듬고 보이는 텍스트만 남긴 `texts` 를 씁니다.

## 결론

화면이 아주 많은 기능이라면 기능 범위를 줄이는 대신 에이전트의 작업 컨텍스트만 화면·상태 단위로 분할해야 합니다. 정확성을 만드는 방법은 에이전트가 모든 화면을 기억하기를 기대하는 것이 아니라, 하나라도 처리되지 않으면 시스템이 완료 상태가 될 수 없게 만드는 것입니다.

```text
Figma MCP raw + PRD
  → deterministic Design IR compiler
  → Coverage Ledger + Flow Contract + Component/Asset Map
  → 화면별 구현 작업
  → Structure/Copy/Asset/Visual/Flow Gate
  → Defect Manifest
  → 국소 수정
  → 모든 hard gate 통과 시에만 완료
```

## Design IR

Markdown은 사람이 읽는 파생 문서이고 JSON Design IR이 검증의 source of truth입니다. 각 화면에는 Figma node ID, viewport, reference screenshot/code, exact copy, geometry, 추출 가능한 typography/style, asset identity, raw evidence hash와 단계별 상태가 들어갑니다.

Figma나 PRD에 없는 값을 추론해야 한다면 다음처럼 추론임을 명시해야 합니다.

```json
{
  "source": "inferred",
  "confidence": 0.6,
  "requiresConfirmation": true
}
```

## Coverage Ledger

전체 frame을 먼저 인벤토리화하고 아래 상태를 node별로 관리합니다.

```text
discovered → contextFetched → specCompiled → implemented
           → structurePassed → copyPassed → assetPassed
           → visualPassed → flowPassed
```

에이전트는 작은 묶음만 처리해도 되지만 전체 완료 여부는 Ledger가 판정합니다. 상세 context, 구현, 검증 또는 flow transition 결과가 하나라도 없으면 완료가 아닙니다.

## 손실을 막는 전달 방식

에이전트 사이에는 디자인의 자연어 요약을 전달하지 않습니다. `screens/<node-id>.json`, reference PNG/TSX, asset manifest, flow contract, component map과 defect ID만 공유합니다. 수정 에이전트에도 전체 기능이 아니라 해당 defect와 관련 IR·코드만 전달합니다.

## Asset와 component 계약

Figma 원격 asset URL은 만료되기 전에 로컬 파일로 동결하고 SHA-256을 기록합니다. 비슷한 아이콘으로의 묵시적 대체는 허용하지 않습니다. Code Connect를 사용할 수 없다면 component map에서 모든 차이를 `exact-match`, `must-fix`, `approved-deviation` 중 하나로 결정합니다.

## PRD flow 계약

정적 Figma 화면과 PRD 행동을 다음 상태 전이로 컴파일합니다.

```json
{
  "id": "signin-invalid-credentials",
  "from": "signin.initial",
  "action": "submit rejected credentials",
  "to": "signin.auth-failure",
  "figmaNodeId": "12:34",
  "requiresConfirmation": false
}
```

모든 transition에는 실행 테스트 결과가 있어야 합니다. 정보가 없으면 추측하지 않고 `requiresConfirmation`으로 남깁니다.

## 완료 기준

- screen/state coverage: 100%
- exact copy: 100%
- asset identity: 100%
- flow transition coverage: 100%
- geometry: 기본 ±1px
- color와 추출 가능한 typography property: exact
- raster similarity: 고정 환경에서 사전에 정한 threshold 이상
- 의도적인 차이: 명시적 승인 필수

목표는 AI가 실수하지 않기를 기대하는 것이 아니라, 실수한 결과가 완료 상태로 통과하지 못하게 만드는 것입니다.
