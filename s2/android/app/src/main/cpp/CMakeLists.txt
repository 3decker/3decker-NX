# The launcher's native side, one pair per game the APK runs (NX_GAMES, from Gradle's nxGames): libnxhost_<title ID>.so from android/host (the host, with that game's
# profile compiled in) and libnxlaunch_<title ID>.so, the JNI shim that starts it (nxlaunch.c), linked to that host. The game's process loads only its own pair (Native.load).
# The additional generic pair runs profiles prepared from imported dumps.
# All are linked for 16 KB pages (Android 15+ devices may use them; NDK 28 does this by default, the flag keeps it explicit)
cmake_minimum_required(VERSION 3.22)
project(nxlaunch C)
# 3DECKER-NX: NX_GAMES names only the games that keep a host of their own (build.gradle nxNamedHosts); NX_SHARED_HOST=ON lets it be empty: every other game runs on
# the generic pair with its profile's data (dm/host/game_rt.h)
if(NOT NX_GAMES AND NOT NX_SHARED_HOST)
  message(FATAL_ERROR "NX_GAMES is not set: -DNX_GAMES=<title ID>,… (build.gradle passes nxGames)")
endif()
set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384")
add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../../../host ${CMAKE_CURRENT_BINARY_DIR}/host)
# Source paths in nxlaunch (__FILE__, debug info) relative to the repository, not the build machine's folders; android/host sets the same for the hosts
get_filename_component(NX_REPO_ROOT ${CMAKE_CURRENT_SOURCE_DIR}/../../../../.. ABSOLUTE)
add_compile_options(-ffile-prefix-map=${NX_REPO_ROOT}/=)
string(REPLACE "," ";" games "${NX_GAMES}")
foreach(g generic ${games})
  add_library(nxlaunch_${g} SHARED nxlaunch.c companion_jni.c)
  target_include_directories(nxlaunch_${g} PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../../../../../dm/host/android ${CMAKE_CURRENT_SOURCE_DIR}/../../../../../dm/gfx/vk_android)   # the host's launcher interface
  target_compile_options(nxlaunch_${g} PRIVATE -O2 -g -Wall -Wextra -Wno-unused-parameter)
  target_link_options(nxlaunch_${g} PRIVATE -Wl,--no-undefined)
  target_link_libraries(nxlaunch_${g} PRIVATE nxhost_${g} android log)
endforeach()

# Independent of game profiles so the launcher can test the installed drivers.
add_library(nxaccelerator SHARED npu_device.c)
target_include_directories(nxaccelerator PRIVATE ${NX_REPO_ROOT}/dm/host/android)
target_compile_options(nxaccelerator PRIVATE -Wall -Wextra)
target_link_libraries(nxaccelerator PRIVATE neuralnetworks dl)

add_library(nximport_zstd SHARED nsp_zstd.c)
target_include_directories(nximport_zstd PRIVATE ${NX_REPO_ROOT}/dm/third_party/zstd-zbic/lib)
target_link_libraries(nximport_zstd PRIVATE zstddec)

# 3DECKER-NX: inside 3decker-NX's APK these libraries sit beside 3decker-NX's own of the same names (its Switch 1 engine), so they are built with _s2 names;
# their loaders were renamed with them (vka_driver.c, libadrenotools' driver.cpp and hook_impl.cpp, the s2 Java's DM_OODLE_OOZ_LIB)
foreach(t nxadreno hook_impl main_hook unoodle)
  if(TARGET ${t})
    set_target_properties(${t} PROPERTIES OUTPUT_NAME ${t}_s2)
  endif()
endforeach()
