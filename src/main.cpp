// 수정일시: 2026-12-08 08:55
// ig-timesnap 실행 파일의 진입점. GoogleTest·GoogleMock을 초기화하고 tests/ 아래 모든 테스트를 돈다.
// GoogleTest 옵션(--gtest_filter, --gtest_output 등)은 그대로 받는다.
// GoogleTest 동작을 고칠 때는 third_party/googletest를 바꾸고 docs/GOOGLETEST_CHANGES.md에 남긴다.
#include <gmock/gmock.h>
#include <gtest/gtest.h>

int main(int argc, char** argv) {
  testing::InitGoogleMock(&argc, argv);
  return RUN_ALL_TESTS();
}
