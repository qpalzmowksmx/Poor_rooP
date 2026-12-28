# Poor_rooP

**English** · [한국어](README.ko.md) · [Full report](docs/en/report.md) · [Build guide](patches/README.md) · [Google Sheets (Korean)](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml) · [Benchmark data](data/README.md)

**A 53.38 GB, 95B MoE model on a laptop with 8 GiB of VRAM.** On the same 600 High requests, time including grading fell from **16h 26m 46s to 11h 46m 38s**. Both configurations answered 565 items correctly. The optimized configuration finished **28.4% sooner**.

Poor_rooP is an independent set of five patches for the NemoChonk engine in [Niko1221/Strata](https://github.com/Niko1221/Strata), with launcher templates, reports and data. The name mirrors the Korean wordplay *가난* (“poverty”) read backwards as *난가?* (“Is that me?”).

## Where to start

| Goal | First step |
|---|---|
| Compare the three runs | Open [High 600 in Google Sheets](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml#gid=1383320483) for scores, throughput and total time including grading. |
| Verify the results offline | Run `python3 scripts/verify-results.py` at the repository root. The [1,800 records](data/high-600.csv) need no model or GPU. |
| Chat on the 8 GiB RTX 2070 | [Build](patches/README.md) Strata **v0.2.35** with [01-g4.diff](patches/01-g4.diff) only. Use the [launcher templates](scripts/README.md) with **0.1.85-g4**. |
| Investigate repeatability | Apply 01 and 03 to v0.2.44 and set `NCX_DSA_DET=1` on the server. See [the tested DSA path](docs/en/report.md#dsa). |
| Study the High benchmark | Read the [protocol](data/README.md) and [patch combinations](patches/README.md). Use a separate build for 02, which requires `final_answer_tokens` in requests. |

## High results on 600 items

| Metric | 0.1.85 baseline | **0.1.85-g4** | 0.1.96-g4 + DET |
|---|---:|---:|---:|
| Correct | 565/600 (94.17%) | **565/600 (94.17%)** | 559/600 (93.17%) |
| Prefill | 56.22 tok/s | **97.09 tok/s** | 94.78 tok/s |
| Decode | 22.47 tok/s | 34.40 tok/s | **34.49 tok/s** |
| Generated tokens | 1,251,850 | 1,388,000 | 1,582,051 |
| HTTP time | 16:23:15 | **11:44:12** | 13:17:01 |
| Including grading | 16:26:46 | **11:46:38** | 13:19:30 |

**Hardware and model** — Core i7-9750H with six cores and 12 MiB shared L3, 64 GB DDR4, RTX 2070 Mobile 8 GiB (`sm_75`), and two `UD-Q4_K_XL` shards of [Unsloth NemoChonk-Nano-95B-A7B-Preview](data/README.md).

Each configuration ran once in the same order, with 100 items each from HumanEval, MBPP, LiveCodeBench, MMLU, MMLU-Pro and ARC-Challenge. All three runs used a 65,536-token context, BF16 KV, High reasoning, temperature 0, seed 42, MTP off and lookup off. LiveCodeBench scoring used up to three public tests per item.

- **Time and quality** — The baseline used nine CPU threads and 504 GPU expert slots. Both g4 configurations used five threads and 476 slots. The speedup measures the combined changes on this machine. Of the baseline successes, 559 stayed correct. [Six were lost and six gained](docs/en/report.md#core).
- **Engine choice** — 0.1.96-g4 + DET decoded slightly faster but generated 14.0% more tokens, adding 1h 32m 52s. Both engine version and DSA behavior changed. [Timing analysis](docs/en/report.md#comparison)
- **Memory** — The [W2 mask](src/l3/masks.hpp) reduced per-thread active-column storage from 45,060 B to 512 B. [Multi-token tiles](src/l3/grouped.hpp) reuse masks. Both headers are included in patch 01. [L3 experiment](docs/ko/L3-실험결과.md) · [Memory analysis](docs/ko/Strata-메모리-분석.md) (Korean)

## Choosing an engine by VRAM

**On the 8 GiB RTX 2070, we recommend `0.1.85-g4`.** It finished the 600-item evaluation fastest on this laptop and matched the baseline score of 565.

**For everyday chat on GPUs with 12 GB of VRAM or more, try the official Strata `0.1.96` engine first.** With a compatible Mistral 5 Nano model and at least 11.5 GiB of physical VRAM, Strata can load the DMTP-5 speculative decoder automatically. The [Strata v0.2.44 release notes](https://github.com/Niko1221/Strata/releases/tag/v0.2.44) report a 5.4% increase in chat throughput on an RTX 5070 12 GB with `GSQ-RCO-IQ3_S` at temperature 1.0, from 84.5 tok/s on v0.2.42 to 89.1 tok/s on v0.2.44.

We have not compared that setup directly with `0.1.85-g4` on a 12 GB or larger GPU. The 12 GB recommendation applies to the official Strata release. The g4 patch here targets `sm_75` only.

## Chat presets and limits

The [chat launcher](scripts/README.md) places experts automatically and defaults to `64k-q8` with `low` reasoning. These are startup measurements with a short request. Quality and sustained throughput at full context remain untested.

| Preset | Context tokens | Default generation tokens | GPU expert slots | Free VRAM |
|---|---:|---:|---:|---:|
| `64k-bf16` | 65,536 | 16,384 | 504 | 447 MiB |
| `64k-q8` | 65,536 | 16,384 | 588 | 391 MiB |
| `128k-q8` | 131,072 | 32,768 | 476 | 331 MiB |
| `256k-q8` | 262,144 | 49,152 | 196 | 411 MiB |

Generation includes reasoning and final output. Requests can override the default within the available context. Sampled server process swap was 0 B for these presets. [Context and memory measurements](docs/en/report.md#modes)

## Terms

Original contributions are source-available under [MIT + NO CLAUDE 1.0](LICENSE). Strata retains its [MIT license](LICENSES/Strata-MIT.txt). See [attribution and scope](NOTICE.md). Weights, executables, questions, answer keys and private logs are excluded from the release.

[Release checks (Korean)](RELEASING.md)
