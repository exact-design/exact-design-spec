# 보조 지표

[English](./details.md) · [평가로 돌아가기](../evaluation.ko.md)

실행 전에 판정 없이 공개하기로 약속한 지표입니다. 본 결과와 같은 270회 실행에서 나왔고 커밋은 `45f1c51` 입니다. 270회 중 실패한 실행은 없습니다.

spec 에 불리한 결과부터 적습니다.

- **소개 화면의 Opus 5.5 는 spec 을 받았을 때 Figma MCP 보다 요소가 더 크게 밀렸습니다.** 가장 크게 밀린 거리가 9.25px 대 4.32px 입니다. 4px 까지 봐주면 글자는 95.4% 대 99.3% 입니다.
- **쇼핑과 소개의 Opus 5.5 는 위치를 재는 거의 모든 지표에서 REST JSON 보다 뒤졌습니다.** 2px 와 4px 까지 봐줘도 그렇습니다.
- **쇼핑 화면에서 spec 을 받은 Opus 5.5 는 모서리 반경 27개가 틀렸습니다.** REST JSON 은 0개입니다. Figma MCP 는 150개 중 140개를 읽을 수 없었습니다.
- **가격 화면에서 spec 을 받은 Haiku 5.5 실행 하나는 글자 하나를 211px 벗어난 곳에 놓았습니다.** 중앙값에는 드러나지 않습니다. 실행별 값은 [`details.csv`](./data/details.csv)에 있습니다.

