# Poor_rooP

[English](README.md) · **한국어** · [종합보고서](docs/ko/RTX2070-Strata-최적화-종합보고서.md) · [빌드](patches/README.md) · [Google 스프레드시트](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml) · [측정 데이터](data/README.md)

**RTX 2070 8 GiB 노트북에서 53.38 GB짜리 95B MoE 모델을 구동했습니다.** 같은 High 600문항을 채점까지 마치는 데 걸린 시간이 **16시간 26분 46초에서 11시간 46분 38초로 28.4% 줄었습니다.** 두 구성 모두 565문항을 맞혔습니다.

Poor_rooP은 [Niko1221/Strata](https://github.com/Niko1221/Strata)의 NemoChonk 엔진을 최적화한 독립 프로젝트입니다. 엔진에 적용할 패치 5개, 실행 예제, 실험 보고서와 검산용 데이터를 제공합니다. 이름은 ‘가난’을 거꾸로 읽으면 ‘난가?’가 되는 말장난을 영어로 옮겼습니다.

## 사용 목적에 따라 시작하기

| 목적 | 권장 경로 |
|---|---|
| 비교표 보기 | [High 600 최적화 비교](https://docs.google.com/spreadsheets/d/e/2PACX-1vSnVC59nGHuPdhRxlstRdQLqOJ0LJtjCUr4uOj4-GwHd8ReGy6McXW-EM0agQ95wRVlNdDOcMhTKFVj/pubhtml#gid=1383320483)에서 세 구성의 점수, 처리 속도, 채점 포함 시간을 한눈에 확인하세요. |
| 결과 검산 | 저장소 루트에서 `python3 scripts/verify-results.py`를 실행하세요. GPU나 가중치 없이 [1,800건](data/high-600.csv)을 검산합니다. |
| RTX 2070 8 GiB 채팅 | Strata **v0.2.35**에 [01-g4.diff](patches/01-g4.diff)만 적용해 **0.1.85-g4**를 [빌드](patches/README.md)하고 [실행 예제](scripts/README.md)를 설정하세요. |
| 반복 실행의 차이 조사 | v0.2.44에 01과 03을 적용하고 서버에서 `NCX_DSA_DET=1`을 사용하세요. [DSA 검증](data/reports/05-dsa-det.md)에서 확인한 범위를 참고하세요. |
| High 평가 방식 확인 | [평가 조건](data/README.md)과 [패치 적용 순서](patches/README.md)를 확인하세요. 02를 포함한 서버는 `final_answer_tokens`를 요구하므로 일반 채팅과 분리하세요. |

## High 600문항 결과

| 지표 | 0.1.85 기준 | **0.1.85-g4** | 0.1.96-g4 + DET |
|---|---:|---:|---:|
| 정답 | 565/600 (94.17%) | **565/600 (94.17%)** | 559/600 (93.17%) |
| 프리필 | 56.22 tok/s | **97.09 tok/s** | 94.78 tok/s |
| 디코드 | 22.47 tok/s | 34.40 tok/s | **34.49 tok/s** |
| 생성 토큰 | 1,251,850 | 1,388,000 | 1,582,051 |
| HTTP 시간 | 16:23:15 | **11:44:12** | 13:17:01 |
| 채점 포함 | 16:26:46 | **11:46:38** | 13:19:30 |

**측정 환경**은 Core i7-9750H 6코어, 공유 L3 12 MiB, DDR4 64 GB, RTX 2070 Mobile 8 GiB(`sm_75`)입니다. [Unsloth NemoChonk-Nano-95B-A7B-Preview](data/README.md)의 `UD-Q4_K_XL` 두 샤드를 사용했습니다.

HumanEval·MBPP·LiveCodeBench·MMLU·MMLU-Pro·ARC-Challenge에서 100문항씩 같은 순서로 구성당 한 번 실행했습니다. 문맥 65,536토큰, BF16 KV, High, 온도 0, 시드 42, MTP·lookup 끔을 공통 적용했습니다. LiveCodeBench는 문항당 공개 테스트 최대 3개로 채점했습니다.

- **시간과 점수** — 기준은 CPU 9스레드·GPU 전문가 504슬롯, g4 두 구성은 5스레드·476슬롯입니다. 단축률은 이 장비에서 설정을 함께 바꾼 결과입니다. g4는 기존 정답 559개를 유지했고 [6개를 잃고 6개를 새로 맞혔습니다](data/reports/03-changed12-audit.md).
- **버전 선택** — 0.1.96-g4 + DET는 디코드 속도가 조금 높았지만 생성량이 14.0% 늘어 1시간 32분 52초 더 걸렸습니다. 엔진 버전과 DSA 설정이 함께 바뀌었습니다. [시간 차이 분석](docs/ko/RTX2070-Strata-최적화-종합보고서.md#comparison)
- **메모리** — [W2 마스크](src/l3/masks.hpp)로 스레드별 활성 열 목록을 45,060 B에서 512 B로 줄였습니다. [다중 토큰 처리](src/l3/grouped.hpp)에서는 마스크를 재사용합니다. 두 파일 모두 01에 들어 있습니다. [L3 실험](docs/ko/L3-실험결과.md) · [메모리 분석](docs/ko/Strata-메모리-분석.md)

## VRAM 용량에 따른 엔진 선택

**RTX 2070 8 GiB에서는 `0.1.85-g4`를 권장합니다.** 이 노트북에서 600문항을 가장 빨리 마치면서 기준 구성과 같은 565점을 기록했습니다.

**VRAM이 12 GB 이상이라면 일반 채팅에서 Strata 공식 엔진 `0.1.96`을 먼저 시험해 볼 만합니다.** 호환되는 Mistral 5 Nano 모델과 물리 VRAM 11.5 GiB 이상의 GPU를 사용하면 Strata가 다음 토큰을 미리 제안하는 DMTP-5를 자동으로 불러올 수 있습니다. [Strata v0.2.44 릴리스 노트](https://github.com/Niko1221/Strata/releases/tag/v0.2.44)에 따르면 RTX 5070 12 GB에서 `GSQ-RCO-IQ3_S`로 채팅할 때(온도 1.0) 생성 속도가 v0.2.42의 84.5토큰/초에서 v0.2.44의 89.1토큰/초로 5.4% 올랐습니다.

이 프로젝트에서는 12 GB 이상 GPU에서 `0.1.85-g4`와 직접 비교하지 않았습니다. 위 권장 사항은 Strata 공식 배포판 기준이며, 이 저장소의 g4 패치는 `sm_75` 전용입니다.

## 채팅 모드와 한계

[채팅 템플릿](scripts/README.md)은 전문가 메모리를 자동 배치하며 기본 모드는 `64k-q8`, 추론 강도는 `low`입니다. 아래는 기동 후 짧은 요청 한 건으로 확인한 값입니다. 긴 문맥을 채웠을 때의 품질과 지속 속도는 검증하지 않았습니다.

| 모드 | 문맥 토큰 | 기본 생성 토큰 | GPU 전문가 슬롯 | 여유 VRAM |
|---|---:|---:|---:|---:|
| `64k-bf16` | 65,536 | 16,384 | 504 | 447 MiB |
| `64k-q8` | 65,536 | 16,384 | 588 | 391 MiB |
| `128k-q8` | 131,072 | 32,768 | 476 | 331 MiB |
| `256k-q8` | 262,144 | 49,152 | 196 | 411 MiB |

표의 기본 생성량은 추론과 답변을 합한 값입니다. 요청에서 남은 문맥 안의 다른 한도를 지정할 수 있습니다. 네 모드의 측정 시점에 서버 프로세스 스왑은 0 B였습니다. [운영 설정과 한계](docs/ko/RTX2070-Strata-최적화-종합보고서.md#modes)

## 이용 조건

직접 작성한 부분은 [MIT + NO CLAUDE 1.0](LICENSE)을 적용한 소스 공개 방식입니다. Strata 원본은 [MIT](LICENSES/Strata-MIT.txt)를 유지합니다. [고지와 적용 범위](NOTICE.md)를 확인하세요. 모델 가중치, 컴파일된 엔진, 문제·정답 원문, 비공개 로그는 배포하지 않습니다.

[공개 전 검토와 확인 절차](RELEASING.md)
