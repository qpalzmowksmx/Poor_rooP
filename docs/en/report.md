# Running a 95B MoE model on an 8 GiB RTX 2070 with Strata

**English** | [한국어](../../docs/ko/RTX2070-Strata-최적화-종합보고서.md)

2026-12-28 KST · Core i7-9750H (6 cores) · 64 GB RAM · RTX 2070 8 GiB · `Unsloth UD-Q4_K_XL` (`53,382,844,864` B, 2 shards)

Unsloth `NemoChonk-Nano-95B-A7B-Preview-GGUF` · [Data guide](../../data/README.md) · [High 600 comparison in Google Sheets (Korean)](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml#gid=1383320483) · [High results (CSV)](../../data/high-600.csv). Raw responses and telemetry are omitted.

---

## 1. Results and scope

**High evaluation time including grading fell 28.4% to 11 h 46 min 38 s with `0.1.85-g4`.** Both runs scored 565/600. Six previously correct items became incorrect and six previously incorrect items became correct. The later 0.1.96 run with deterministic sparse attention scored 559/600 in 13 h 19 min 30 s. The chat engine remained `0.1.85-g4`.

Each configuration completed **one run** on a different day. Some items also appeared in screening. The comparison covers the whole setup, including thread counts and expert placement. It cannot isolate a single patch or establish accuracy on unseen items.

[Operating modes](#modes) · [Core and scoring](#core) · [Reproducibility](#dsa) · [Three configurations](#comparison) · [MTP](#mtp) · [Other trials](#trials) · [Bottlenecks](#limits)

| High · 600 Items (Headline) | `0.1.85` Stock | **`0.1.85-g4`** | `g4` vs Stock |
|---|---:|---:|---:|
| Prefill throughput | 56.22 tok/s | **97.09 tok/s** | **1.73× (+72.7%)** |
| Decode throughput | 22.47 tok/s | **34.40 tok/s** | **1.53× (+53.1%)** |
| HTTP total (`inference_s`) | 58,995.34 s (16:23:15) | **42,251.58 s (11:44:12)** | **−28.4%** |
| Total incl. judge (`elapsed_s`) | 59,206.09 s (16:26:46) | **42,397.98 s (11:46:38)** | **1.40× (−4h 40m 08s)** |
| Accuracy (6 suites × 100) | 565/600 (94.17%) | **565/600 (94.17%)** | 588 unchanged (+6/−6) |

---

<a id="modes"></a>

## 2. Context and GPU expert capacity on 0.1.85-g4

Both g4 High runs used **64K BF16 and 476 slots**. The four modes below came from separate startup and short-response tests. The [launcher templates](../../scripts/README.md) illustrate these settings.

### 2.1 Automatic allocation

Switching from `--vram-experts-gb 1.5` to `--vram-experts-gb -1 --vram-reserve-gb 0.375` added 28 slots at 64K BF16. Changing KV to Q8 added 84 more. The configured reserve was 384 MiB. Free board memory ranged from 331 to 447 MiB.

| Mode | `--ctx` / KV | `--gen` default | `dense` / `kv+scratch` / `experts` | **Measured GPU Slots** (vs 476) | Board VRAM MiB (Free) | `VmRSS` / Swap | Smoke tok/s |
|---|---:|---:|---|---:|---:|---:|---:|
| `64k-bf16` | 65,536 / `bf16` | 16,384 | 5.17 / 0.14 / 1.57 GiB | **504** (18/512, **+28**) | 7,354 (447 MiB) | 45.89 GiB / 0 B | 31.41 |
| **`64k-q8`** | 65,536 / `q8_0` | 16,384 | 4.95 / 0.14 / 1.83 GiB | **588** (21/512, **+112, +23.5%**) | 7,410 (391 MiB) | 45.89 GiB / 0 B | 31.54 (`high` 31.89) |
| **`128k-q8`** | 131,072 / `q8_0` | 32,768 | 5.33 / 0.15 / 1.48 GiB | **476** (17/512, **same slots, 2× ctx**) | 7,470 (331 MiB) | 46.06 GiB / 0 B | 31.35 |
| **`256k-q8`** | 262,144 / `q8_0` | 49,152 | 6.11 / 0.17 / 0.61 GiB | **196** (7/512) | 7,390 (411 MiB) | 46.06 GiB / 0 B | 30.92 |

Readiness thresholds are 476, 560, 448 and 168 slots. A low count alone cannot identify the cause.

Each smoke rate comes from one short “Reply with just OK.” request.

### 2.2 Context allocation tests

With fixed allocation, DSA stores keys and values in VRAM. The engine counts that memory in `dense`. Reading only `kv+scratch` understates KV memory. All three engine fields are in GiB. OK means the server loaded.

| KV | `--ctx` | Status | `dense` / `kv+scratch` / `experts` | GPU Slots | Board VRAM (Free) | `VmRSS` | Swap | Note |
|---|---:|---|---|---:|---:|---:|---:|---|
| `bf16` | 65,536 | OK | 5.17 / 0.14 / 1.48 GiB | **476** (28×17) | 7,298 (503 MiB) | 45.889 GiB | 0 B | Old `--vram-experts-gb 1.5` |
| `bf16` | 131,072 | OK | 5.80 / 0.15 / 0.96 GiB | 308 (28×11) | 7,388 (413 MiB) | 45.888 GiB | 0 B | −168 (−35%) |
| `bf16` | 196,608 | OK | 6.42 / 0.16 / 0.35 GiB | 112 (28×4) | 7,420 (381 MiB) | 45.881 GiB | 0 B | `HTTP 200 '42'` |
| `bf16` | 262,144 | OK | 7.05 / 0.17 / 0.00 GiB | **0** (CPU experts) | 7,676 (125 MiB) | 45.888 GiB | 0 B | `HTTP 200 '42'` |
| `bf16` | 393,216 | **FAIL** | — | — | OOM | — | — | `cudaMalloc(4 MiB)` |
| `q8_0` | 262,144 | OK | 6.11 / 0.17 / 0.61 GiB | **196** (28×7) | 7,388 (413 MiB) | 45.881 GiB | 0 B | +196 slots vs `bf16` 256K |
| `q8_0` | 524,288 | **FAIL** | — | — | OOM | — | — | `cudaMalloc(816 MiB)` |

Only the eight DSA layers change K/V format. The 32 GDP layers retain their recurrent state format and the indexer keys remain BF16. Each K or V row shrinks from 512 B to 272 B. This saves `8 × 2 × (512 − 272) = 3,840 B` per token, or **240 / 480 / 960 MiB** at 64K / 128K / 256K before allocator rounding and scratch space. Full-context stability, retrieval accuracy, coding quality and sustained throughput remain untested.

### 2.3 HTTP defaults and remote access

The chat server accepts per-request `reasoning_effort` overrides. A High request to the Low-default 64K Q8 server returned HTTP 200 with reasoning content. For reasoning and answer tokens combined, the server uses `max_completion_tokens`, then `max_tokens`, then the **default** `--gen`. Remaining context limits the result. The [remote setup](../../scripts/README.md) uses `127.0.0.1:8083` and SSH over LAN or Tailscale.

---

<a id="core"></a>

## 3. The g4 core and High evaluation

### 3.1 Shipped `g4` Optimization Stack

The chat binary (`af9b29e21a3a…`) linked the stock HTTP front end to g4 compute objects. [Patch 01](../../patches/01-g4.diff) also built a separate 0.1.85 comparison binary (`505bd4de10cb…`). See the [build guide](../../patches/README.md). Each row has its own baseline. Ratios do not multiply.

| Stage | Technique | Matched-Condition Gain |
|---|---|---|
| v6 | `overlap` · Start next expert DMA during CPU compute | 504 slots, 128 steps, `21.09 → 25.37 tok/s`, HTTP `51.39 → 46.71 s` (657 IDs match) |
| v8 | `aligned` · 4 B aligned loads preserving 34 B `Q8_0` | 2,847,680 values exact, 476-slot HTTP `101.22 → 92.71 s` |
| Threads | SMT on, `taskset -c 0-5`, five workers | In a separate SMT-off test, six workers raised HTTP time by 17.46% |
| v9 | `paired_rows` (AVX2 4 rows) + **W1 integer dot product** | Short HTTP `59.04 → 52.06 s` (bit-exact exponent guard) |
| Core | `stable` (ordered reduction) + **`assist`** (main thread helps tiles) | 4×2 items `97.55 → 59.53 s`, short/long HTTP **1.659× / 1.542×** |
| L3 | **`mask2`** ([`src/l3/masks.hpp`](../../src/l3/masks.hpp)) · worklist `45,060 B → 512 B` + prefetch 2 blocks | Real CPU pool **−22.76%**, decode short **−13.09%** / long **−11.10%** (6/6 pairs) |
| Final | **`C1+C2` (dist 4)** ([`src/l3/grouped.hpp`](../../src/l3/grouped.hpp)) · tile mask reuse + prefetch 4 blocks | Real prefill 5,678 groups W2 **−19.92%** (6/6), whole-model prefill **−5.85%** |

### 3.2 `mask2` Fixed-Length HTTP & HumanEval 10 Verification

The [L3 trial](../ko/L3-실험결과.md) used two diagnostic runs, six reference pairs (A/A) and six comparison pairs. The 144 timed requests allowed one final-answer token to control length and were ungraded. Reductions are paired medians.

| `mask2` Fixed-Length HTTP | `assist` | `mask2` | Median Reduction | A/A Spread | Faster Pairs |
|---|---:|---:|---:|---:|---:|
| Short 4 items · 512 decode steps | 17.87 s | 15.54 s | **13.09%** | 1.88% | 6/6 |
| Short HTTP total | 35.71 s | 33.02 s | **7.64%** | 1.04% | 6/6 |
| Long 2 items · 2,048 decode steps | 69.55 s | 61.74 s | **11.10%** | 0.69% | 6/6 |
| Long HTTP total | 83.72 s | 75.56 s | **9.60%** | 0.54% | 6/6 |

In a separate [HumanEval test](../../data/reports/07-humaneval10-g4.md), `assist` and g4 produced the same answers on ten items with 1,204 input and 4,384 generated tokens each. HTTP time fell from 170.998 s to 151.484 s (11.41%). Each ran once in fixed order. A separate stock run generated 5,069 tokens and matched six answers.

### 3.3 Full High 600-Item Verification (`0.1.85` Stock vs `0.1.85-g4`)

All three [High runs](../../data/reports/01-g4-high-600.md) used benchmark HTTP servers, identical prompts in order, one request at a time, BF16 KV, temperature 0, seed 42, MTP and lookup off. Expert cache history carried over despite zero prompt reuse. The 65,536-token budget reserved 16,384 answer tokens for LiveCodeBench and 8,192 elsewhere. Code ran in offline Docker containers, with up to three public tests per LiveCodeBench item. Multiple-choice scoring used extracted answers.

Stock used 504 slots and nine automatic threads. Both g4 runs used 476 slots and five threads on CPUs 0–5. W→C and C→W count gains and losses. Throughput divides total tokens by total stage time. Prefill supplies each first token, leaving 600 fewer decode steps than generated tokens. HTTP totals end at stream completion and graded totals extend through scoring. Both exclude loading and warm-up.

| Suite | Stock | `g4` | W→C / C→W | Prefill tok/s (Ratio) | Decode tok/s (Ratio) | Judge-incl. s (Ratio) |
|---|---:|---:|---:|---:|---:|---:|
| HumanEval | 95 | **97** | 2 / 0 | 52.29 → 86.52 (1.655×) | 21.38 → 35.13 (1.643×) | 4,518.03 → 3,084.50 (1.465×) |
| MBPP | 96 | 95 | 0 / 1 | 51.49 → 84.17 (1.635×) | 23.64 → 34.89 (1.476×) | 11,771.31 → 8,694.75 (1.354×) |
| LiveCodeBench | 97 | 96 | 0 / 1 | 57.71 → 95.98 (1.663×) | 22.35 → 33.96 (1.519×) | 31,581.07 → 23,056.70 (1.370×) |
| MMLU | 92 | 92 | 2 / 2 | 59.67 → 107.07 (1.794×) | 21.51 → 34.05 (1.583×) | 3,010.00 → 1,938.85 (1.552×) |
| MMLU-Pro | 87 | 87 | 2 / 2 | 52.61 → 94.20 (1.790×) | 22.04 → 35.21 (1.598×) | 7,831.41 → 5,299.82 (1.478×) |
| ARC-Challenge | 98 | 98 | 0 / 0 | 47.74 → 83.24 (1.744×) | 20.77 → 33.69 (1.622×) | 494.27 → 323.37 (1.529×) |
| **Total** | **565** | **565 (94.17%)** | **6 / 6** | **56.22 → 97.09 (1.727×)** | **22.47 → 34.40 (1.531×)** | **59,206.09 → 42,397.98 (1.396×)** |

- Both runs processed 185,070 input tokens. Output grew from 1,251,850 to 1,388,000 (+10.9%). Prefill time fell from 3,292.12 to 1,906.17 s. Decode time fell from 55,691.39 to 40,333.79 s. The evaluator closed reasoning early 8 and 11 times respectively, yet all requests ended with `stop`.
- Sampling every five seconds during g4 yielded 8,435 observations. Peak server swap was 0 MiB, RSS 47,223.98 MiB, board VRAM 7,300 MiB, CPU 85 °C, GPU 68.5 °C and GPU power 101.55 W. Process samples cannot establish host-wide swap use or peaks between samples.
- The chat server passed separate Low and High API checks for plain text (`42`), streaming (`121`) and a local tool round trip (`lookup_gate → RZ739`). Decode measured 31.53 and 32.24 tok/s in these short checks.

---

<a id="dsa"></a>

## 4. The 12 changed items and deterministic sparse attention

[Patch 03](../../patches/03-dsa-det.diff) targets repeatability in the experimental 0.1.96 build. The default is off. With `NCX_DSA_DET=1`, earlier positions win ties and indices are emitted in ascending order.

### 4.1 Stage 1 · Auditing the 12 Changed High Items ([`03-changed12-audit.md`](../../data/reports/03-changed12-audit.md))

Regrading the 24 stored answers reproduced all verdicts. The audit started 68 servers for 56 generations (507,955 tokens). Among the six original losses, the isolated comparison found no case where `assist` passed and only g4 failed. The three items finishing within 2,048 tokens matched. All nine longer items and six same-binary repeat pairs diverged.

Beyond 2,048 tokens, DSA selects 2,048 positions. Concurrent `atomicAdd` writes can change the order or the subset of tied positions. This is separate from expert reduction. The audit could not attribute individual historical losses to DSA.

### 4.2 Stage 2.5 · Sort-Free `emit_ordered_chunked()` ([`05-dsa-det.md`](../../data/reports/05-dsa-det.md))

Reuses existing radix `thresh`/`s_rem`, scans 8,192-element chunks across 256 threads with 2 KiB shared `GT`/`EQ` bitmasks, warp `ballot`/`popcount`, and exclusive prefix sums (**0 `atomicAdd`**). Pre-reading 16 scores/thread dropped 64K overhead from `+53.85 → +4.953 µs/layer`.

| KV Length | OFF (`DET=0`) µs/layer | ON (`DET=1`) µs/layer | ON − OFF µs/layer | Pairwise Range µs |
|---:|---:|---:|---:|---:|
| 2,049 | 34.736 | 37.465 | +2.734 | +2.695 ~ +5.989 |
| 8,192 | 53.512 | 47.024 | **−6.483** | −6.529 ~ −6.442 |
| 8,193 | 33.641 | 39.924 | +6.290 | +3.244 ~ +6.429 |
| 32,768 | 62.895 | 66.587 | +3.676 | +0.721 ~ +3.980 |
| 65,536 | 89.908 | 94.881 | **+4.953** | +4.511 ~ +5.376 |

The OFF, ON and paired difference columns each show separate medians, so the displayed values may differ slightly from direct subtraction.

- All 1,510 CUDA rows agreed with the CPU reference. Five invalid inputs triggered `cudaErrorAssert` as expected. Four Compute Sanitizer checks found no errors.
- With DET on, three repeat tests including the 8,193 boundary matched bit for bit across **2,841 IDs, 744,751,104 FP32 logits and 12,779,520 selected indices**. With DET off on MMLU item 90, order first differed at KV 2,049, logits at 2,054 and the chosen set at 2,056.
- Two isolated DET-on runs of HumanEval item 85 each generated 19,978 tokens and passed. The same item failed in the cumulative 0.1.96+DET run. A separate replay of 39,956 identical steps per mode measured 33.221 → 33.153 tok/s (−0.204%).

---

<a id="comparison"></a>

## 5. Porting g4 to 0.1.96 and comparing all three runs

The [port to Strata v0.2.44](../../data/reports/04-strata-096-g4.md) used commit `464a7bde…`, [patch 01](../../patches/01-g4.diff) and a separate [High front end](../../patches/02-high-64k.diff) for grading.

### 5.1 Port Verification (≤2,048 tokens)

Before adding DET, all three 0.1.96 builds retained 476 slots. Across 11 items up to KV length 2,047, both g4 versions matched on 2,173 IDs and 569,638,912 logits. On the first ten HumanEval items, all 20 same-order pairs matched. Both versions scored 10/10 forward and 9/10 in reverse. HTTP time rose 285.096 → 285.467 s (+0.130%) and prefill time rose 0.782%.

### 5.2 3-Way High 600-Item Comparison ([`02-096-g4-det-high-600.md`](../../data/reports/02-096-g4-det-high-600.md))

During the 0.1.96+DET run on 28 December, 9,521 samples showed peak server swap of 0 MiB, RSS of 47,227.01 MiB, board VRAM of 7,344 MiB, CPU at 87 °C, GPU at 71.66 °C and power at 99.77 W.

| Metric | `0.1.85` Stock | **`0.1.85-g4`** | `0.1.96-g4 + NCX_DSA_DET=1` | `0.1.96+DET` vs `0.1.85-g4` |
|---|---:|---:|---:|---:|
| Accuracy | 565/600 (94.17%) | **565/600 (94.17%)** | 559/600 (93.17%) | **−6** (6 gained, 12 lost) |
| Suites (HE/MBPP/LCB/MMLU/Pro/ARC) | 95/96/97/92/87/98 | 97/95/96/92/87/98 | 96/95/92/91/88/97 | LCB −4 largest drop |
| Generated tokens | 1,251,850 | 1,388,000 | 1,582,051 | **+14.0%** (+194,051) |
| Prefill tok/s (s) | 56.22 (3,292.12 s) | **97.09 (1,906.17 s)** | 94.78 (1,952.72 s) | **−2.38%** (+46.55 s) |
| Decode tok/s (s / ms/step) | 22.47 (55,691.39 s) | 34.40 (40,333.79 s / 29.07) | **34.49** (45,856.89 s / 29.00) | +0.26% *(bucket shift)* |
| HTTP / Judge-incl. total | 16:23:15 / 16:26:46 | **11:44:12 / 11:46:38** | 13:17:01 / 13:19:30 | **+13.18% / +13.14%** (+01:32:52) |

| Context Bucket | `g4-85` Steps | `96+DET` Steps | `g4-85` Decode | `96+DET` Decode | Delta | `g4-85` Hit | `96+DET` Hit | Hit Diff |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `≤ 2,048` | 163,931 | 157,598 | 33.94 tok/s | 33.69 tok/s | **−0.74%** | 35.106% | 35.065% | −0.04 %p |
| `2,049–8,192` | 227,881 | 243,567 | 33.94 tok/s | 33.66 tok/s | **−0.83%** | 36.798% | 36.725% | −0.07 %p |
| `> 8,192` | 995,588 | 1,180,286 | 34.58 tok/s | 34.77 tok/s | **+0.55%** | 42.076% | 45.900% | **+3.82 %p** |

Each request belongs to one group by final input plus output length (`usage.total_tokens`). GPU expert hit rates are weighted by decode steps. The three groups contained 499 / 70 / 31 items on g4 and 495 / 71 / 34 on 96+DET.

### 5.3 Why total time rose

- For the 24 items exceeding 8,192 tokens in both runs, decode changed from 34.54 to 34.44 tok/s, reversing the aggregate direction. The 41 items crossing that threshold in either run contributed **88.1% of the extra graded time**.
- MMLU items #305 and #345 (global positions) grew from 5,478 to 112,845 generated tokens combined. Both failed on 96+DET. Their extra 3,003.79 s accounted for **53.9%** of the increase. The other 598 items decoded at 34.40 tok/s in both runs. These post hoc groups overlap. All 600 items remain in the totals.
- 96+DET forced reasoning to end 13 times to reserve answer space. Only #263 exhausted the 65,536-token context. #202 ended without a final answer and #597 used a letter where the parser expected a number. Both failed extraction.

**The 600-item comparison changed both engine version and DET.** No same-version full run isolated DET. Mean prompt length was 308.45 tokens, maximum 2,797. Other GPUs, quantizations, long-input workloads and multi-turn cache reuse remain outside the evidence.

---

<a id="mtp"></a>

## 6. Multi-token prediction on 8 GiB

With lookup off, [patch 04](../../patches/04-mtp-vram.diff) shrinks GDP rollback history to `clamp(mtp_depth, 1, 5) + 1` slots for MTP. [Patch 05](../../patches/05-high-64k-mtp.diff) guards High generation budgets. See the [MTP trials](../../data/reports/06-mtp-screen.md).

| MTP | History Slots | `dense` GiB (Before→After) | Experts GiB | GPU Slots | Board VRAM MiB | Saved | RSS GiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Off | 0 → 0 | 5.17 → 5.17 | 1.48 → 1.48 | 476 → 476 | 7,330 → 7,330 | 0 / 0 | 45.89 |
| Depth 1 | 6 → 2 | 5.61 → 5.47 | 1.17 → 1.26 | 377 → **406** | 7,428 → 7,404 | **+29 slots** / −24 MiB | 47.49 |
| Depth 2 | 6 → 3 | 5.61 → 5.54 | 1.17 → 1.17 | 377 → 377 | 7,428 → **7,356** | 0 / **−72 MiB** | 47.49 |
| Depth 3 | 6 → 4 | 5.61 → 5.54 | 1.17 → 1.17 | 377 → 377 | 7,428 → 7,358 | 0 / −70 MiB | 47.49 |

The one-row and two-row paths differed at predicted ID 39 despite DET. Expert cache state was not reset. Screening used 13 items in both directions, giving 26 observations per configuration with adaptive depth off.

| Config (Slots) | Correct | Gen Tokens | Prefill tok/s | Decode tok/s | GPU Hit PP / TG | HTTP s | ID Match |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`mtp=0` (476)** | **26/26** | 26,352 | **97.454** | **33.393** | **20.37% / 35.91%** | 864.026 | baseline |
| `depth=1` (406) | 24/26 | 24,789 | 87.558 (−10.2%) | 31.717 (−5.0%) | 18.07% / 30.56% | 864.801 (+0.09%) | 3/26 |
| `depth=2` (377) | 26/26 | 19,203 | 86.958 (−10.8%) | 30.033 (−10.06%) | 17.29% / 29.03% | 723.124 (−16.31%) | 1/26 |

Depth 2 saved 140.902 s overall. LiveCodeBench item 17 alone saved 155.367 s as generation fell 58.2%. Excluding that item, time rose from 556.663 to 571.129 s (+2.60%). All three full evaluations used `--mtp 0`.

---

<a id="trials"></a>

## 7. Other trials

| Group | Candidate / Feature | Outcome & Reason Not Used |
|---|---|---|
| Stage 1 rejected | `cache1` (huge pages + freq/cost eviction) | Sample 17 PPL `7.2311` outside stock range (`6.7379–6.9982`) |
| Stage 1 rejected | `fast-test` (huge pages + AVX2 + Graph bundle) | ARC #31 C→A (`19/20 → 18/20`), confounded |
| Stage 1 rejected | `mapped-test` (GPU direct host read) | ARC #21/#31 wrong (`19/20 → 17/20`) |
| Stage 1 held | Standalone `tiled` / `joint` (pre-`stable`) | Lost ARC #31, later re-verified as `mask2`/`g4` |
| Stage 1 rejected | 6 CPU compute threads (`assist`) | Dropped `28.94 → 21.85 tok/s` (+17.46% HTTP) → keep **5** |
| Stage 3 held | `M1` (W1 transfer first / overlap W2 copy) | Decode `30.0178 → 30.7950 ms/step` (**+2.59% slower**) |
| Stage 3 held | `M3` (separate router/down-proj CUDA stream) | Fwd +0.43% / rev −0.82%, mean **−0.19%** |
| Stage 3 rejected | `C4` (interleaved 4-row W1) & `C5` | CPU pool time **+5.21%** (0/6 faster, 32.98% spread), skipped C5 |
| Stage 3 held | `M4` (submit small CPU results early) | Wait rose `0.6335 → 0.8692 ms/step` (**+37.2%**) |
| Stage 3 unused | `CUDA Graph` (`--cuda-graph 1`) | −0.552% total (HE10 −0.265%), below 1% bar → keep `0` |
| 0.1.96 | cuBLAS workspace | 32 MiB registered once, followed by 2,773 stream assignments. Timing impact unmeasured. |

---

<a id="limits"></a>

## 8. Bottlenecks and the 100× target

### 8.1 Early Bottleneck Measurements ([`Strata-메모리-분석.md`](../ko/Strata-메모리-분석.md))

- Of 40 blocks, 28 route each token to 10 of 512 experts. With 504 GPU slots and 44.62 GiB of host expert weights, stock assigned an estimated 165.45 of 280 tasks per decode call to the CPU (59.09%).
- The aligned output head took 2.0243 ms per step. A single weight read implies 422.68 GB/s, 97.1% of clock-based bandwidth. This is an estimate. In separate intervals, 68.96% of process LLC reads missed and system DDR traffic averaged 9.18 GB/s.
- Only 18.68% of W2 input columns were active, yet 97.42% of 32-column blocks had an active value. The `mask2` kernel prefetches the scale once per active block.
- In a 32-step `mask2` trace, 31.20 ms per step elapsed between router results arriving and submission of the CPU result copy. No GPU kernel ran for 21.61 ms of that interval. In a separate CPU replay, W1 accounted for 70.24% of cumulative worker time, activation 5.59%, W2 23.93% and reduction 0.24%.

### 8.2 Cost estimates for a 100× speedup

From `g4`, 100× stock (`pp 5,621.60`, `tg 2,246.76 tok/s`, `0.445 ms/step`) still needs **57.9× prefill** and **65.3× decode**.

- Reading 369 `Q8_0` tensors (`4.07 GB`) once at `448.064 GB/s` would take `9.07 ms/step` (~110 tok/s ceiling, 100× needs ~`9.13 TB/s`).
- Even six fully accepted tokens per pass would require `1,894.28 s` on `Q8_0` reads alone (> `556.91 s` target).
- Ideal AVX2 integer math for W1 across six cores at 3.5 GHz would still take 969.56 s at stock routing. Reaching 556.91 s requires at most 95.04 CPU expert assignments per decode call.

### 8.3 Limits of these estimates

The GPU calculation credits 4 MiB of L2 reuse. The CPU calculation keeps stock routing and assumes peak arithmetic throughput. These paths can overlap. Their costs cannot be added. In the measured g4 run, the CPU still handled 166.93 of 280 expert assignments per decode call. The 21.61 ms without a GPU kernel can include transfers. Worker percentages sum time across cores.

A useful next comparison would repeat the same 0.1.96 workload with DET off and on, control cache history, and test BF16 against Q8 with full-length retrieval and coding tasks.
