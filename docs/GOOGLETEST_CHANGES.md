# GoogleTest 원본과 고친 곳

## 원본

| 항목 | 값 |
|---|---|
| 버전 | v1.18.0(2026-08-10 배포, 받은 날 기준 최신) |
| 출처 | https://github.com/google/googletest/archive/refs/tags/v1.18.0.tar.gz |
| 받은 파일 SHA-256 | `6e3191c1455468b3fc35a417fb565c1c5071aee1b7e7f85e30cf48a98d37d8b5` |
| 넣은 곳 | `third_party/googletest/`(압축을 푼 내용 전체, 빼거나 고친 것 없음) |
| 라이선스 | BSD-3-Clause(`third_party/googletest/LICENSE`) |
| 넣은 날 | 2026-12-08 |

## 고친 곳

원본에서 파일을 고치면 아래 표에 한 줄씩 더한다.

| 날짜 | 파일 | 무엇을 | 왜 |
|---|---|---|---|
| - | - | 아직 없음(원본 그대로) | - |

## 원본과 비교하기

```bash
curl -sL -o googletest-1.18.0.tar.gz https://github.com/google/googletest/archive/refs/tags/v1.18.0.tar.gz
tar -xzf googletest-1.18.0.tar.gz
diff -r googletest-1.18.0 third_party/googletest
```