차례: [허용 오차와 밀린 거리](#허용-오차와-밀린-거리) · [점수를 이루는 항목](#점수를-이루는-항목) · [CSS 값](#화면에서-읽은-css-값) · [출력 토큰과 시간](#출력-토큰과-시간) · [예전 화면](#예전-화면) · [spec 에서 빠지는 값](#spec-에서-빠지는-값)

## 허용 오차와 밀린 거리

위치를 점수보다 더 봐줬을 때 통과한 검사의 비율(%)입니다. "아이콘" 은 아이콘·박스를 줄인 말입니다. "점수" 는 본 결과의 허용 오차로, 아이콘·박스 1px, 글머리표 3px, 글자 2px 입니다. 모든 값은 5회의 중앙값입니다.

| 모델 | 화면 | 자료 | 아&#8288;이&#8288;콘: 점&#8288;수 | 2px | 4px | 8px | 글&#8288;자: 점&#8288;수 | 2px | 4px | 8px |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 64.8 | 81.4 | 97.2 | 97.2 | 96.9 | 96.9 | 100 | 100 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 70.8 | 75.4 | 81.5 | 81.5 | 93.8 | 93.8 | 99.3 | 100 |
| Haiku&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 71.1 | 92.8 | 95.9 | 95.9 | 91.0 | 91.0 | 98.0 | 98.6 |
| Haiku&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 97.9 | 100 | 100 | 100 | 99.8 | 99.8 | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 37.2 | 43.4 | 60.7 | 84.1 | 86.7 | 86.7 | 88.3 | 94.0 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 71.7 | 82.8 | 89.7 | 98.6 | 91.9 | 91.9 | 97.6 | 100 |
| Opus&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 44.6 | 61.5 | 81.5 | 81.5 | 86.9 | 86.9 | 99.3 | 100 |
| Opus&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 98.5 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 84.6 | 95.4 | 100 | 100 | 93.1 | 93.1 | 95.4 | 98.7 |
| Opus&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 43.3 | 47.4 | 50.5 | 56.7 | 85.3 | 85.3 | 89.4 | 91.9 |
| Opus&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 97.9 | 100 | 100 | 100 | 98.4 | 98.4 | 100 | 100 |
| Opus&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 99.0 | 100 | 100 | 100 | 98.9 | 98.9 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Figma&nbsp;MCP | 98.6 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Figma&nbsp;MCP | 97.9 | 100 | 100 | 100 | 98.9 | 98.9 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

요소가 얼마나 밀렸는지도 5회의 중앙값입니다. 가장 크게 밀린 거리가 9.25px 라면, 가운데 실행에서 한 요소가 제자리에서 그만큼 떨어졌다는 뜻입니다. 찾지 못한 요소는 거리가 없고 위치가 틀린 것으로 셉니다.

| 모델 | 화면 | 자료 | 가장 크게 밀린 거리(px) | 위치가 틀린 요소 | 못 찾은 요소 |
|---|---|---|---:|---:|---:|
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 3.50 | 46 | 0 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 1.38 | 0 | 0 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 1.42 | 0 | 0 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 4.86 | 25 | 0 |
| Haiku&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 1.23 | 0 | 0 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 1.23 | 0 | 0 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 4.00 | 45 | 0 |
| Haiku&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 2.03 | 3 | 0 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 1.53 | 1 | 0 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 12.54 | 110 | 0 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 1.42 | 0 | 0 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 6.00 | 54 | 0 |
| Opus&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 4.32 | 60 | 0 |
| Opus&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 1.50 | 1 | 0 |
| Opus&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 9.25 | 25 | 0 |
| Opus&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 24.30 | 87 | 8 |
| Opus&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 3.21 | 8 | 0 |
| Opus&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 2.54 | 6 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Figma&nbsp;MCP | 1.62 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | REST&nbsp;JSON | 1.42 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 1.42 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Figma&nbsp;MCP | 1.20 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | REST&nbsp;JSON | 1.20 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 1.20 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Figma&nbsp;MCP | 2.54 | 5 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | REST&nbsp;JSON | 1.53 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 1.53 | 0 | 0 |

## 점수를 이루는 항목

맞은 비율(%)이고 5회의 중앙값입니다.

| 모델 | 화면 | 자료 | 찾은 글자 | 글자 위치 | 글꼴 | 글자 색 | 박스 위치 | 박스 칠 | 아이콘 위치 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 100 | 81.4 | 100 | 100 | 34.4 | 79.3 | 53.8 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 100 | 62.7 | 100 | 100 | 66.7 | 57.1 | 88.9 |
| Haiku&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 100 | 57.5 | 98.0 | 100 | 44.4 | 73.6 | 84.6 |
| Haiku&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 100 | 98.6 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 100 | 20.0 | 100 | 100 | 9.4 | 57.5 | 3.8 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 100 | 51.4 | 100 | 100 | 62.5 | 75.9 | 69.2 |
| Opus&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 100 | 21.6 | 100 | 100 | 25.0 | 54.3 | 38.9 |
| Opus&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 94.4 |
| Opus&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 100 | 58.8 | 100 | 100 | 75.0 | 82.9 | 94.4 |
| Opus&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 100 | 19.2 | 98.0 | 100 | 16.7 | 52.8 | 50.0 |
| Opus&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 100 | 91.8 | 100 | 100 | 88.9 | 100 | 100 |
| Opus&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 100 | 93.2 | 100 | 100 | 94.4 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 97.7 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Figma&nbsp;MCP | 100 | 93.2 | 100 | 100 | 100 | 96.2 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

앞서 한 1차 비교의 두 지표로도 같은 실행을 쟀습니다(%). "값" 은 글꼴, 색, 박스 칠이고 "위치" 는 글자, 박스, 아이콘의 위치입니다.

| 모델 | 화면 | 자료 | 값 | 위치 |
|---|---|---|---:|---:|
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 95.9 | 64.1 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 94.8 | 69.1 |
| Haiku&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 100 | 100 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 95.0 | 61.5 |
| Haiku&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 100 | 97.4 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 100 | 99.1 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 91.5 | 14.1 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 95.2 | 57.8 |
| Opus&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 94.5 | 25.9 |
| Opus&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 100 | 98.8 |
| Opus&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 97.9 | 69.1 |
| Opus&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 92.7 | 25.6 |
| Opus&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 99.3 | 93.2 |
| Opus&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 100 | 94.9 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Figma&nbsp;MCP | 99.5 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Figma&nbsp;MCP | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Figma&nbsp;MCP | 99.5 | 95.7 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |

## 화면에서 읽은 CSS 값

완성된 화면을 Chrome 에서 열어 테두리 두께, 모서리 반경, 그림자 흐림을 읽었습니다. 칸마다 맞음 / 틀림 / 읽을 수 없음이고 5회를 더한 수입니다. "읽을 수 없음" 은 시안의 박스에 충분히 가까운 요소가 화면에 없었다는 뜻입니다. 박스가 밀렸을 때 그렇습니다. 세 화면에는 읽을 그림자 흐림이 없습니다.

| 모델 | 화면 | 자료 | 테두리 두께 | 모서리 반경 | 그림자 흐림 |
|---|---|---|---:|---:|---:|
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 35 / 0 / 25 | 76 / 2 / 72 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 54 / 0 / 6 | 150 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 50 / 0 / 10 | 150 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 24 / 0 / 31 | 14 / 0 / 31 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 51 / 0 / 4 | 45 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 42 / 0 / 13 | 42 / 0 / 3 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 38 / 0 / 37 | 34 / 0 / 41 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 56 / 0 / 19 | 75 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 65 / 0 / 10 | 75 / 0 / 0 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 15 / 0 / 45 | 10 / 0 / 140 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 60 / 0 / 0 | 149 / 0 / 1 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 35 / 0 / 25 | 64 / 27 / 59 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 17 / 0 / 38 | 10 / 0 / 35 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 51 / 0 / 4 | 41 / 0 / 4 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 25 / 0 / 30 | 25 / 0 / 20 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 15 / 0 / 60 | 9 / 2 / 64 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 67 / 0 / 8 | 55 / 12 / 8 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 58 / 0 / 17 | 50 / 14 / 11 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Figma&nbsp;MCP | 45 / 0 / 15 | 150 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | REST&nbsp;JSON | 47 / 0 / 13 | 133 / 17 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 46 / 0 / 14 | 150 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Figma&nbsp;MCP | 40 / 0 / 15 | 39 / 0 / 6 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | REST&nbsp;JSON | 48 / 0 / 7 | 45 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 45 / 0 / 10 | 45 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Figma&nbsp;MCP | 49 / 0 / 26 | 59 / 15 / 1 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | REST&nbsp;JSON | 59 / 0 / 16 | 75 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 55 / 0 / 20 | 75 / 0 / 0 | 0 / 0 / 0 |

## 출력 토큰과 시간

5회의 중앙값입니다. 시간은 실행 전체에 걸린 시간이고 서비스가 붐비는 정도에도 달라집니다.

| 모델 | 화면 | 자료 | 출력 토큰 | 시간 |
|---|---|---|---:|---:|
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 37,293 | 168초 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 40,332 | 174초 |
| Haiku&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 20,506 | 90초 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 40,221 | 182초 |
| Haiku&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 42,251 | 184초 |
| Haiku&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 28,068 | 124초 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 29,140 | 130초 |
| Haiku&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 39,357 | 180초 |
| Haiku&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 21,371 | 93초 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Figma&nbsp;MCP | 6,604 | 71초 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | REST&nbsp;JSON | 7,946 | 86초 |
| Opus&nbsp;5.5 | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 5,472 | 59초 |
| Opus&nbsp;5.5 | 소&#8288;개 | Figma&nbsp;MCP | 6,403 | 70초 |
| Opus&nbsp;5.5 | 소&#8288;개 | REST&nbsp;JSON | 7,503 | 86초 |
| Opus&nbsp;5.5 | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 4,899 | 53초 |
| Opus&nbsp;5.5 | 가&#8288;격 | Figma&nbsp;MCP | 5,868 | 65초 |
| Opus&nbsp;5.5 | 가&#8288;격 | REST&nbsp;JSON | 7,136 | 77초 |
| Opus&nbsp;5.5 | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 5,534 | 55초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Figma&nbsp;MCP | 2,969 | 76초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | REST&nbsp;JSON | 3,160 | 79초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 쇼&#8288;핑 | Exact&nbsp;Design&nbsp;Spec | 2,841 | 72초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Figma&nbsp;MCP | 2,309 | 63초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | REST&nbsp;JSON | 2,804 | 75초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 소&#8288;개 | Exact&nbsp;Design&nbsp;Spec | 2,326 | 62초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Figma&nbsp;MCP | 3,254 | 87초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | REST&nbsp;JSON | 3,128 | 78초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격 | Exact&nbsp;Design&nbsp;Spec | 2,943 | 74초 |

## 예전 화면

이 세 화면은 플러그인을 고치면서 이미 본 것이라 판정에 넣지 않습니다.

<details>
<summary>예전 화면의 보조 지표 전체</summary>

허용 오차와 밀린 거리:

| 모델 | 화면 | 자료 | 아&#8288;이&#8288;콘: 점&#8288;수 | 2px | 4px | 8px | 글&#8288;자: 점&#8288;수 | 2px | 4px | 8px |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 57.1 | 71.4 | 100 | 100 | 95.6 | 95.6 | 100 | 100 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 94.3 | 100 | 100 | 100 | 98.8 | 98.8 | 98.8 | 98.8 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 98.8 | 98.8 | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 53.6 | 75.0 | 92.9 | 92.9 | 95.6 | 95.6 | 100 | 100 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 89.3 | 89.3 | 89.3 | 89.3 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 95.8 | 95.8 | 95.8 | 95.8 | 90.1 | 90.1 | 94.1 | 95.0 |
| Opus&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 80.0 | 95.7 | 100 | 100 | 96.2 | 96.2 | 98.8 | 98.8 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 65.7 | 65.7 | 71.4 | 77.1 | 95.4 | 95.4 | 97.1 | 98.3 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 45.7 | 50.0 | 58.6 | 87.1 | 87.9 | 87.9 | 91.2 | 98.8 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 99.0 | 99.0 | 99.0 | 99.0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 98.8 | 98.8 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

| 모델 | 화면 | 자료 | 가장 크게 밀린 거리(px) | 위치가 틀린 요소 | 못 찾은 요소 |
|---|---|---|---:|---:|---:|
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 2.63 | 8 | 0 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 0.59 | 0 | 0 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 0.65 | 0 | 0 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 1.28 | 0 | 0 |
| Haiku&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 0.90 | 0 | 0 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 0.53 | 0 | 0 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 2.00 | 0 | 0 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 2.32 | 3 | 0 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 1.00 | 0 | 0 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 2.63 | 9 | 0 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 1.00 | 0 | 0 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 1.05 | 0 | 0 |
| Opus&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 1.28 | 0 | 0 |
| Opus&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 2.63 | 5 | 0 |
| Opus&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 0.53 | 0 | 0 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 4.00 | 12 | 0 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 11.00 | 23 | 0 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 8.55 | 46 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 0.65 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 0.59 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 0.65 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Figma&nbsp;MCP | 0.53 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | REST&nbsp;JSON | 1.68 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 0.53 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 2.77 | 3 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 0.90 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 0.90 | 0 | 0 |

점수를 이루는 항목:

| 모델 | 화면 | 자료 | 찾은 글자 | 글자 위치 | 글꼴 | 글자 색 | 박스 위치 | 박스 칠 | 아이콘 위치 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 100 | 72.7 | 100 | 100 | 50.0 | 53.3 | 71.4 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 100 | 100 | 98.1 | 100 | 100 | 94.7 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 100 | 92.5 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 100 | 72.7 | 100 | 100 | 50.0 | 53.3 | 57.1 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 80.0 | 100 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 100 | 68.8 | 98.5 | 82.4 | 100 | 96.6 | 100 |
| Opus&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 100 | 85.0 | 98.1 | 100 | 83.3 | 63.2 | 80.0 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 100 | 72.5 | 100 | 100 | 33.3 | 68.4 | 80.0 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 100 | 27.5 | 100 | 100 | 16.7 | 44.7 | 65.0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | REST&nbsp;JSON | 100 | 100 | 98.5 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 100 | 92.5 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

| 모델 | 화면 | 자료 | 값 | 위치 |
|---|---|---|---:|---:|
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 90.3 | 66.7 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 100 | 100 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 100 | 100 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 97.9 | 100 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 100 | 95.8 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 90.3 | 62.5 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 95.8 | 100 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Opus&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 |
| Opus&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 95.6 | 85.7 |
| Opus&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 92.9 | 83.3 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 94.1 | 68.1 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 91.2 | 36.1 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Figma&nbsp;MCP | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | REST&nbsp;JSON | 99.1 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 100 | 95.8 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |

화면에서 읽은 CSS 값(맞음 / 틀림 / 읽을 수 없음):

| 모델 | 화면 | 자료 | 테두리 두께 | 모서리 반경 | 그림자 흐림 |
|---|---|---|---:|---:|---:|
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 5 / 0 / 10 | 12 / 0 / 8 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 11 / 4 / 0 | 20 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 7 / 0 / 8 | 20 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Haiku&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 35 / 0 / 0 | 35 / 0 / 0 | 18 / 12 / 0 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 51 / 0 / 4 | 56 / 0 / 4 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 55 / 0 / 0 | 60 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 54 / 0 / 1 | 60 / 0 / 0 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 5 / 0 / 10 | 10 / 0 / 10 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 12 / 3 / 0 | 20 / 0 / 0 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 5 / 0 / 10 | 20 / 0 / 0 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Opus&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Opus&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 30 / 0 / 25 | 35 / 0 / 25 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 18 / 0 / 37 | 23 / 0 / 37 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 19 / 0 / 36 | 24 / 0 / 36 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 5 / 0 / 10 | 19 / 1 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 5 / 0 / 10 | 15 / 1 / 4 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 5 / 0 / 10 | 15 / 1 / 4 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Figma&nbsp;MCP | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | REST&nbsp;JSON | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 55 / 0 / 0 | 60 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 55 / 0 / 0 | 60 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 52 / 0 / 3 | 60 / 0 / 0 | 0 / 0 / 0 |

출력 토큰과 시간:

| 모델 | 화면 | 자료 | 출력 토큰 | 시간 |
|---|---|---|---:|---:|
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 20,866 | 98초 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 23,540 | 108초 |
| Haiku&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 20,517 | 95초 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 19,876 | 93초 |
| Haiku&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 23,338 | 111초 |
| Haiku&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 16,073 | 72초 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 26,839 | 128초 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 32,897 | 149초 |
| Haiku&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 18,795 | 84초 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 3,238 | 37초 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 3,896 | 49초 |
| Opus&nbsp;5.5 | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 3,143 | 38초 |
| Opus&nbsp;5.5 | 설&#8288;정 | Figma&nbsp;MCP | 2,868 | 36초 |
| Opus&nbsp;5.5 | 설&#8288;정 | REST&nbsp;JSON | 3,753 | 49초 |
| Opus&nbsp;5.5 | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 2,610 | 34초 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 3,896 | 50초 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 3,841 | 45초 |
| Opus&nbsp;5.5 | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 3,135 | 38초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Figma&nbsp;MCP | 1,692 | 47초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | REST&nbsp;JSON | 2,117 | 57초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 로&#8288;그&#8288;인 | Exact&nbsp;Design&nbsp;Spec | 1,753 | 46초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Figma&nbsp;MCP | 1,717 | 46초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | REST&nbsp;JSON | 1,974 | 58초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 설&#8288;정 | Exact&nbsp;Design&nbsp;Spec | 1,583 | 42초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Figma&nbsp;MCP | 1,672 | 47초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | REST&nbsp;JSON | 1,736 | 46초 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | 가&#8288;격(예&#8288;전) | Exact&nbsp;Design&nbsp;Spec | 1,575 | 42초 |

</details>

## spec 에서 빠지는 값

모델을 쓰지 않은 별도 시험이고 커밋은 같은 `45f1c51` 입니다. 기록해 둔 Figma 프레임 41개에서 레이어 하나의 값 하나씩을 바꾸고 `spec.md` 를 다시 만들어, 새 값이 있는지 찾았습니다.

| 결과 | 그림을 바꾸는 변경 | 비율 |
|---|---:|---:|
| 새 값이 spec 에 있음 | 32,429 | 77.2% |
| spec 이 `⚠` 로 알림 | 6,823 | 16.2% |
| spec 이 내보내라고 한 그래픽에 들어 있음 | 2,740 | 6.5% |
| spec 이 바뀌었지만 값을 읽을 수 없음 | 26 | 0.1% |
| spec 이 바뀌지 않음 | 1 | 0.0% |

알려진 손실입니다.

- **한 색에 투명도가 둘일 때.** 채움의 투명도와 색(또는 그라디언트 정지점)의 투명도가 따로 있으면 spec 에는 둘을 곱한 값만 있습니다. 그려지는 색은 맞습니다.
- **내보낸 그래픽 안의 고정 위치와 스크롤.** spec 에 적지 않습니다. 그래픽을 늘릴 때만 문제가 됩니다.

흔적이 없던 변경 하나는 글자의 폭을 정하는 방식(fill 또는 fixed)이었고, 두 방식의 폭이 같은 경우였습니다. 이 시험은 여기 쓴 프레임과 바꿔 본 값만 다룹니다. 그 밖에 빠지는 것이 없다는 증명은 아닙니다.
