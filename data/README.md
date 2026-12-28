# High 600 · Evaluation notes and data

[English overview](../README.md) · [한국어 개요](../README.ko.md) · [Build instructions](../patches/README.md)

## Google Sheets · 공개 스프레드시트

[전체 스프레드시트 열기 · Open the published spreadsheet](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml)

RTX 2070 최적화 결과는 ‘High 600 최적화 비교’ 탭의 **01 전체 요약**과 **02 종목별 비교**에서 확인하세요. 05·06은 별도 채팅 모드와 문맥 길이 시험입니다. ‘점수와 시간’의 Max 열은 219문항까지의 중간 집계입니다.

The spreadsheet is in Korean. For the RTX 2070 comparison, start with sections 01 and 02 in the High 600 tab. Sections 05 and 06 cover separate chat presets and context limits. The Max column in the broader comparison covers only 219 items.

| 탭 | What you can compare |
|---|---|
| [High 600 최적화 비교](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml#gid=1383320483) | Scores, speed and grading time across three Strata configurations, overall and by suite |
| [점수와 시간](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml#gid=1200372116) | Qwen4 and Mistral 5 Nano results across hardware and reasoning settings |
| [토큰과 속도](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml#gid=1757261488) | Generation length, reasoning tokens and throughput |

공개 시트에는 문항 ID별 정오와 외부 실험의 요청 ID·토큰 수가 포함됩니다. 아래 검산용 CSV에는 이 프로젝트의 High 실행 3회만 담았고, 문항은 평가 순번으로 구분합니다.

The public sheet includes item IDs with grades and external request IDs with token counts. The verification CSV below covers only the three local High runs and identifies items by evaluation order.

## Recalculate the results · 결과 검산

From the repository root with Python 3.9+ and the standard library, run

```bash
python3 scripts/verify-results.py
```

[high-600.csv](high-600.csv) contains 1,800 rows, one per request. Pair runs by `pos` (1–600), with 100 requests per suite. Positions refer to this evaluation order. Dataset IDs, questions, answers, private tests, reasoning text and host logs are omitted. The [script](../scripts/verify-results.py) checks the numeric records and recomputes totals and paired changes offline. Independent grading or an exact prompt replay requires additional inputs.

| Run | Date (KST) | CPU threads | GPU expert slots | Correct | HTTP seconds | Seconds including grading |
|---|---|---:|---:|---:|---:|---:|
| `stock085` | 2026-12-21 | 9 (auto) | 504 | 565 | 58,995.34 | 59,206.09 |
| `g4_085` | 2026-12-27 | 5 | 476 | 565 | 42,251.58 | 42,397.98 |
| `g4_096_det` | 2026-12-28 | 5 | 476 | 559 | 47,821.31 | 47,969.94 |

Each configuration completed one run in the same order. Stock denotes the baseline compute path with High answer budgeting. The g4 runs pinned CPUs 0–5, capped GPU experts at 1.5 GiB and disabled CUDA graphs and expert profiling. The 0.1.96 run enabled `NCX_DSA_DET=1` in an executable containing all five patches. MTP was off. Differences in execution settings, dates and generated lengths limit attribution to individual patches. Some examples also informed earlier candidate selection.

**채점 포함 종료 시간**은 요청별 `elapsed_s`의 합이다. 순정과 g4의 정오 판정이 같은 문항은 588개이며, 그중 정답은 559개다. 세 구성 모두 정답인 문항은 551개, 모두 오답은 25개, 판정이 달라진 문항은 24개다. 공개 CSV로 합계와 변화는 검산할 수 있다. 문제와 정답 원문, 채점 환경은 별도로 확보해야 재채점할 수 있다.

## Test conditions · 평가 조건

- **Model** — [Unsloth NemoChonk-Nano-95B-A7B-Preview, UD-Q4_K_XL](https://huggingface.co/unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF/tree/230bd63684ec5070de38c6feecec8ce2767de429/UD-Q4_K_XL). Total size 53,382,844,864 bytes. Obtain the weights from the provider under its terms.
- **Requests** — Single stream, High, BF16 KV, 65,536 tokens, temperature 0, seed 42, MTP and lookup disabled. Per request, `max_tokens = 65536 − prompt_n`. Reserve and cap the final answer at 16,384 tokens for LiveCodeBench and 8,192 otherwise. No prompt reuse (`cache_n=0`). Expert placement can carry over between requests.
- **Grading** — Final answers only. Generated code ran in network-disabled Docker containers. LiveCodeBench used **up to three public tests** per item. Multiple-choice grading extracted an option and compared it with the key. Parsing failures count as misses. Results describe this sample and protocol. They are unsuitable for direct comparison with full benchmark leaderboards.
- **Coverage** — Mean input 308.45 tokens, maximum 2,797. A 65,536-token budget leaves space for generation. This workload does not establish long-input quality for 64K–256K chat modes.

| GGUF shard | Bytes | SHA-256 |
|---|---:|---|
| 00001-of-00002 | 49,524,185,280 | `acaa1922b5c5ec587179a7781ae1d144a985b7929406e9a21c4d59dc0a594c8d` |
| 00002-of-00002 | 3,858,659,584 | `c874ab8b2eac25887ac94889ef1bf966f91945e35f107f020d1f1b84b94ff5c4` |

## Reading the CSV · 지표 정의

| Columns | Meaning |
|---|---|
| `run, pos, suite` | Configuration, global position, evaluation suite |
| `correct, status, finish` | Binary grade, judge status, server finish reason. A normal stop can still yield an incorrect or empty answer. |
| `prompt_n, prompt_ms, cache_n` | Input tokens, prefill milliseconds, reused prompt tokens |
| `predicted_n, predicted_ms` | Timed decode steps and milliseconds. The first generated token is outside this step count. |
| `completion_tokens, reasoning_tokens, answer_tokens` | Total generation and two subcounts. The difference is two tokens except for the empty final answer at 096+DET #202, where it is one. |
| `answer_limit, forced_think_end` | Final-answer budget and whether the engine forced reasoning to end |
| `first_piece_s, inference_s, elapsed_s` | Time to first streamed piece, HTTP stream completion, and request completion including grading, all in seconds |
| `vram_hit_pct` | Server-reported expert hit percentage for the request |

Compute throughput as `1000 × sum(prompt_n) / sum(prompt_ms)` for prefill and `1000 × sum(predicted_n) / sum(predicted_ms)` for decode. HTTP throughput uses `sum(completion_tokens) / sum(inference_s)`. Load and warm-up are excluded. Intervals in seconds are rounded to six decimal places in the CSV.

종목별 속도는 토큰 합계를 시간 합계로 나눠 계산한다. 긴 요청의 비중이 결과에 큰 영향을 준다. 특히 0.1.96-g4 + DET와 0.1.85-g4의 채점 포함 시간 차이 5,571.95초 중 3,003.79초(53.9%)가 MMLU 두 문항 #305·#345에서 발생했다. 입력과 생성 토큰을 더해 길이 구간을 나누면 같은 문항도 실행에 따라 다른 구간에 들어갈 수 있다.

[Earlier score and time comparison](scores-and-times.csv) includes a partial Max run (219 items) and Mac results on different hardware. Only the three High columns correspond to the 1,800 records above. The first 200 items cover HumanEval and MBPP. Earlier results are historical context.

## Stage reports · 단계별 기록

| Question | Korean report |
|---|---|
| How did score and time change by suite? | [01 · 0.1.85-g4](reports/01-g4-high-600.md) · [02 · 0.1.96-g4 + DET](reports/02-096-g4-det-high-600.md) |
| Which outcomes changed at equal total score? | [03 · 정오 변동 12문항](reports/03-changed12-audit.md) |
| What changed when porting to 0.1.96? | [04 · 이식 및 대조 시험](reports/04-strata-096-g4.md) |
| How was ordering tested? | [05 · 결정론적 DSA](reports/05-dsa-det.md) |
| Was speculative decoding beneficial? | [06 · MTP 깊이 선별](reports/06-mtp-screen.md) |
| How was g4 first screened? | [07 · HumanEval 10문항 속도 시험](reports/07-humaneval10-g4.md) |
