# Builds the shared code for this computer: its tests, the simulated receiver and the sample
# messages for the SDKs.
cmake_minimum_required(VERSION 3.24)
project(skywatch_host C CXX)

include(FetchContent)
FetchContent_Declare(doctest
    URL https://github.com/doctest/doctest/archive/refs/tags/v2.5.3.tar.gz
    URL_HASH SHA256=174ebc4e769928959614789c5b4e9c3d0a0f81a62bb608756b127bfebfb21331)
# The official Remote ID library, only to check our decoder against its encoder.
FetchContent_Declare(opendroneid
    URL https://github.com/opendroneid/opendroneid-core-c/archive/9af94af4f55e90636ddf6499ee20db629622e6f3.tar.gz
    URL_HASH SHA256=c0103fef53407f119e9495836ae5c3fad28257a65d970785a260fe276dee8b73
    SOURCE_SUBDIR do-not-build)
set(DOCTEST_WITH_TESTS OFF)
FetchContent_MakeAvailable(doctest opendroneid)

if(SANITIZE)
    add_compile_options(-fsanitize=address,undefined -fno-sanitize-recover=all)
    add_link_options(-fsanitize=address,undefined)
endif()
add_subdirectory(../core core)

add_library(odid STATIC
    ${opendroneid_SOURCE_DIR}/libopendroneid/opendroneid.c
    ${opendroneid_SOURCE_DIR}/libopendroneid/wifi.c)
target_include_directories(odid SYSTEM PUBLIC ${opendroneid_SOURCE_DIR}/libopendroneid)
if(APPLE)  # the library needs a Linux header
    file(WRITE ${CMAKE_BINARY_DIR}/apple/byteswap.h
        "#define bswap_16 __builtin_bswap16\n#define bswap_32 __builtin_bswap32\n")
    target_include_directories(odid PRIVATE ${CMAKE_BINARY_DIR}/apple)
endif()

add_library(fake STATIC fake.cpp)
target_link_libraries(fake PUBLIC core)

add_executable(tests test_adsbee.cpp test_audio.cpp test_busy_site.cpp test_c5_bench.cpp test_contacts.cpp
    test_csbee.cpp test_phone_link.cpp test_protocol.cpp test_receiver.cpp test_remote_id.cpp test_si5351.cpp test_voice.cpp)
target_link_libraries(tests core fake odid doctest::doctest_with_main)

add_executable(skywatch-sim simulator.cpp)
target_link_libraries(skywatch-sim core fake)

add_executable(vectors vectors.cpp)
target_link_libraries(vectors core)

enable_testing()
add_test(NAME tests COMMAND tests)
add_test(NAME vectors COMMAND vectors --check ${CMAKE_CURRENT_SOURCE_DIR}/../../sdk/test-vectors.json)
