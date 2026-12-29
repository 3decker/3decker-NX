# 3DECKER-NX: the small consoles' libretro cores for arm64-v8a (android/smalllib/README.md). Each takes the upstream source list from its checkout's own
# Makefile.common, as upstream's jni/Android.mk does. Run by build_small.ps1:
# ndk-build NDK_PROJECT_PATH=<out> APP_BUILD_SCRIPT=<this file> SMALL_SRC=<folder with the cores' checkouts>
ifeq ($(SMALL_SRC),)
  $(error SMALL_SRC (the folder with the cores' checkouts) is not set)
endif
# the sources are named by their full paths: a LOCAL_PATH of its own would be put before them
LOCAL_PATH := $(call my-dir)
FRONTEND_SUPPORTS_RGB565 := 1
# without the cores' option names in other languages (upstream's own switch): the app never shows them, and they were most of the libraries' size
SMALL_FLAGS := -O2 -DNDEBUG -fsigned-char -fwrapv -DHAVE_NO_LANGEXTRA

# ---- WonderSwan and WonderSwan Color: Beetle WonderSwan (Mednafen) ----
CORE_DIR    := $(SMALL_SRC)/wswan
SOURCES_C   :=
FLAGS       :=
include $(CORE_DIR)/Makefile.common
include $(CLEAR_VARS)
LOCAL_MODULE         := mednafen_wswan_libretro_android
LOCAL_SHORT_COMMANDS := true
LOCAL_SRC_FILES      := $(SOURCES_C)
LOCAL_CFLAGS         := $(SMALL_FLAGS) $(INCFLAGS) $(FLAGS) -D__LIBRETRO__ -DMEDNAFEN_VERSION_NUMERIC=926 -DINLINE=inline -DGIT_VERSION=\"\"
LOCAL_LDFLAGS        := -Wl,-version-script=$(CORE_DIR)/link.T
include $(BUILD_SHARED_LIBRARY)

# ---- Neo Geo Pocket and Neo Geo Pocket Color: Beetle NeoPop (Mednafen) ----
CORE_DIR    := $(SMALL_SRC)/ngp
SOURCES_C   :=
SOURCES_CXX :=
FLAGS       :=
NEED_BPP    := 16
NEED_BLIP   := 1
include $(CORE_DIR)/Makefile.common
include $(CLEAR_VARS)
LOCAL_MODULE         := mednafen_ngp_libretro_android
LOCAL_SHORT_COMMANDS := true
LOCAL_SRC_FILES      := $(SOURCES_CXX) $(SOURCES_C)
LOCAL_CFLAGS         := $(SMALL_FLAGS) $(INCFLAGS) $(FLAGS) -DWANT_NGP_EMU -D__LIBRETRO__ -DMEDNAFEN_VERSION_NUMERIC=926 -DINLINE=inline -DGIT_VERSION=\"\"
LOCAL_LDFLAGS        := -Wl,-version-script=$(CORE_DIR)/link.T
include $(BUILD_SHARED_LIBRARY)

# ---- Atari Lynx: Handy. src/lynxdec.cpp is ours, in place of its lynxdec.cpp (README.md) ----
CORE_DIR    := $(SMALL_SRC)/handy
SOURCES_C   :=
SOURCES_CXX :=
FLAGS       :=
include $(CORE_DIR)/Makefile.common
include $(CLEAR_VARS)
LOCAL_MODULE         := handy_libretro_android
LOCAL_SHORT_COMMANDS := true
LOCAL_SRC_FILES      := $(filter-out %/lynxdec.cpp,$(SOURCES_CXX)) $(SOURCES_C) $(LOCAL_PATH)/../src/lynxdec.cpp
LOCAL_CFLAGS         := $(SMALL_FLAGS) $(INCFLAGS) $(FLAGS) -I$(SMALL_SRC)/small-build/gen -DANDROID -D__LIBRETRO__ -DHAVE_STRINGS_H -DHAVE_STDINT_H -DWANT_CRC32 -DGIT_VERSION=\"\"
LOCAL_LDFLAGS        := -Wl,-version-script=$(CORE_DIR)/libretro/link.T
include $(BUILD_SHARED_LIBRARY)

# ---- PC Engine and TurboGrafx-16: Beetle PCE Fast (Mednafen), cartridges only: no CHD, and src/no_ogg.c in place of the CD's Ogg music (README.md) ----
CORE_DIR    := $(SMALL_SRC)/pcefast
SOURCES_C   :=
SOURCES_CXX :=
FLAGS       :=
NEED_BLIP   := 1
NEED_TREMOR := 0
HAVE_CHD    := 0
include $(CORE_DIR)/Makefile.common
include $(CLEAR_VARS)
LOCAL_MODULE         := mednafen_pce_fast_libretro_android
LOCAL_SHORT_COMMANDS := true
LOCAL_SRC_FILES      := $(filter-out %/audioreader.c,$(SOURCES_C)) $(LOCAL_PATH)/../src/no_ogg.c
LOCAL_CFLAGS         := $(SMALL_FLAGS) $(INCFLAGS) $(FLAGS) -I$(CDROM_DIR) -DWANT_PCE_FAST_EMU -D_LOW_ACCURACY_ -D__LIBRETRO__ -DMEDNAFEN_VERSION_NUMERIC=926 -DINLINE=inline -DGIT_VERSION=\"\"
LOCAL_LDFLAGS        := -Wl,-version-script=$(CORE_DIR)/link.T
include $(BUILD_SHARED_LIBRARY)
