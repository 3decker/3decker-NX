# 3DECKER-NX: mupen64plus-next (libretro/mupen64plus-libretro-nx) for arm64-v8a WITHOUT GLideN64 and WITHOUT Angrylion (android/n64lib/README.md
# says why). It takes the upstream source list from the checkout's own Makefile.common, as upstream's libretro/jni/Android.mk does, then drops every
# GLideN64 source (GPL-2 by its LICENSE, not combinable with this GPL-3 app) and links n64_no_gliden64.c (this folder's ../src) in its place. The
# renderer is paraLLEl-RDP (MIT, Vulkan) with the paraLLEl-RSP (MIT or LGPL-3, GNU Lightning LGPL-3) or cxd4 (CC0) RSP; the core, its RSP HLE and
# the libretro glue are GPL-2-or-later. Run by build_n64.ps1: ndk-build NDK_PROJECT_PATH=<out> APP_BUILD_SCRIPT=<this file> N64_SRC=<checkout>.
LOCAL_PATH := $(call my-dir)
N64LIB_DIR := $(LOCAL_PATH)/..

ifeq ($(N64_SRC),)
  $(error N64_SRC (the mupen64plus-libretro-nx checkout) is not set)
endif
ROOT_DIR     := $(N64_SRC)
LIBRETRO_DIR := $(ROOT_DIR)/libretro

platform     := android
COREFLAGS    :=
COREASMFLAGS :=
CORELDLIBS   :=
DYNAFLAGS    :=
GLES         :=
GLES3        :=
GLFLAGS      :=
HAVE_NEON    :=
SOURCES_C    :=
SOURCES_CXX  :=
SOURCES_ASM  :=
SOURCES_NASM :=
ANDROID      := 1
LOCAL_SHORT_COMMANDS := true

# arm64 only: the new_dynarec for the CPU, paraLLEl-RDP, paraLLEl-RSP and cxd4 (LLE). Angrylion stays off (its license forbids commercial use).
WITH_DYNAREC      := aarch64
LLE               := 1
HAVE_PARALLEL_RSP := 1
HAVE_PARALLEL_RDP := 1
HAVE_THR_AL       := 0
GLES              := 1

include $(ROOT_DIR)/Makefile.common

# Every GLideN64 file out, except osal_files_unix.c (the mupen64plus OSAL, GPL-2-or-later in its header) that the core's file code uses.
N64_GLIDEN64_KEEP := $(ROOT_DIR)/GLideN64/src/osal/osal_files_unix.c
N64_DROPPED := $(filter $(ROOT_DIR)/GLideN64/% $(ROOT_DIR)/custom/GLideN64/%,$(SOURCES_C) $(SOURCES_CXX))
N64_DROPPED := $(filter-out $(N64_GLIDEN64_KEEP),$(N64_DROPPED))
# libpng is there only for GLideNHQ's texture packs
N64_DROPPED += $(filter $(ROOT_DIR)/custom/dependencies/libpng/%,$(SOURCES_C))
SOURCES_C   := $(filter-out $(N64_DROPPED),$(SOURCES_C))
SOURCES_CXX := $(filter-out $(N64_DROPPED),$(SOURCES_CXX))
SOURCES_C   += $(N64LIB_DIR)/src/n64_no_gliden64.c

AWK_DEST_DIR     := $(NDK_APP_OUT)/local/$(TARGET_ARCH_ABI)/asm_defines
ASM_DEFINES_GAS  := $(AWK_DEST_DIR)/asm_defines_gas.h
ASM_DEFINES_NASM := $(AWK_DEST_DIR)/asm_defines_nasm.h

COREFLAGS += -D__LIBRETRO__ -DOS_ANDROID -DUSE_FILE32API -DM64P_PLUGIN_API -DM64P_CORE_PROTOTYPES -D_ENDUSER_RELEASE -DSINC_LOWER_QUALITY \
	-DMUPENPLUSAPI $(INCFLAGS) $(GLFLAGS) $(DYNAFLAGS) -DANDROID -DEGL_EGLEXT_PROTOTYPES -DHAVE_POSIX_MEMALIGN=1 -DHAVE_LLE -DHAVE_MMAP=1 \
	-DTDX_NO_GLIDEN64

GIT_VERSION := " $(shell git -C $(ROOT_DIR) rev-parse --short HEAD)"
COREFLAGS += -DGIT_VERSION=\"$(GIT_VERSION)\"

include $(CLEAR_VARS)
LOCAL_MODULE       := mupen64plus_next_tdx
LOCAL_MODULE_FILENAME := libmupen64plus_next_libretro_android
LOCAL_SRC_FILES    := $(SOURCES_CXX) $(SOURCES_C) $(SOURCES_ASM)
LOCAL_C_INCLUDES   := $(AWK_DEST_DIR)
LOCAL_ASMFLAGS     := -I$(AWK_DEST_DIR)/
LOCAL_CPPFLAGS     := -std=gnu++14 $(CXXFLAGS) $(COREFLAGS)
LOCAL_CFLAGS       := $(CFLAGS) $(COREFLAGS)
LOCAL_CONLYFLAGS   := -std=gnu11
LOCAL_LDFLAGS      := -Wl,-version-script=$(LIBRETRO_DIR)/link.T -Wl,--no-undefined -Wl,--error-limit=0 -Wl,-z,max-page-size=16384
LOCAL_LDLIBS       := -llog -lEGL -lGLESv2 -ldl
LOCAL_CPP_FEATURES := exceptions
LOCAL_ARM_NEON     := true
include $(BUILD_SHARED_LIBRARY)

# The dynarec's assembly needs the offsets of the core's structures, read from asm_defines.c's object as upstream's Android.mk does
ASM_DEFINES_OBJ := $(LOCAL_OBJS_DIR)/$(call get-object-name,$(CORE_DIR)/src/asm_defines/asm_defines.c)
$(ASM_DEFINES_GAS): $(ASM_DEFINES_OBJ) $(CORE_DIR)/tools/gen_asm_defines.awk
	$(call host-mkdir,$(dir $@))
	"$(N64_STRINGS)" "$<" | "$(N64_TR)" -d "\r" | "$(N64_AWK)" -v dest_dir="$(dir $@)" -f $(CORE_DIR)/tools/gen_asm_defines.awk
$(foreach src,$(SOURCES_ASM),$(eval $(LOCAL_OBJS_DIR)/$(call get-object-name,$(src)) : $(ASM_DEFINES_GAS)))
