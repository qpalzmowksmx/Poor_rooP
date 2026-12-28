# Building the NemoChonk engine · 패치와 빌드

[English overview](../README.md) · [한국어 안내](../README.ko.md) · [Upstream commits and notices](../NOTICE.md)

Start with **01 only** on Strata **v0.2.35** for the chat server. The Strata release tag and engine version use different numbers. Use a fresh source tree for each row below. All paths in the patch files start at the Strata repository root.

| Strata tag | Engine | Apply in this order | Interface |
|---|---|---|---|
| v0.2.35 | 0.1.85 | 01 | Laptop chat server, compatible with the [launch templates](../scripts/README.md) |
| v0.2.35 | 0.1.85 | 01 → 02 | High benchmark interface, patch application checked only for this combination |
| v0.2.44 | 0.1.96 | 01 or 01 → 03 | Chat port, optional deterministic DSA |
| v0.2.44 | 0.1.96 | 01 → 02 or 01 → 02 → 03 | High, with optional DSA control |
| v0.2.44 | 0.1.96 | 01 → 02 → 03 → 04 → 05 | High with experimental MTP support |

Patch 01 requires a single `sm_75` GPU and a prefill chunk of 256. When launching g4 directly, pass `--gpus 1 --chunk 256` to pin these settings. The [chat launcher](../scripts/README.md) already does this. For the 12 GB chat configuration described in the [overview](../README.md), use the [official Strata v0.2.44 release](https://github.com/Niko1221/Strata/releases/tag/v0.2.44) with its supported model and drafter.

## Build 0.1.85-g4 for chat

Use Linux x86-64, AVX2/FMA/F16C, an NVIDIA SM 75 GPU, CMake 3.24+, a C++20 compiler, a compatible NVIDIA driver and CUDA toolkit, Git and Python 3.9+. The port experiments used GCC 13.3 and CUDA 13.0.88. Patch 01 checks for exactly one CUDA architecture (75). Build from the full Strata source tree so that shared engine sources are available.

Run this block in Bash from the Poor_rooP root. Choose an unused sibling directory for the clone.

```bash
set -e
KIT="$PWD"
SRC="$KIT/../Strata-085-g4"
git clone --depth 1 --branch v0.2.35 https://github.com/Niko1221/Strata.git "$SRC"
test "$(git -C "$SRC" rev-parse HEAD)" = 1503ce9f3b2b175c7b1feb74c1f2dd5cf58656e2
python3 "$KIT/scripts/check-patches.py" v0.2.35 "$SRC"
git -C "$SRC" apply --check "$KIT/patches/01-g4.diff"
git -C "$SRC" apply "$KIT/patches/01-g4.diff"

cmake -S "$SRC/engine/src/nemochonk" -B "$SRC/build" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=75 \
  -DNEMOCHONK_VERSION=0.1.85-g4
cmake --build "$SRC/build" --parallel 2 --target strata-nemochonk nc_unit_test
"$SRC/build/nc_unit_test"
"$SRC/build/strata-0.1.85-g4" --version
```

The build target is `strata-nemochonk`. Patch 01 names the executable `strata-0.1.85-g4`. Set `STRATA_ROOT` to the absolute clone path and `MODEL_DIR` to the directory containing [both model shards](../data/README.md). Follow the [launcher instructions](../scripts/README.md). The recipe reconstructs the g4 source configuration. Historical binaries used in the 600-item runs may differ from a clean rebuild.

## Inspect the experimental port

For a separate 0.1.96 checkout, run from the Poor_rooP root. This example enables the DSA switch while preserving the general chat interface.

```bash
set -e
KIT="$PWD"
SRC="$KIT/../Strata-096-det"
git clone --depth 1 --branch v0.2.44 https://github.com/Niko1221/Strata.git "$SRC"
test "$(git -C "$SRC" rev-parse HEAD)" = 464a7bde8c67caf98a65a971fa8bc9856720941c
python3 "$KIT/scripts/check-patches.py" v0.2.44 "$SRC"
git -C "$SRC" apply "$KIT/patches/01-g4.diff"
git -C "$SRC" apply "$KIT/patches/03-dsa-det.diff"
cmake -S "$SRC/engine/src/nemochonk" -B "$SRC/build" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=75 \
  -DNEMOCHONK_VERSION=0.1.96-g4
cmake --build "$SRC/build" --parallel 2 --target strata-nemochonk nc_unit_test
"$SRC/build/nc_unit_test"
"$SRC/build/strata-0.1.96-g4" --version
```

Set `NCX_DSA_DET=1` in the **engine process** environment to enable 03. The default is `0`. Setting it in a client terminal leaves an already-running server unchanged.

## What each patch changes

| File | Behavior |
|---|---|
| [01-g4.diff](01-g4.diff) | Overlap CPU and GPU work, align Q8 reads, stabilize expert reduction, let the main thread help, and reuse W2 masks. Includes [masks.hpp](../src/l3/masks.hpp) and [grouped.hpp](../src/l3/grouped.hpp) with their compile-time settings. No manual copying needed. |
| [02-high-64k.diff](02-high-64k.diff) | Changes HTTP validation and reserves the final answer budget. Ordinary requests without `final_answer_tokens` will fail. |
| [03-dsa-det.diff](03-dsa-det.diff) | Optionally emit sparse attention positions in a fixed order. Limited to the tested DSA path. |
| [04-mtp-vram.diff](04-mtp-vram.diff) | Size rollback storage by MTP depth when lookup is disabled. |
| [05-high-64k-mtp.diff](05-high-64k-mtp.diff) | Extends 02 to bound draft count by the remaining budgets. Uses the newer engine API. |

For High, apply each listed file in order **before** configuring a fresh build. Use `reasoning_effort="high"`, `--lookup 0` and `--mtp 0` for the reported comparison. Send `max_tokens = 65536 − tokenized input length` and an integer `final_answer_tokens` of 8,192 or 16,384 according to the [evaluation notes](../data/README.md). The answer limit must fit within `max_tokens − 2`. An incompatible request returns HTTP 400. The High interface changes the dispatch and accounting even on a baseline without g4.

The [check script](../scripts/check-patches.py) compares six source files with the [v0.2.35](v0.2.35.sha256) or [v0.2.44](v0.2.44.sha256) manifest, then applies and reverses each supported combination on temporary copies. It checks both L3 headers byte for byte. Compilation, unit tests and inference require separate checks on the target host.

## 한국어 요약

RTX 2070의 일반 채팅은 위 첫 번째 빌드 예제처럼 **v0.2.35에 01만** 적용합니다. `strata-nemochonk`는 빌드 대상 이름이며 실제 파일은 `build/strata-0.1.85-g4`입니다. 두 번째 예제는 v0.2.44의 일반 채팅에 DSA 선택 기능을 추가합니다. 결정론적 경로를 쓰려면 서버를 시작할 때 `NCX_DSA_DET=1`을 지정하세요.

g4를 직접 실행할 때는 `--gpus 1 --chunk 256`을 지정하세요. 패치 01은 `sm_75` GPU 한 장과 256토큰 단위의 입력 처리를 전제로 합니다. 12 GB 이상 GPU에서 DMTP-5를 시험할 때는 [Strata 공식 배포판](https://github.com/Niko1221/Strata/releases/tag/v0.2.44)을 사용하세요.

600문항 평가는 답변 예산을 따로 확보하는 HTTP 경로를 사용했습니다. 02를 적용하면 일반 채팅 요청이 거절될 수 있으므로 별도 소스와 빌드 디렉터리를 사용하세요. 04·05는 MTP 연구용이며 세 본평가는 모두 MTP를 껐습니다. 패치 검사는 원본 파일 해시와 적용·역적용을 확인합니다. GPU 환경에서 빌드와 추론을 별도로 확인해야 합니다.
