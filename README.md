# ig-timesnap

GoogleTest(C++)를 고쳐 써서, 테스트를 **실행 파일 하나**로 만드는 프로젝트다(2026-12-08 시작).
GoogleTest 원본(v1.18.0)을 저장소에 그대로 넣고(`third_party/googletest/`), 필요한 동작을 그 안에서 고친다.
고칠 내용은 정해지는 대로 [docs/GOOGLETEST_CHANGES.md](docs/GOOGLETEST_CHANGES.md)에 쌓는다.

## 상태

| 단계 | 상태 |
|---|---|
| 뼈대: GoogleTest v1.18.0 원본 반입, CMake로 실행 파일 하나 빌드, 빌드 확인 테스트 | 완료(12/08, macOS에서 빌드·실행 확인) |
| GoogleTest 고칠 내용 | 정해지는 대로 |
| 리눅스 완전 정적 링크(`-static`) | 설정만 있음, 리눅스에서 아직 빌드해 보지 않음 |

## 구조

```text
CMakeLists.txt              빌드 설정. 실행 파일 ig-timesnap 하나를 만든다
src/main.cpp                진입점. GoogleTest·GoogleMock 초기화 → 모든 테스트 실행
tests/*.cpp                 테스트. 이 폴더의 .cpp는 모두 실행 파일에 들어간다
third_party/googletest/     GoogleTest v1.18.0 원본(여기서 고쳐 쓴다, 라이선스 BSD-3-Clause)
docs/GOOGLETEST_CHANGES.md  원본 출처·체크섬과 원본에서 고친 곳
```

## 빌드·실행

CMake 3.16 이상과 C++17 컴파일러가 필요하다.

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j 8
./build/ig-timesnap
```

- GoogleTest 옵션을 그대로 받는다. 예: `./build/ig-timesnap --gtest_filter=Smoke.*`, `--gtest_output=xml:result.xml`, `--gtest_list_tests`.
- GoogleTest·GoogleMock은 정적 라이브러리로 만들어 실행 파일 안에 넣고, 설치하지 않는다.
- 리눅스에서는 C·C++ 표준 라이브러리까지 정적으로 넣는다(`IG_TIMESNAP_STATIC`, 기본 ON). 실행 파일 하나만 옮겨도 다른 서버에서 돈다. 끄려면 `-DIG_TIMESNAP_STATIC=OFF`.
- macOS는 시스템 라이브러리(libc++, libSystem)를 정적으로 넣을 수 없어 GoogleTest만 정적으로 들어간다.

## 테스트 더하기

`tests/` 아래에 `.cpp` 파일을 두면 다음 빌드부터 실행 파일에 들어간다(CMake가 폴더를 다시 읽는다).

## GoogleTest 고치기

- 고치는 곳은 `third_party/googletest/` 안이다. 원본 버전·출처·체크섬은 [docs/GOOGLETEST_CHANGES.md](docs/GOOGLETEST_CHANGES.md)에 있다.
- 원본에서 고친 파일과 이유는 같은 문서의 표에 한 줄씩 적는다. 원본과 비교할 때는 같은 버전의 원본을 받아 `diff -r`로 본다.

`.cpp`·`CMakeLists.txt`는 첫 줄에 `수정일시: YYYY-MM-DD HH:MM`(KST) 주석을 둔다. `third_party/googletest/` 원본 파일에는 넣지 않는다.
