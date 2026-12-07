// 수정일시: 2026-12-08 08:55
// 빌드 확인용 테스트. 실행 파일 하나에 GoogleTest·GoogleMock이 함께 들어갔는지만 본다.
#include <gmock/gmock.h>
#include <gtest/gtest.h>

#include <string>

TEST(Smoke, GoogleTestRuns) { EXPECT_EQ(1 + 1, 2); }

TEST(Smoke, GoogleMockMatchersRun) {
  EXPECT_THAT(std::string("ig-timesnap"), testing::StartsWith("ig-"));
}
