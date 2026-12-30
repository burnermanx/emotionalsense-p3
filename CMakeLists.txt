# emotionalsense -- DJMAX Portable 3 (ULKS46236), statically recompiled.
#
# Builds the psprecomp toolkit (allegrexrecomp, which the launcher's pipeline
# needs) and, once the generated C exists, the native game executable.
#
# The generated C is never committed: the launcher (or scripts/build.sh)
# produces it from your own decrypted EBOOT into ${EMOTIONALSENSE_GEN_DIR}.

cmake_minimum_required(VERSION 3.16)
project(emotionalsense VERSION 0.6.0 LANGUAGES C)

# The version is written in project() above and nowhere else. Everything else
# reads what cmake/version.cmake produces: --version, the first log line, the
# window title and the package names. It runs again on every build and only
# rewrites the header when the strings change, so a commit or a tag cannot
# leave a stale version in the binary.
set(EMOTIONALSENSE_VERSION_H "${CMAKE_CURRENT_BINARY_DIR}/generated/version.h")
set(_version_cmd ${CMAKE_COMMAND}
    "-DSRC=${CMAKE_CURRENT_SOURCE_DIR}"
    "-DOUT=${EMOTIONALSENSE_VERSION_H}"
    "-DVERSION=${PROJECT_VERSION}"
    "-DSUFFIX=${EMOTIONALSENSE_VERSION_SUFFIX}"
    -P "${CMAKE_CURRENT_SOURCE_DIR}/cmake/version.cmake")
execute_process(COMMAND ${_version_cmd})
add_custom_target(version_header ALL COMMAND ${_version_cmd}
    BYPRODUCTS "${EMOTIONALSENSE_VERSION_H}"
    COMMENT "version ${PROJECT_VERSION}")

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "" FORCE)
endif()

set(PSPRECOMP_DIR "${CMAKE_CURRENT_SOURCE_DIR}/psprecomp" CACHE PATH "psprecomp source tree")
if(NOT EXISTS ${PSPRECOMP_DIR}/CMakeLists.txt)
    message(FATAL_ERROR
        "psprecomp not found at ${PSPRECOMP_DIR}. Run: git submodule update --init --recursive")
endif()

# DJMAX runs several game threads (audio, streaming, main loop) that wait on
# each other; it needs the real cooperative scheduler.
set(PSPRECOMP_REAL_THREADS ON CACHE BOOL "DJMAX needs real guest threads" FORCE)
set(PSPRECOMP_VULKAN ON CACHE BOOL "Vulkan renderer" FORCE)
if((UNIX AND NOT APPLE) OR WIN32 OR ANDROID)
    set(PSPRECOMP_SDL2 ON CACHE BOOL "SDL2 window on Linux, Windows and Android" FORCE)
endif()
# Round 66: on Linux the game is a library loaded by the shell (shell/main.c), so the runtime inside it is position independent.
if(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND NOT ANDROID)
    set(_es_shell_default ON)
else()
    set(_es_shell_default OFF)
endif()
option(ES_SHELL_LIB "Build the game as a library for the single-window shell (Linux; OFF builds the plain executable)" ${_es_shell_default})
if(ES_SHELL_LIB)
    set(CMAKE_POSITION_INDEPENDENT_CODE ON)
endif()
add_subdirectory(${PSPRECOMP_DIR} psprecomp)

add_executable(es_prxreloc tools/es_prxreloc.c)

# psprecomp only registers its tests when it is the top-level project, so the
# rasterizer and recompiler tests are exposed here as well. A cross build
# cannot run them and does not build allegrex_core.
if(NOT CMAKE_CROSSCOMPILING)
    enable_testing()
    add_executable(test_raster ${PSPRECOMP_DIR}/tests/test_raster.c)
    target_link_libraries(test_raster PRIVATE psprecomp)
    add_test(NAME raster COMMAND test_raster)

    add_executable(test_calib ${CMAKE_CURRENT_SOURCE_DIR}/game/tests/test_calib.c ${CMAKE_CURRENT_SOURCE_DIR}/game/calib_song.c)
    target_link_libraries(test_calib PRIVATE m)
    add_test(NAME calib COMMAND test_calib)
    add_executable(test_sdbin ${CMAKE_CURRENT_SOURCE_DIR}/game/tests/test_sdbin.c ${CMAKE_CURRENT_SOURCE_DIR}/game/sdbin.c)
    add_test(NAME sdbin COMMAND test_sdbin)

    add_executable(test_hfps ${PSPRECOMP_DIR}/tests/test_hfps.c)
    target_link_libraries(test_hfps PRIVATE psprecomp m)
    add_test(NAME hfps COMMAND test_hfps)

    add_executable(test_tex_upscale ${PSPRECOMP_DIR}/tests/test_tex_upscale.c)
    target_link_libraries(test_tex_upscale PRIVATE psprecomp m)
    add_test(NAME tex_upscale COMMAND test_tex_upscale)
    add_executable(test_tex_compress ${PSPRECOMP_DIR}/tests/test_tex_compress.c)
    target_link_libraries(test_tex_compress PRIVATE psprecomp m)
    add_executable(test_vrr_probe ${PSPRECOMP_DIR}/tests/test_vrr_probe.c)
    add_test(NAME vrr_probe COMMAND test_vrr_probe)
    add_test(NAME tex_compress COMMAND test_tex_compress)

    if(PSPRECOMP_SDL2)
        add_executable(test_keymap ${PSPRECOMP_DIR}/tests/test_keymap.c)
        target_link_libraries(test_keymap PRIVATE psprecomp)
        add_test(NAME keymap COMMAND test_keymap)
    endif()

    add_executable(test_emit ${PSPRECOMP_DIR}/tests/test_emit.c)
    target_link_libraries(test_emit PRIVATE allegrex_core)
    add_test(NAME emit COMMAND test_emit)

    add_executable(test_crash_scrub game/tests/test_crash_scrub.c)
    add_test(NAME crash_scrub COMMAND test_crash_scrub)

    find_package(Python3 COMPONENTS Interpreter)
    if(Python3_Interpreter_FOUND)
        add_test(NAME prxreloc
                 COMMAND ${Python3_EXECUTABLE} "${CMAKE_CURRENT_SOURCE_DIR}/tools/test_prxreloc.py"
                         $<TARGET_FILE:es_prxreloc>)
    endif()

    add_executable(test_atrac_skip game/tests/test_atrac_skip.c)
    add_test(NAME atrac_skip COMMAND test_atrac_skip)

    add_executable(test_keysounds game/tests/test_keysounds.c)
    add_test(NAME keysounds COMMAND test_keysounds)

    add_executable(test_button_style game/tests/test_button_style.c)
    add_test(NAME button_style COMMAND test_button_style)

    add_executable(test_avc_csc game/tests/test_avc_csc.c game/avc_csc.c)
    add_test(NAME avc_csc COMMAND test_avc_csc)
endif()

add_subdirectory(game)
