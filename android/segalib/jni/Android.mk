# 3DECKER-NX: BlastEm's libretro core for arm64-v8a (android/segalib/README.md). The source list is the Makefile's LIBOBJS for a processor without a JIT
# (NEW_CORE): the generated 68000, Z80, SH2 and uPD78K2 cores (gen_sources.py), and src/osd_font_blank.c in place of osd_font.c. Run by build_sega.ps1:
# ndk-build NDK_PROJECT_PATH=<out> APP_BUILD_SCRIPT=<this file> SEGA_SRC=<folder with blastem/> SEGA_GEN=<gen_sources.py's output>
ifeq ($(SEGA_SRC),)
  $(error SEGA_SRC (the folder with the blastem checkout) is not set)
endif
LOCAL_PATH := $(call my-dir)
B := $(SEGA_SRC)/blastem

# zlib is a library of its own: only libchdr, lzma and chdimage.c see its folder, as the Makefile has it
include $(CLEAR_VARS)
LOCAL_MODULE    := sega_chd
LOCAL_SRC_FILES := $(addprefix $(B)/libchdr/,libchdr_bitstream.c libchdr_cdrom.c libchdr_chd.c libchdr_flac.c libchdr_huffman.c zstd_stub.c) \
	$(B)/lzma/LzmaDec.c $(B)/chdimage.c \
	$(addprefix $(B)/zlib/,adler32.c compress.c crc32.c deflate.c gzclose.c gzlib.c gzread.c gzwrite.c infback.c inffast.c inflate.c inftrees.c trees.c uncompr.c zutil.c)
LOCAL_CFLAGS    := -std=gnu99 -O2 -DNDEBUG -DIS_LIB -DDISABLE_NUKLEAR -DNEW_CORE -DNEW_Z80 -DHAVE_UNISTD_H -w \
	-I$(B)/libchdr/include -I$(B)/libchdr -I$(B)/lzma -I$(B)/zlib -I$(B)
include $(BUILD_STATIC_LIBRARY)

# The 68000's and the SH-2's generated handlers, tens of thousands of small functions, are built for size and without unwind tables: at -O2 they alone are 25 MB of the
# library, which the APK stores uncompressed. On a PC the games ran as fast either way (README.md, "Making the AAR")
include $(CLEAR_VARS)
LOCAL_MODULE    := sega_cpu
LOCAL_SRC_FILES := $(addprefix $(SEGA_GEN)/,m68k.c sh2.c)
LOCAL_CFLAGS    := -std=gnu99 -Oz -DNDEBUG -DIS_LIB -DDISABLE_NUKLEAR -DNEW_CORE -DNEW_Z80 -DHAVE_UNISTD_H -w -fno-unwind-tables -fno-asynchronous-unwind-tables -g0 -I$(B)
include $(BUILD_STATIC_LIBRARY)

include $(CLEAR_VARS)
LOCAL_MODULE    := blastem_libretro_android
LOCAL_SRC_FILES := $(addprefix $(B)/,system.c genesis.c vdp.c io.c romdb.c hash.c xband.c realtec.c i2c.c nor.c 68kinst.c disasm.c sega_mapper.c multi_game.c megawifi.c \
	net.c serialize.c terminal.c config.c tern.c util.c paths.c gst.c gen.c backend.c mem.c arena.c ym2612.c ymf262.c ym_common.c psg.c wave.c flac.c vgm.c \
	event_log.c render_audio.c rf5c164.c saves.c jcart.c gen_player.c coleco.c pico_pcm.c ymz263b.c segacd.c lc8951.c cdimage.c cdd_mcu.c cd_graphics.c \
	cdd_fader.c sft_mapper.c mediaplayer.c laseractive.c upd78k2_dis.c pd0178.c radica.c 32x.c 32x_video.c sh2_decode.c sh7095.c sms.c i8255.c \
	korean_sms_multi.c z80inst.c libblastem.c lib_stubs.c vfs_file.c) \
	$(addprefix $(SEGA_GEN)/,z80.c upd78k2.c rom.db.c systems.cfg.c) $(LOCAL_PATH)/../src/osd_font_blank.c
LOCAL_CFLAGS    := -std=gnu99 -O2 -DNDEBUG -DIS_LIB -DDISABLE_NUKLEAR -DNEW_CORE -DNEW_Z80 -DHAVE_UNISTD_H -w -I$(B)
LOCAL_LDFLAGS   := -Wl,-version-script=$(B)/link.T -Wl,-Bsymbolic -Wl,--pack-dyn-relocs=android+relr -Wl,--use-android-relr-tags
LOCAL_LDLIBS    := -lm -llog
LOCAL_STATIC_LIBRARIES := sega_cpu sega_chd
LOCAL_SHORT_COMMANDS := true
include $(BUILD_SHARED_LIBRARY)
