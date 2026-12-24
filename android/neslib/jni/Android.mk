# 3DECKER-NX: the NES and Super Nintendo libretro cores for arm64-v8a (android/neslib/README.md): Nestopia (libretro/nestopia) and Supafaust (libretro/supafaust).
# Each takes the upstream source list from its checkout's own Makefile.common, as upstream's jni/Android.mk does. Run by build_nes.ps1:
# ndk-build NDK_PROJECT_PATH=<out> APP_BUILD_SCRIPT=<this file> NES_SRC=<folder with nestopia/ and supafaust/>
ifeq ($(NES_SRC),)
  $(error NES_SRC (the folder with the nestopia and supafaust checkouts) is not set)
endif
# the sources are named by their full paths: a LOCAL_PATH of its own would be put before them
LOCAL_PATH := $(call my-dir)

# ---- NES: Nestopia ----
CORE_DIR    := $(NES_SRC)/nestopia
SOURCES_C   :=
SOURCES_CXX :=
include $(CORE_DIR)/libretro/Makefile.common
include $(CLEAR_VARS)
LOCAL_MODULE         := nestopia_libretro_android
LOCAL_SHORT_COMMANDS := true
LOCAL_SRC_FILES      := $(SOURCES_CXX) $(SOURCES_C)
LOCAL_CFLAGS         := -O2 -DNDEBUG -DANDROID -D__LIBRETRO__ $(INCFLAGS) -DGIT_VERSION=\"\ $(NESTOPIA_REV)\"
LOCAL_CPPFLAGS       := -std=gnu++11 -Wno-c++11-narrowing
LOCAL_LDFLAGS        := -Wl,-version-script=$(CORE_DIR)/libretro/link.T
LOCAL_LDLIBS         := -lz
LOCAL_CPP_FEATURES   := exceptions
include $(BUILD_SHARED_LIBRARY)

# ---- Super Nintendo: Supafaust ----
CORE_DIR    := $(NES_SRC)/supafaust
SOURCES_C   :=
SOURCES_CXX :=
INCFLAGS    :=
include $(CORE_DIR)/Makefile.common
include $(CLEAR_VARS)
LOCAL_MODULE         := supafaust_libretro_android
LOCAL_SHORT_COMMANDS := true
LOCAL_SRC_FILES      := $(SOURCES_CXX)
# -fsigned-char and -fwrapv are upstream's Makefile's: its jni/Android.mk leaves them out, and plain char is unsigned on arm64
LOCAL_CFLAGS         := -O2 -DNDEBUG -fsigned-char -fwrapv -funroll-loops $(INCFLAGS) -DLSB_FIRST -DPSS_STYLE=1 -D__LIBRETRO__ -DWANT_SNES_FAUST_EMU -DGIT_VERSION=\"\ $(SUPAFAUST_REV)\"
LOCAL_CPPFLAGS       := -std=c++11
LOCAL_LDFLAGS        := -Wl,-version-script=$(CORE_DIR)/link.T
LOCAL_CPP_FEATURES   := exceptions rtti
include $(BUILD_SHARED_LIBRARY)
