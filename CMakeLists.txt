# 수정일시: 2026-12-08 08:55
# ig-timesnap: GoogleTest(third_party/googletest, v1.18.0을 가져와 고쳐 씀)로 만든 테스트를 실행 파일 하나로 만든다.
cmake_minimum_required(VERSION 3.16)
project(ig-timesnap LANGUAGES CXX C)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# GoogleTest는 정적 라이브러리로만 만들어 실행 파일 안에 넣는다. 설치하지 않는다.
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(INSTALL_GTEST OFF CACHE BOOL "" FORCE)
add_subdirectory(third_party/googletest EXCLUDE_FROM_ALL)

# 리눅스에서는 C·C++ 표준 라이브러리까지 정적으로 넣어, 실행 파일 하나만 옮겨도 다른 서버에서 돌게 한다.
# macOS는 시스템 라이브러리를 정적으로 넣을 수 없어 GoogleTest만 정적으로 들어간다.
option(IG_TIMESNAP_STATIC "리눅스에서 완전 정적 링크(-static)" ON)

file(GLOB_RECURSE IG_TIMESNAP_TESTS CONFIGURE_DEPENDS ${CMAKE_SOURCE_DIR}/tests/*.cpp)
add_executable(ig-timesnap src/main.cpp ${IG_TIMESNAP_TESTS})
target_link_libraries(ig-timesnap PRIVATE gmock gtest)
if(IG_TIMESNAP_STATIC AND CMAKE_SYSTEM_NAME STREQUAL "Linux")
  target_link_options(ig-timesnap PRIVATE -static)
endif()
