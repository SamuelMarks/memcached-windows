set(CMAKE_POLICY_VERSION_MINIMUM 3.5)
cmake_minimum_required(VERSION 3.24)
if(POLICY CMP0091)
    cmake_policy(SET CMP0091 NEW)
endif()
if(POLICY CMP0141)
    cmake_policy(SET CMP0141 NEW)
endif()
if(POLICY CMP0169)
    cmake_policy(SET CMP0169 OLD)
endif()
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>DLL")
set(CMAKE_MSVC_DEBUG_INFORMATION_FORMAT "Embedded")

# Upstream Memcached Source Location
if(NOT DEFINED MEMCACHED_SOURCE_DIR)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/memcached/items.c")
        set(MEMCACHED_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/memcached")
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../memcached/items.c")
        set(MEMCACHED_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../memcached")
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/items.c")
        set(MEMCACHED_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
    else()
        set(MEMCACHED_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/memcached")
    endif()
endif()
get_filename_component(MEMCACHED_SOURCE_DIR "${MEMCACHED_SOURCE_DIR}" ABSOLUTE)

if(NOT DEFINED MEMCACHED_VERSION)
    if(EXISTS "${MEMCACHED_SOURCE_DIR}/version.num")
        file(STRINGS "${MEMCACHED_SOURCE_DIR}/version.num" FILE_VERSION LIMIT_COUNT 1)
        string(STRIP "${FILE_VERSION}" FILE_VERSION)
        if(FILE_VERSION MATCHES "^[0-9]")
            set(MEMCACHED_VERSION "${FILE_VERSION}")
        endif()
    endif()
endif()

if(NOT DEFINED MEMCACHED_VERSION OR "${MEMCACHED_VERSION}" STREQUAL "")
    set(MEMCACHED_VERSION "1.6.45")
endif()

# Fallback to FetchContent if pristine upstream source tree is not present locally
if(NOT EXISTS "${MEMCACHED_SOURCE_DIR}/items.c")
    include(FetchContent)
    FetchContent_Declare(
        upstream_memcached
        GIT_REPOSITORY https://github.com/memcached/memcached.git
        GIT_TAG ${MEMCACHED_VERSION}
    )
    FetchContent_MakeAvailable(upstream_memcached)
    set(MEMCACHED_SOURCE_DIR "${upstream_memcached_SOURCE_DIR}")
endif()

# Clean version for CMake project() command (numeric: X.Y.Z)
string(REGEX MATCH "^([0-9]+\.[0-9]+(\.[0-9]+)?)" CMAKE_PROJ_VER "${MEMCACHED_VERSION}")
if(NOT CMAKE_PROJ_VER)
    set(CMAKE_PROJ_VER "1.6.45")
endif()

if((CMAKE_SYSTEM_NAME STREQUAL "Windows" OR CMAKE_SYSTEM_NAME STREQUAL "DOS") AND CMAKE_HOST_SYSTEM_NAME STREQUAL "Darwin")
    set(CMAKE_OSX_ARCHITECTURES "")
endif()

project(memcached-windows VERSION ${CMAKE_PROJ_VER} LANGUAGES C)

if(CMAKE_HOST_SYSTEM_NAME MATCHES "Darwin|Linux" AND (WIN32 OR MSVC) AND NOT CMAKE_CROSSCOMPILING_EMULATOR)
    find_program(WINE_PROGRAM wine)
    if(WINE_PROGRAM)
        set(CMAKE_CROSSCOMPILING_EMULATOR "${WINE_PROGRAM}" CACHE STRING "Cross-compiling emulator" FORCE)
    endif()
endif()

if(MSVC)
    string(REPLACE "/Zi" "/Z7" CMAKE_C_FLAGS_DEBUG "${CMAKE_C_FLAGS_DEBUG}")
    string(REPLACE "/Zi" "/Z7" CMAKE_C_FLAGS_RELWITHDEBINFO "${CMAKE_C_FLAGS_RELWITHDEBINFO}")
    if(CMAKE_CROSSCOMPILING OR NOT CMAKE_HOST_WIN32)
        string(REPLACE "/Fd<TARGET_COMPILE_PDB>" "" CMAKE_C_COMPILE_OBJECT "${CMAKE_C_COMPILE_OBJECT}")
        string(REPLACE "/FS" "" CMAKE_C_COMPILE_OBJECT "${CMAKE_C_COMPILE_OBJECT}")
        set(CMAKE_EXE_LINKER_FLAGS "${CMAKE_EXE_LINKER_FLAGS} /MANIFEST:NO /INCREMENTAL:NO")
        set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} /MANIFEST:NO /INCREMENTAL:NO")
        string(REPLACE "/INCREMENTAL:NO" "/INCREMENTAL" CMAKE_EXE_LINKER_FLAGS_DEBUG "${CMAKE_EXE_LINKER_FLAGS_DEBUG}")
        string(REPLACE "/INCREMENTAL" "/INCREMENTAL:NO" CMAKE_EXE_LINKER_FLAGS_DEBUG "${CMAKE_EXE_LINKER_FLAGS_DEBUG}")
        string(REPLACE "/INCREMENTAL:NO" "/INCREMENTAL" CMAKE_SHARED_LINKER_FLAGS_DEBUG "${CMAKE_SHARED_LINKER_FLAGS_DEBUG}")
        string(REPLACE "/INCREMENTAL" "/INCREMENTAL:NO" CMAKE_SHARED_LINKER_FLAGS_DEBUG "${CMAKE_SHARED_LINKER_FLAGS_DEBUG}")
    endif()
endif()

if(MSVC)
    set(CMAKE_C_STANDARD 99)
else()
    set(CMAKE_C_STANDARD 11)
endif()
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

if(APPLE)
    add_compile_definitions(_DARWIN_C_SOURCE=1)
elseif(UNIX)
    add_compile_definitions(_GNU_SOURCE=1)
endif()

# User configurable options
option(ENABLE_EXTSTORE "Enable external storage engine" ON)
option(ENABLE_TLS "Enable TLS support via OpenSSL" OFF)
option(ENABLE_SASL "Enable SASL authentication" OFF)
option(ENABLE_PROXY "Enable proxy functionality with Lua" OFF)
option(BUILD_TESTING "Build test executables" ON)

# Dependency management via FetchContent
include(FetchContent)

# 1. auto-win-msvc compatibility layer & zero-patch CST source transformer
get_filename_component(_AWM_SIBLING_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../auto-win-msvc" ABSOLUTE)
if(EXISTS "${_AWM_SIBLING_DIR}/CMakeLists.txt")
    if(NOT DEFINED FETCHCONTENT_SOURCE_DIR_AUTO_WIN_MSVC AND NOT DEFINED FETCHCONTENT_SOURCE_DIR_AUTO-WIN-MSVC)
        set(FETCHCONTENT_SOURCE_DIR_AUTO_WIN_MSVC "${_AWM_SIBLING_DIR}" CACHE PATH "Local auto-win-msvc source dir")
    endif()
endif()
if(DEFINED FETCHCONTENT_SOURCE_DIR_AUTO_WIN_MSVC AND NOT DEFINED FETCHCONTENT_SOURCE_DIR_AUTO-WIN-MSVC)
    set(FETCHCONTENT_SOURCE_DIR_AUTO-WIN-MSVC "${FETCHCONTENT_SOURCE_DIR_AUTO_WIN_MSVC}" CACHE PATH "Local auto-win-msvc source dir")
elseif(DEFINED FETCHCONTENT_SOURCE_DIR_AUTO-WIN-MSVC AND NOT DEFINED FETCHCONTENT_SOURCE_DIR_AUTO_WIN_MSVC)
    set(FETCHCONTENT_SOURCE_DIR_AUTO_WIN_MSVC "${FETCHCONTENT_SOURCE_DIR_AUTO-WIN-MSVC}" CACHE PATH "Local auto-win-msvc source dir")
endif()

set(BUILD_SHARED_LIBS OFF CACHE BOOL "Build static libraries" FORCE)
set(AUTO_WIN_MSVC_BUILD_TESTING OFF CACHE BOOL "Disable auto-win-msvc tests" FORCE)

FetchContent_Declare(
    auto_win_msvc
    GIT_REPOSITORY https://github.com/SamuelMarks/auto-win-msvc.git
    GIT_TAG 7c663269c7d511fc4a0f3e33bd6a20d6fde66a55
)
FetchContent_GetProperties(auto_win_msvc)
if(NOT auto_win_msvc_POPULATED)
    FetchContent_Populate(auto_win_msvc)
endif()

include("${auto_win_msvc_SOURCE_DIR}/cmake/AutoWinMsvcTransform.cmake")

if(WIN32 OR MSVC)
    if(NOT TARGET auto-win-msvc)
        add_subdirectory(${auto_win_msvc_SOURCE_DIR} ${auto_win_msvc_BINARY_DIR} EXCLUDE_FROM_ALL)
    endif()
else()
    if(NOT TARGET auto-win-msvc)
        add_library(auto-win-msvc INTERFACE)
    endif()
endif()

# 2. Libevent 2.x
set(EVENT__LIBRARY_TYPE "STATIC" CACHE STRING "" FORCE)
set(EVENT__DISABLE_TESTS ON CACHE BOOL "" FORCE)
set(EVENT__DISABLE_SAMPLES ON CACHE BOOL "" FORCE)
set(EVENT__DISABLE_BENCHMARK ON CACHE BOOL "" FORCE)
set(EVENT__MSVC_STATIC_RUNTIME OFF CACHE BOOL "" FORCE)
if(NOT ENABLE_TLS)
    set(EVENT__DISABLE_OPENSSL ON CACHE BOOL "" FORCE)
endif()
set(EVENT__BUILD_SHARED_LIBRARIES OFF CACHE BOOL "" FORCE)

FetchContent_Declare(
    libevent
    GIT_REPOSITORY https://github.com/libevent/libevent.git
    GIT_TAG release-2.1.12-stable
)

FetchContent_GetProperties(libevent)
if(NOT libevent_POPULATED)
    FetchContent_Populate(libevent)
    add_subdirectory(${libevent_SOURCE_DIR} ${libevent_BINARY_DIR} EXCLUDE_FROM_ALL)
endif()

foreach(_ev_tgt event_core_static event_extra_static event_core event_extra event_core_shared event_extra_shared)
    if(TARGET ${_ev_tgt})
        get_target_property(_ev_tgt_type ${_ev_tgt} TYPE)
        if(NOT _ev_tgt_type STREQUAL "INTERFACE_LIBRARY")
            if(MSVC)
                target_compile_options(${_ev_tgt} PRIVATE /w)
            else()
                target_compile_options(${_ev_tgt} PRIVATE -w)
            endif()
        endif()
    endif()
endforeach()

if(NOT TARGET libevent::core)
    if(TARGET event_core_static)
        add_library(libevent::core ALIAS event_core_static)
    elseif(TARGET event_core)
        add_library(libevent::core ALIAS event_core)
    endif()
endif()

if(NOT TARGET libevent::extra)
    if(TARGET event_extra_static)
        add_library(libevent::extra ALIAS event_extra_static)
    elseif(TARGET event_extra)
        add_library(libevent::extra ALIAS event_extra)
    endif()
endif()

# Generate config.h
set(CONFIG_H_CONTENT [=[/* Generated by CMake for memcached */
#ifndef CONFIG_H
#define CONFIG_H

#ifndef _DARWIN_C_SOURCE
#define _DARWIN_C_SOURCE 1
#endif
#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif

#if defined(__APPLE__)
#include <sys/param.h>
#endif

#define PACKAGE "memcached"
#define PACKAGE_NAME "memcached"
#define PACKAGE_VERSION "@MEMCACHED_VERSION@"
#define VERSION "@MEMCACHED_VERSION@"
#define HAVE_LIBEVENT_NEW 1
#define HAVE_HTONLL 1
#define NEED_ALIGN 1
#define SIZEOF_VOID_P ]=])

string(APPEND CONFIG_H_CONTENT "${CMAKE_SIZEOF_VOID_P}
")
string(APPEND CONFIG_H_CONTENT [=[#define DISABLE_UNIX_SOCKET 1
#define ENDIAN_LITTLE 1
#ifndef IOV_MAX
#define IOV_MAX 1024
#endif
#ifndef MAXPATHLEN
#define MAXPATHLEN 4096
#endif
#define HAVE_GETOPT_LONG 1
#define HAVE_INTTYPES_H 1
#define HAVE_SIGACTION 1
#define HAVE_PTHREAD_SETNAME_NP 1
#define HAVE_STDBOOL_H 1
#define HAVE_STDINT_H 1

#include <stdbool.h>
#include <stdint.h>

#if defined(_WIN32) || defined(_MSC_VER)
#include <unistd.h>
#undef pipe
#define pipe auto_win_msvc_native_pipe
#endif
]=])

if(ENABLE_EXTSTORE)
    string(APPEND CONFIG_H_CONTENT "
#define EXTSTORE 1
")
endif()

if(ENABLE_TLS)
    string(APPEND CONFIG_H_CONTENT "
#define TLS 1
")
endif()

if(ENABLE_SASL)
    string(APPEND CONFIG_H_CONTENT "
#define ENABLE_SASL 1
")
endif()

if(ENABLE_PROXY)
    string(APPEND CONFIG_H_CONTENT "
#define PROXY 1
")
endif()

string(APPEND CONFIG_H_CONTENT "
#endif /* CONFIG_H */
")
string(CONFIGURE "${CONFIG_H_CONTENT}" CONFIG_H_CONTENT @ONLY)
set(MEMCACHED_GENERATED_DIR "${CMAKE_CURRENT_BINARY_DIR}/generated")
file(MAKE_DIRECTORY "${MEMCACHED_GENERATED_DIR}")
file(WRITE "${MEMCACHED_GENERATED_DIR}/config.h" "${CONFIG_H_CONTENT}")

# Upstream daemon source list (transformed strictly out-of-tree into src_gen)
set(MEMCACHED_UPSTREAM_CORE_SOURCES
    "${MEMCACHED_SOURCE_DIR}/memcached.c"
    "${MEMCACHED_SOURCE_DIR}/hash.c"
    "${MEMCACHED_SOURCE_DIR}/jenkins_hash.c"
    "${MEMCACHED_SOURCE_DIR}/murmur3_hash.c"
    "${MEMCACHED_SOURCE_DIR}/slabs.c"
    "${MEMCACHED_SOURCE_DIR}/slabs_mover.c"
    "${MEMCACHED_SOURCE_DIR}/items.c"
    "${MEMCACHED_SOURCE_DIR}/assoc.c"
    "${MEMCACHED_SOURCE_DIR}/thread.c"
    "${MEMCACHED_SOURCE_DIR}/daemon.c"
    "${MEMCACHED_SOURCE_DIR}/stats_prefix.c"
    "${MEMCACHED_SOURCE_DIR}/util.c"
    "${MEMCACHED_SOURCE_DIR}/cache.c"
    "${MEMCACHED_SOURCE_DIR}/bipbuffer.c"
    "${MEMCACHED_SOURCE_DIR}/base64.c"
    "${MEMCACHED_SOURCE_DIR}/logger.c"
    "${MEMCACHED_SOURCE_DIR}/crawler.c"
    "${MEMCACHED_SOURCE_DIR}/itoa_ljust.c"
    "${MEMCACHED_SOURCE_DIR}/slab_automove.c"
    "${MEMCACHED_SOURCE_DIR}/authfile.c"
    "${MEMCACHED_SOURCE_DIR}/restart.c"
    "${MEMCACHED_SOURCE_DIR}/proto_parser.c"
    "${MEMCACHED_SOURCE_DIR}/proto_text.c"
    "${MEMCACHED_SOURCE_DIR}/proto_bin.c"
    "${MEMCACHED_SOURCE_DIR}/vendor/mcmc/mcmc.c"
)

if(EXISTS "${MEMCACHED_SOURCE_DIR}/time.c")
    list(APPEND MEMCACHED_UPSTREAM_CORE_SOURCES "${MEMCACHED_SOURCE_DIR}/time.c")
endif()

if(ENABLE_EXTSTORE)
    list(APPEND MEMCACHED_UPSTREAM_CORE_SOURCES
        "${MEMCACHED_SOURCE_DIR}/extstore.c"
        "${MEMCACHED_SOURCE_DIR}/crc32c.c"
        "${MEMCACHED_SOURCE_DIR}/storage.c"
        "${MEMCACHED_SOURCE_DIR}/slab_automove_extstore.c"
    )
endif()

if(ENABLE_TLS)
    list(APPEND MEMCACHED_UPSTREAM_CORE_SOURCES "${MEMCACHED_SOURCE_DIR}/tls.c")
endif()

if(ENABLE_SASL)
    list(APPEND MEMCACHED_UPSTREAM_CORE_SOURCES "${MEMCACHED_SOURCE_DIR}/sasl_defs.c")
endif()

if(ENABLE_PROXY)
    list(APPEND MEMCACHED_UPSTREAM_CORE_SOURCES
        "${MEMCACHED_SOURCE_DIR}/proto_proxy.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_config.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_inspector.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_internal.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_jump_hash.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_lua.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_luafgen.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_mutator.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_network.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_ratelim.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_request.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_result.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_ring_hash.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_tls.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_ustats.c"
        "${MEMCACHED_SOURCE_DIR}/proxy_xxhash.c"
        "${MEMCACHED_SOURCE_DIR}/md5.c"
    )
endif()

set(MEMCACHED_TRANSFORM_OUT_DIR "${CMAKE_CURRENT_BINARY_DIR}/src_gen")
set(MEMCACHED_TRANSFORM_INCLUDES
    "${MEMCACHED_GENERATED_DIR}"
    "${MEMCACHED_SOURCE_DIR}"
    "${MEMCACHED_SOURCE_DIR}/vendor/mcmc"
)

if(WIN32 OR MSVC OR CMAKE_C_COMPILER_ID MATCHES "Watcom")
    auto_win_msvc_transform_sources(
        SOURCE_ROOT "${MEMCACHED_SOURCE_DIR}"
        TRANSFORM_HEADERS
        INCLUDE_DIRS ${MEMCACHED_TRANSFORM_INCLUDES}
        OUTPUT_DIR "${MEMCACHED_TRANSFORM_OUT_DIR}"
        OUTPUT_VAR MEMCACHED_CORE_SOURCES
        SOURCES ${MEMCACHED_UPSTREAM_CORE_SOURCES}
    )
else()
    set(MEMCACHED_CORE_SOURCES ${MEMCACHED_UPSTREAM_CORE_SOURCES})
endif()

# Define memcached executable
add_executable(memcached ${MEMCACHED_CORE_SOURCES})

target_include_directories(memcached PRIVATE
    "${MEMCACHED_GENERATED_DIR}"
    "${MEMCACHED_TRANSFORM_OUT_DIR}"
    "${MEMCACHED_TRANSFORM_OUT_DIR}/vendor/mcmc"
    "${MEMCACHED_SOURCE_DIR}"
    "${MEMCACHED_SOURCE_DIR}/vendor/mcmc"
)

target_compile_definitions(memcached PRIVATE
    HAVE_CONFIG_H
    AUTO_WIN_MSVC_NO_SOCKET_MACROS
)

if(MSVC)
    target_compile_options(memcached PRIVATE
        /W4
        /WX
        /wd4018
        /wd4100
        /wd4113
        /wd4127
        /wd4133
        /wd4146
        /wd4200
        /wd4244
        /wd4245
        /wd4267
        /wd4295
        /wd4389
        /wd4456
        /wd4457
        /wd4459
        /wd4701
        /wd4702
        /wd4706
        /D_CRT_SECURE_NO_WARNINGS
        /D_CRT_NONSTDC_NO_DEPRECATE
        /FIauto-win-msvc-configure.h
    )
    if(MSVC_VERSION GREATER_EQUAL 1925)
        target_compile_options(memcached PRIVATE /Zc:preprocessor)
    endif()
else()
    include(CheckCCompilerFlag)
    check_c_compiler_flag("-Wno-unterminated-string-initialization" _HAS_WNO_UNTERM_STR)
    target_compile_options(memcached PRIVATE -Wall -Wextra -Wno-unused-parameter -Wno-sign-compare -Wno-missing-field-initializers -Werror -pthread)
    if(_HAS_WNO_UNTERM_STR)
        target_compile_options(memcached PRIVATE -Wno-unterminated-string-initialization)
    endif()
endif()

target_link_libraries(memcached PRIVATE
    auto-win-msvc
    libevent::extra
)

if(WIN32 OR MSVC)
    target_link_libraries(memcached PRIVATE
        ws2_32
        dbghelp
        advapi32
        userenv
        ole32
        psapi
        bcrypt
    )
    if(EXISTS "${libevent_BINARY_DIR}/bin")
        add_custom_command(TARGET memcached POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_directory
                "${libevent_BINARY_DIR}/bin"
                "${CMAKE_CURRENT_BINARY_DIR}"
        )
    endif()
endif()

if(CMAKE_CROSSCOMPILING_EMULATOR)
    set_target_properties(memcached PROPERTIES CROSSCOMPILING_EMULATOR "${CMAKE_CROSSCOMPILING_EMULATOR}")
elseif(MSVC AND NOT WIN32)
    set_target_properties(memcached PROPERTIES CROSSCOMPILING_EMULATOR "wine")
endif()

# Test and helper targets
if(BUILD_TESTING)
    enable_testing()

    # Target: sizes (transformed strictly out-of-tree on Windows/MSVC)
    if(WIN32 OR MSVC OR CMAKE_C_COMPILER_ID MATCHES "Watcom")
        auto_win_msvc_transform_sources(
            SOURCE_ROOT "${MEMCACHED_SOURCE_DIR}"
            INCLUDE_DIRS ${MEMCACHED_TRANSFORM_INCLUDES}
            OUTPUT_DIR "${MEMCACHED_TRANSFORM_OUT_DIR}"
            OUTPUT_VAR SIZES_SOURCES
            SOURCES "${MEMCACHED_SOURCE_DIR}/sizes.c"
        )
    else()
        set(SIZES_SOURCES "${MEMCACHED_SOURCE_DIR}/sizes.c")
    endif()
    add_executable(sizes ${SIZES_SOURCES})
    target_include_directories(sizes PRIVATE
        "${MEMCACHED_GENERATED_DIR}"
        "${MEMCACHED_TRANSFORM_OUT_DIR}"
        "${MEMCACHED_TRANSFORM_OUT_DIR}/vendor/mcmc"
        "${MEMCACHED_SOURCE_DIR}"
        "${MEMCACHED_SOURCE_DIR}/vendor/mcmc"
    )
    target_compile_definitions(sizes PRIVATE HAVE_CONFIG_H)
    if(MSVC)
        target_compile_options(sizes PRIVATE /W4 /WX /wd4018 /wd4100 /wd4127 /wd4133 /wd4200 /wd4244 /wd4245 /wd4267 /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_DEPRECATE /FIauto-win-msvc-configure.h)
        if(MSVC_VERSION GREATER_EQUAL 1925)
            target_compile_options(sizes PRIVATE /Zc:preprocessor)
        endif()
    else()
        target_compile_options(sizes PRIVATE -Wall -Wextra -Wno-unused-parameter -Werror)
    endif()
    target_link_libraries(sizes PRIVATE auto-win-msvc libevent::extra)
    if(WIN32 OR MSVC)
        target_link_libraries(sizes PRIVATE ws2_32 dbghelp advapi32 userenv ole32 psapi bcrypt)
    endif()
    if(CMAKE_CROSSCOMPILING_EMULATOR)
        set_target_properties(sizes PROPERTIES CROSSCOMPILING_EMULATOR "${CMAKE_CROSSCOMPILING_EMULATOR}")
    elseif(MSVC AND NOT WIN32)
        set_target_properties(sizes PROPERTIES CROSSCOMPILING_EMULATOR "wine")
    endif()
    add_test(NAME sizes COMMAND sizes)
    set_tests_properties(sizes PROPERTIES
        ENVIRONMENT "WINEDEBUG=-all;MVK_CONFIG_LOG_LEVEL=0"
    )

    # Optional Target: testapp (legacy fork/exec-based runner, superseded by c_test_runner)
    option(BUILD_TESTAPP "Build legacy testapp" OFF)
    if(BUILD_TESTAPP)
        set(_TESTAPP_UPSTREAM_SOURCES
            "${MEMCACHED_SOURCE_DIR}/testapp.c"
            "${MEMCACHED_SOURCE_DIR}/util.c"
            "${MEMCACHED_SOURCE_DIR}/stats_prefix.c"
            "${MEMCACHED_SOURCE_DIR}/jenkins_hash.c"
            "${MEMCACHED_SOURCE_DIR}/murmur3_hash.c"
            "${MEMCACHED_SOURCE_DIR}/cache.c"
            "${MEMCACHED_SOURCE_DIR}/crc32c.c"
        )
        if(WIN32 OR MSVC OR CMAKE_C_COMPILER_ID MATCHES "Watcom")
            auto_win_msvc_transform_sources(
                SOURCE_ROOT "${MEMCACHED_SOURCE_DIR}"
                INCLUDE_DIRS ${MEMCACHED_TRANSFORM_INCLUDES}
                OUTPUT_DIR "${MEMCACHED_TRANSFORM_OUT_DIR}"
                OUTPUT_VAR TESTAPP_SOURCES
                SOURCES ${_TESTAPP_UPSTREAM_SOURCES}
            )
        else()
            set(TESTAPP_SOURCES ${_TESTAPP_UPSTREAM_SOURCES})
        endif()
        add_executable(testapp EXCLUDE_FROM_ALL ${TESTAPP_SOURCES})
        target_include_directories(testapp PRIVATE
            "${MEMCACHED_GENERATED_DIR}"
            "${MEMCACHED_TRANSFORM_OUT_DIR}"
            "${MEMCACHED_TRANSFORM_OUT_DIR}/vendor/mcmc"
            "${MEMCACHED_SOURCE_DIR}"
            "${MEMCACHED_SOURCE_DIR}/vendor/mcmc"
        )
        target_compile_definitions(testapp PRIVATE HAVE_CONFIG_H)
        if(MSVC)
            target_compile_options(testapp PRIVATE /W3 /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_DEPRECATE /FIauto-win-msvc-configure.h /UNDEBUG)
        else()
            target_compile_options(testapp PRIVATE -UNDEBUG)
        endif()
        target_link_libraries(testapp PRIVATE auto-win-msvc libevent::extra)
        if(WIN32 OR MSVC)
            target_link_libraries(testapp PRIVATE ws2_32 dbghelp advapi32 userenv ole32 psapi bcrypt)
        endif()
        if(CMAKE_CROSSCOMPILING_EMULATOR)
            set_target_properties(testapp PROPERTIES CROSSCOMPILING_EMULATOR "${CMAKE_CROSSCOMPILING_EMULATOR}")
        elseif(MSVC AND NOT WIN32)
            set_target_properties(testapp PROPERTIES CROSSCOMPILING_EMULATOR "wine")
        endif()
        add_test(NAME testapp COMMAND testapp)
        set_tests_properties(testapp PROPERTIES
            ENVIRONMENT "WINEDEBUG=-all;MVK_CONFIG_LOG_LEVEL=0"
        )
    endif()

    # Optional Target: timedrun
    option(BUILD_TIMEDRUN "Build legacy timedrun" OFF)
    if(BUILD_TIMEDRUN)
        if(WIN32 OR MSVC OR CMAKE_C_COMPILER_ID MATCHES "Watcom")
            auto_win_msvc_transform_sources(
                SOURCE_ROOT "${MEMCACHED_SOURCE_DIR}"
                INCLUDE_DIRS ${MEMCACHED_TRANSFORM_INCLUDES}
                OUTPUT_DIR "${MEMCACHED_TRANSFORM_OUT_DIR}"
                OUTPUT_VAR TIMEDRUN_SOURCES
                SOURCES "${MEMCACHED_SOURCE_DIR}/timedrun.c"
            )
        else()
            set(TIMEDRUN_SOURCES "${MEMCACHED_SOURCE_DIR}/timedrun.c")
        endif()
        add_executable(timedrun EXCLUDE_FROM_ALL ${TIMEDRUN_SOURCES})
        target_include_directories(timedrun PRIVATE
            "${MEMCACHED_GENERATED_DIR}"
            "${MEMCACHED_TRANSFORM_OUT_DIR}"
            "${MEMCACHED_SOURCE_DIR}"
        )
        target_compile_definitions(timedrun PRIVATE HAVE_CONFIG_H)
        if(MSVC)
            target_compile_options(timedrun PRIVATE /W3 /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_DEPRECATE /FIauto-win-msvc-configure.h)
        endif()
        target_link_libraries(timedrun PRIVATE auto-win-msvc libevent::extra)
        if(WIN32 OR MSVC)
            target_link_libraries(timedrun PRIVATE ws2_32 dbghelp advapi32 userenv ole32 psapi bcrypt)
        endif()
        if(CMAKE_CROSSCOMPILING_EMULATOR)
            set_target_properties(timedrun PROPERTIES CROSSCOMPILING_EMULATOR "${CMAKE_CROSSCOMPILING_EMULATOR}")
        elseif(MSVC AND NOT WIN32)
            set_target_properties(timedrun PROPERTIES CROSSCOMPILING_EMULATOR "wine")
        endif()
    endif()

    # Cross-platform C89 Test Suite integrated into CTest
    set(C_TEST_SOURCES
        tests/c_harness.c
        tests/c_test_runner.c
        tests/test_startup.c
        tests/test_basic.c
        tests/test_getset.c
        tests/test_flags.c
        tests/test_cas.c
        tests/test_touch.c
        tests/test_incrdecr.c
        tests/test_expirations.c
        tests/test_flush_all.c
        tests/test_stats.c
        tests/test_bogus.c
        tests/test_quit.c
        tests/test_multiversioning.c
        tests/test_binary.c
        tests/test_limits.c
        tests/test_metaget.c
        tests/test_dyn_maxbytes.c
        tests/test_slabs.c
    )
    add_executable(c_test_runner ${C_TEST_SOURCES})
    target_include_directories(c_test_runner PRIVATE
        "${MEMCACHED_GENERATED_DIR}"
        "${CMAKE_CURRENT_SOURCE_DIR}"
        "${CMAKE_CURRENT_SOURCE_DIR}/tests"
    )
    target_compile_definitions(c_test_runner PRIVATE HAVE_CONFIG_H AUTO_WIN_MSVC_NO_SOCKET_MACROS)
    if(MSVC)
        target_compile_options(c_test_runner PRIVATE /W4 /WX /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_DEPRECATE /D_WINSOCK_DEPRECATED_NO_WARNINGS)
    else()
        target_compile_options(c_test_runner PRIVATE -Wall -Wextra -Werror)
    endif()
    if(WIN32 OR MSVC)
        target_link_libraries(c_test_runner PRIVATE ws2_32 advapi32 userenv ole32 psapi bcrypt)
    endif()
    if(CMAKE_CROSSCOMPILING_EMULATOR)
        set_target_properties(c_test_runner PROPERTIES CROSSCOMPILING_EMULATOR "${CMAKE_CROSSCOMPILING_EMULATOR}")
    elseif(MSVC AND NOT WIN32)
        set_target_properties(c_test_runner PROPERTIES CROSSCOMPILING_EMULATOR "wine")
    endif()

    set(C_TEST_ENV
        "MEMCACHED_BIN=$<TARGET_FILE:memcached>"
    )
    if(CMAKE_CROSSCOMPILING_EMULATOR)
        list(APPEND C_TEST_ENV "MEMCACHED_EMULATOR=${CMAKE_CROSSCOMPILING_EMULATOR}")
    elseif(MSVC AND NOT WIN32)
        list(APPEND C_TEST_ENV "MEMCACHED_EMULATOR=wine")
    endif()
    list(APPEND C_TEST_ENV "WINEDEBUG=-all" "MVK_CONFIG_LOG_LEVEL=0")

    set(C_TEST_MODULES
        test_startup
        test_basic
        test_getset
        test_flags
        test_cas
        test_touch
        test_incrdecr
        test_expirations
        test_flush_all
        test_stats
        test_bogus
        test_quit
        test_multiversioning
        test_binary
        test_limits
        test_metaget
        test_dyn_maxbytes
        test_slabs
    )

    foreach(MODULE ${C_TEST_MODULES})
        add_test(
            NAME "c_${MODULE}"
            COMMAND c_test_runner "${MODULE}"
        )
        set_tests_properties("c_${MODULE}" PROPERTIES
            ENVIRONMENT "${C_TEST_ENV}"
            WORKING_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}"
        )
    endforeach()

    add_test(
        NAME "c_all"
        COMMAND c_test_runner "all"
    )
    set_tests_properties("c_all" PROPERTIES
        ENVIRONMENT "${C_TEST_ENV}"
        WORKING_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}"
    )

    # Upstream immutability verification CTest
    find_package(Git REQUIRED)
    set(_IMMUTABILITY_SCRIPT "${MEMCACHED_GENERATED_DIR}/check_upstream_immutability.cmake")
    file(WRITE "${_IMMUTABILITY_SCRIPT}"
"unset(ENV{GIT_DIR})
unset(ENV{GIT_WORK_TREE})
unset(ENV{GIT_INDEX_FILE})
unset(ENV{GIT_CONFIG_COUNT})
if(NOT EXISTS \"${MEMCACHED_SOURCE_DIR}/.git\")
    message(FATAL_ERROR \"Upstream MEMCACHED_SOURCE_DIR (${MEMCACHED_SOURCE_DIR}) is not a git repository.\")
endif()
execute_process(
    COMMAND \"${GIT_EXECUTABLE}\" -C \"${MEMCACHED_SOURCE_DIR}\" status --porcelain
    RESULT_VARIABLE _git_rc
    OUTPUT_VARIABLE _git_out
    ERROR_VARIABLE _git_err
)
if(NOT _git_rc EQUAL 0)
    message(FATAL_ERROR \"git status failed (\${_git_rc}): \${_git_err}\")
endif()
string(STRIP \"\${_git_out}\" _git_out_stripped)
if(NOT \"\${_git_out_stripped}\" STREQUAL \"\")
    message(FATAL_ERROR \"Upstream MEMCACHED_SOURCE_DIR has tracked or untracked modifications:\\n\${_git_out}\")
endif()
message(STATUS \"Upstream MEMCACHED_SOURCE_DIR (${MEMCACHED_SOURCE_DIR}) is 100% unmodified.\")
")
    add_test(
        NAME test_upstream_immutability
        COMMAND "${CMAKE_COMMAND}" -P "${_IMMUTABILITY_SCRIPT}"
    )

    # Cross-platform Python Test Suite integrated into CTest
    find_package(Python3 COMPONENTS Interpreter QUIET)
    if(Python3_FOUND)
        set(TEST_MODULES
            test_startup
            test_basic
            test_getset
            test_flags
            test_cas
            test_touch
            test_incrdecr
            test_expirations
            test_flush_all
            test_stats
            test_bogus
            test_quit
            test_multiversioning
            test_binary
            test_limits
            test_metaget
            test_dyn_maxbytes
            test_slabs
        )

        set(PY_TEST_ENV
            "MEMCACHED_BIN=$<TARGET_FILE:memcached>"
        )
        if(CMAKE_CROSSCOMPILING_EMULATOR)
            list(APPEND PY_TEST_ENV "MEMCACHED_EMULATOR=${CMAKE_CROSSCOMPILING_EMULATOR}")
        elseif(MSVC AND NOT WIN32)
            list(APPEND PY_TEST_ENV "MEMCACHED_EMULATOR=wine")
        endif()
        list(APPEND PY_TEST_ENV "WINEDEBUG=-all" "MVK_CONFIG_LOG_LEVEL=0")

        foreach(MODULE ${TEST_MODULES})
            add_test(
                NAME "py_${MODULE}"
                COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/${MODULE}.py"
            )
            set_tests_properties("py_${MODULE}" PROPERTIES
                ENVIRONMENT "${PY_TEST_ENV}"
                WORKING_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}"
            )
        endforeach()

        add_test(
            NAME "py_all"
            COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/run_tests.py"
        )
        set_tests_properties("py_all" PROPERTIES
            ENVIRONMENT "${PY_TEST_ENV}"
            WORKING_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}"
        )
    endif()
endif()

# ==============================================================================
# Installation & CPack Packaging
# ==============================================================================
install(TARGETS memcached
    RUNTIME DESTINATION bin
    COMPONENT memcached
)

if(WIN32)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/memcached-service.exe")
        install(PROGRAMS "${CMAKE_CURRENT_SOURCE_DIR}/memcached-service.exe" DESTINATION bin COMPONENT memcached)
    elseif(EXISTS "${CMAKE_BINARY_DIR}/memcached-service.exe")
        install(PROGRAMS "${CMAKE_BINARY_DIR}/memcached-service.exe" DESTINATION bin COMPONENT memcached)
    endif()
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/memcached-service.xml")
        install(FILES "${CMAKE_CURRENT_SOURCE_DIR}/memcached-service.xml" DESTINATION bin COMPONENT memcached)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/packaging/memcached-service.xml")
        install(FILES "${CMAKE_CURRENT_SOURCE_DIR}/packaging/memcached-service.xml" DESTINATION bin COMPONENT memcached)
    endif()
endif()

if(EXISTS "${MEMCACHED_SOURCE_DIR}/COPYING")
    install(FILES "${MEMCACHED_SOURCE_DIR}/COPYING" DESTINATION . COMPONENT memcached RENAME "COPYING.txt")
endif()
if(EXISTS "${MEMCACHED_SOURCE_DIR}/README.md")
    install(FILES "${MEMCACHED_SOURCE_DIR}/README.md" DESTINATION . COMPONENT memcached)
endif()

set(CPACK_PACKAGE_NAME "Memcached")
set(CPACK_PACKAGE_VENDOR "Memcached")
set(CPACK_PACKAGE_DESCRIPTION_SUMMARY "High-performance, distributed memory object caching system.")
set(CPACK_PACKAGE_HOMEPAGE_URL "https://memcached.org")
set(CPACK_PACKAGE_CONTACT "Samuel Marks <807580+SamuelMarks@users.noreply.github.com>")
set(CPACK_RESOURCE_FILE_LICENSE "${MEMCACHED_SOURCE_DIR}/COPYING")
set(CPACK_PACKAGE_VERSION "${MEMCACHED_VERSION}")
set(CPACK_PACKAGE_VERSION_MAJOR "${PROJECT_VERSION_MAJOR}")
set(CPACK_PACKAGE_VERSION_MINOR "${PROJECT_VERSION_MINOR}")
set(CPACK_PACKAGE_VERSION_PATCH "${PROJECT_VERSION_PATCH}")
set(CPACK_PACKAGE_INSTALL_DIRECTORY "Memcached")
set(CPACK_PACKAGE_FILE_NAME "Memcached-${MEMCACHED_VERSION}-win64")

if(WIN32)
    set(CPACK_GENERATOR "ZIP;WIX;NSIS")

    # WiX generator settings
    set(CPACK_WIX_UPGRADE_GUID "D62E10B3-5A38-4FBE-8628-9844F4BC8E01")
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/packaging/wix_patch.xml")
        set(CPACK_WIX_PATCH_FILE "${CMAKE_CURRENT_SOURCE_DIR}/packaging/wix_patch.xml")
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/wix_patch.xml")
        set(CPACK_WIX_PATCH_FILE "${CMAKE_CURRENT_SOURCE_DIR}/wix_patch.xml")
    endif()

    # NSIS generator settings
    set(CPACK_NSIS_DISPLAY_NAME "Memcached ${PROJECT_VERSION}")
    set(CPACK_NSIS_PACKAGE_NAME "Memcached")
    set(CPACK_NSIS_EXTRA_INSTALL_COMMANDS "ExecWait \\\"$INSTDIR\\\\bin\\\\memcached-service.exe install\\\"\\nExecWait \\\"$INSTDIR\\\\bin\\\\memcached-service.exe start\\\"")
    set(CPACK_NSIS_EXTRA_UNINSTALL_COMMANDS "ExecWait \\\"$INSTDIR\\\\bin\\\\memcached-service.exe stop\\\"\\nExecWait \\\"$INSTDIR\\\\bin\\\\memcached-service.exe uninstall\\\"")
else()
    set(CPACK_GENERATOR "TGZ;ZIP")
endif()

include(CPack)
