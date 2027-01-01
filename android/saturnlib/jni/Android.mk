# 3DECKER-NX: YabaSanshiro's libretro core for arm64-v8a (android/saturnlib/README.md), from the source list of its checkout's own Makefile.common with the switches of
# upstream's jni/Android.mk. Run by build_saturn.ps1:
# ndk-build NDK_PROJECT_PATH=<out> APP_BUILD_SCRIPT=<this file> SATURN_SRC=<the checkout>
ifeq ($(SATURN_SRC),)
  $(error SATURN_SRC (the checkout) is not set)
endif
# the sources are named by their full paths: a LOCAL_PATH of its own would be put before them
LOCAL_PATH := $(call my-dir)
CORE_DIR := $(SATURN_SRC)/yabause/src/libretro

HAVE_MUSASHI := 1
DYNAREC_DEVMIYAX := 1
USE_AARCH64_DRC := 1
ARCH_IS_LINUX := 1
HAVE_SYS_PARAM_H := 1
FORCE_GLEW := 0
FORCE_GLES := 1
USE_RTHREADS := 1
FASTMATH := 1
FLAGS :=
include $(CORE_DIR)/Makefile.common

include $(CLEAR_VARS)
LOCAL_MODULE         := yabasanshiro_libretro_android
LOCAL_SHORT_COMMANDS := true
LOCAL_SRC_FILES      := $(SOURCES_CXX) $(SOURCES_C) $(SOURCES_S)
LOCAL_C_INCLUDES     := $(INCLUDE_DIRS)
LOCAL_CFLAGS         := -O2 -DNDEBUG -std=gnu11 $(FLAGS) -DANDROID -DAARCH64 -w
LOCAL_CPPFLAGS       := -std=gnu++11
LOCAL_LDFLAGS        := -Wl,-version-script=$(CORE_DIR)/link.T -Wl,-z,max-page-size=16384
LOCAL_LDLIBS         := -lGLESv3
LOCAL_CPP_FEATURES   := exceptions rtti
include $(BUILD_SHARED_LIBRARY)
