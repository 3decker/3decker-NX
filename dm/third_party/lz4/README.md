# LZ4

The LZ4 block format's compressor and decompressor, two files of [lz4/lz4](https://github.com/lz4/lz4) (`lib/lz4.c`, `lib/lz4.h`), version 1.9.4, unmodified. BSD 2-Clause: `LICENSE`.

Used by save states (`dm/host/hle_savestate.c`): the game's memory and the texels of its images, in blocks of 256 KiB.
