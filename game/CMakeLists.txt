# The native game. One executable, built from host.c plus the C that
# allegrexrecomp generated from the decrypted EBOOT.BIN (module "DJMAX").

set(EMOTIONALSENSE_GEN_DIR "${PROJECT_BINARY_DIR}/gen" CACHE PATH
    "Where the pipeline writes the generated C (djmax_*.c)")

# CONFIGURE_DEPENDS: generating the C later makes the next build pick it up.
file(GLOB gen_srcs CONFIGURE_DEPENDS "${EMOTIONALSENSE_GEN_DIR}/djmax_*.c")
if(NOT gen_srcs)
    message(STATUS "emotionalsense: no generated C in ${EMOTIONALSENSE_GEN_DIR} yet -- "
                   "only the toolkit will be built. Run the launcher first.")
    return()
endif()

# ATRAC3/ATRAC3+ (music, previews) and PSMF audio are decoded with libavcodec.
if(ANDROID)
    if(NOT FFMPEG_INCLUDE_DIRS OR NOT FFMPEG_LIBRARIES)
        message(FATAL_ERROR "On Android, FFMPEG_INCLUDE_DIRS and FFMPEG_LIBRARIES must be set")
    endif()
else()
    find_package(PkgConfig REQUIRED)
    pkg_check_modules(FFMPEG REQUIRED IMPORTED_TARGET libavcodec libavutil)
endif()

set(_game_srcs host.c crash.c app_icon.c update_overlay.c exit_dialog.c exit_text.c opt_text.c opt_json.c hle_djmax.c guest_patches.c buttons.c score.c speed.c hfps.c speed_glyphs.c at3_dec.c avc_dec.c avc_csc.c ${gen_srcs})
if(ANDROID)
    add_library(emotionalsense SHARED ${_game_srcs})
    set_target_properties(emotionalsense PROPERTIES OUTPUT_NAME "emotionalsense_game")
else()
    add_executable(emotionalsense ${_game_srcs})
    # The file (and so the process) is called EmotionalSense-P3-game: other ports will
    # live in separate projects, so the name must say which game it is.
    set_target_properties(emotionalsense PROPERTIES OUTPUT_NAME "EmotionalSense-P3-game")
endif()
add_dependencies(emotionalsense version_header)
target_include_directories(emotionalsense PRIVATE ${EMOTIONALSENSE_GEN_DIR}
                                                ${PROJECT_BINARY_DIR}/generated)
if(ANDROID)
    target_include_directories(emotionalsense PRIVATE ${FFMPEG_INCLUDE_DIRS})
    target_link_libraries(emotionalsense PRIVATE psprecomp ${FFMPEG_LIBRARIES})
else()
    target_link_libraries(emotionalsense PRIVATE psprecomp PkgConfig::FFMPEG)
endif()
if(MSVC)
    target_compile_options(emotionalsense PRIVATE /W1)
else()
    # The generated corpus is machine-written; its warnings are noise here.
    set_source_files_properties(${gen_srcs} PROPERTIES COMPILE_OPTIONS "-w")
endif()
# The edition: every guest address the host uses is in editions/<ES_EDITION>.h (the wraps below come from its ES_FN_ lines).
set(ES_EDITION "kr100" CACHE STRING "Which edition of the game the host is built for (game/editions/<key>.h)")
set(_es_table "${CMAKE_CURRENT_SOURCE_DIR}/editions/${ES_EDITION}.h")
if(NOT EXISTS "${_es_table}")
    message(FATAL_ERROR "ES_EDITION=${ES_EDITION}: no table ${_es_table}")
endif()
file(STRINGS "${_es_table}" _es_fn_lines REGEX "^#define ES_FN_[A-Z0-9_]+[ \t]+[0-9A-Fa-f]+")
set(_es_wraps "")
foreach(_l IN LISTS _es_fn_lines)
    string(REGEX REPLACE "^#define ES_FN_[A-Z0-9_]+[ \t]+([0-9A-Fa-f]+).*" "-Wl,--wrap=psp_func_\\1" _w "${_l}")
    list(APPEND _es_wraps "${_w}")
endforeach()
if(NOT _es_wraps)
    message(FATAL_ERROR "ES_EDITION=${ES_EDITION}: the table has no ES_FN_ entries yet (edition not supported)")
endif()
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_es_table}")
target_compile_definitions(emotionalsense PRIVATE "ES_EDITION_HEADER=\"editions/${ES_EDITION}.h\"")
target_include_directories(emotionalsense PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})

# guest_patches.c replaces a recompiled function; the only caller is in another
# translation unit, so the linker can redirect it and build/gen stays pristine.
if(NOT MSVC)
    target_link_options(emotionalsense PRIVATE ${_es_wraps}
        -Wl,--build-id=sha1)
endif()
if(ANDROID)
    install(TARGETS emotionalsense LIBRARY DESTINATION lib)
else()
    install(TARGETS emotionalsense RUNTIME DESTINATION bin)
endif()

# Bring-up aid: function trace on dispatch misses (slower).
option(EMOTIONALSENSE_TRACE "Build the generated code with PSPRECOMP_TRACE" OFF)
if(EMOTIONALSENSE_TRACE)
    target_compile_definitions(emotionalsense PRIVATE PSPRECOMP_TRACE=1)
endif()
