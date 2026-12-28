# Poor_rooP 공개 전 검토

[한국어 소개](README.ko.md) · [Build guide](patches/README.md) · [Attribution](NOTICE.md)

## 공개 단위

**독립 저장소로 패치와 실험 자료를 함께 배포한다.** [Strata](https://github.com/Niko1221/Strata)의 두 버전을 비교하는 프로젝트다. 전체 엔진 복제본 없이 기준 커밋과 차이만 있으면 어느 버전에 무엇을 적용했는지 확인할 수 있다.

- 첫 사용자는 v0.2.35와 패치 01 조합으로 일반 채팅을 시작한다. v0.2.44는 이식·희소 어텐션·MTP 연구용으로 소개한다.
- 공식판으로 오해할 표현을 피하고 원본 저장소, 커밋, 저작권, 라이선스를 [NOTICE.md](NOTICE.md)에 명시한다.
- 이 프로젝트의 창작 부분에는 [MITNC-1.0](LICENSE)이 적용된다. [OSI 오픈소스 정의 제5항](https://opensource.org/osd)에 따라 소개에는 `source-available`을 쓴다. GitHub에서 라이선스를 새로 자동 생성해 기존 파일을 덮어쓰지 않는다.

## 이번 공개본의 검증 범위

| 항목 | 확인한 범위 | 별도로 확인할 내용 |
|---|---|---|
| 수치 | 600문항 × 3회에 해당하는 1,800행의 시간·토큰·정오 집계 | 원답 재채점과 추가 표본에서의 반복성 |
| 패치 | 두 태그의 관련 파일 해시, 7개 조합 적용·역적용, L3 헤더 일치 | Linux와 CUDA를 갖춘 장비에서 새로 빌드한 실행 파일의 동작 |
| 실행 예제 | Bash 문법과 모의 명령을 이용한 기동·재접속·중지·터널 검사 | 실제 Ubuntu 사용자 서비스와 SSH 접속 |
| 데이터 | 질문·답변 원문과 정답 키를 제외하고 번호와 집계 필드만 제공 | 별도 자료를 추가할 때 출처와 재배포 범위 확인 |

일반 채팅용 패치와 실험 자료를 배포할 때 위 범위를 함께 표시한다. GPU 재검증 전에는 새 빌드의 성능 보장이나 긴 문맥 전체에서의 정확도 보장을 내걸지 않는다.

## 배포 파일 점검

가중치, 개인용 셸 파일과 환경 변수, 비밀 키, 서버 로그, 원본 통합 문서는 공개 목록에서 제외한다. `.gitignore`는 이미 추적 중인 파일이나 폴더를 직접 압축할 때 포함되는 파일을 걸러 주지 않는다. Git 저장소를 만든 뒤에는 스테이징한 경로와 변경분을 검토하고 배포용 압축 파일은 검토한 커밋으로 만든다.

```bash
git status --short --ignored
git diff --cached --stat
git diff --cached --name-only
git ls-files
```

공개할 파일만 들어 있는 복사본에서 아래 검사를 실행한다. 마지막 두 줄은 [빌드 안내](patches/README.md)에 나온 두 기준 소스가 패치 전 상태일 때 사용한다.

```bash
set -e
python3 scripts/verify-results.py
for script in scripts/*.sh.example; do bash -n "$script"; done
python3 tests/test-launchers.py
python3 scripts/check-patches.py v0.2.35 ../Strata-085-g4
python3 scripts/check-patches.py v0.2.44 ../Strata-096-det
```

GPU가 있는 호스트에서는 빌드 후 단위 시험, 버전 표시, 모델 샤드 해시, `/health`의 모델명·문맥·슬롯·MTP 상태를 확인한다. 짧은 요청의 응답과 중지 후 프로세스 종료 여부도 확인한다. 측정 결과를 갱신하면 한영 문서와 CSV를 함께 검산한다.

## Strata에 기여할 경우

업스트림에 변경을 제안할 때 [포크](https://docs.github.com/en/pull-requests/reference/forks)를 별도로 만들고 [Strata 기여 지침](https://github.com/Niko1221/Strata/blob/main/.github/CONTRIBUTING.md)을 다시 확인한다. 첫 후보로는 단일 파일의 [03 DSA 순서 고정](patches/03-dsa-det.diff)을 검토할 수 있다. 최신 기준 코드에서 문제가 남아 있는지 확인한 뒤, 같은 입력에서의 출력 차이와 성능 비용을 함께 제시한다.

**MITNC-1.0의 제2조는 파생물에도 적용된다.** 해당 변경을 상류 MIT 조건으로도 배포하려면 필요한 권리자의 별도 허락이 있어야 한다. 공개 패치의 라이선스 표기만 바꾸어 제출하지 않는다. 01은 16개 파일을 바꾸므로 상류와 범위를 먼저 조율한다.
