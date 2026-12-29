// 3DECKER-NX: the Atari Lynx's loader, decoded: this app's own code (GPL-3.0-or-later), in place of Handy's lynxdec.cpp, whose source gives no licence.
// A cartridge's first program is one to five blocks, each a number of 51 bytes (its low byte first) signed with RSA and the exponent 3. The number to the third
// power, modulo the console's public modulus, holds 50 bytes; each is told as the difference from the one before it, through all the blocks.
// lynx_public_mod.inc (51 bytes, the high one first) is taken from the pinned checkout by build_small.ps1.
#include <stdint.h>
#include <string.h>

namespace {

const int BYTES = 51, WORDS = 13;   // 408 bits in 32-bit words, the low one first; the modulus' top bits are zero, so three times it still fits

const uint8_t MODULUS[BYTES] = {
#include "lynx_public_mod.inc"
};

struct Number { uint32_t w[WORDS]; };

// byte i, counted from the low one
void put(Number &n, int i, uint8_t v) { n.w[i / 4] |= (uint32_t)v << (i % 4 * 8); }
uint8_t get(const Number &n, int i) { return (uint8_t)(n.w[i / 4] >> (i % 4 * 8)); }

void add(Number &a, const Number &b)
{
   uint64_t c = 0;
   for (int i = 0; i < WORDS; i++) { c += (uint64_t)a.w[i] + b.w[i]; a.w[i] = (uint32_t)c; c >>= 32; }
}

// a -= m while a >= m
void reduce(Number &a, const Number &m)
{
   for (;;)
   {
      Number d;
      int64_t c = 0;
      for (int i = 0; i < WORDS; i++) { c += (int64_t)a.w[i] - m.w[i]; d.w[i] = (uint32_t)c; c >>= 32; }
      if (c < 0) return;
      a = d;
   }
}

Number times(const Number &a, const Number &b, const Number &m)
{
   Number r;
   memset(&r, 0, sizeof(r));
   for (int bit = WORDS * 32 - 1; bit >= 0; bit--)
   {
      add(r, r);
      reduce(r, m);
      if (b.w[bit / 32] >> (bit % 32) & 1) { add(r, a); reduce(r, m); }
   }
   return r;
}

}

// encrypted: 256 less the number of blocks, then the blocks; result: 50 bytes for each. length is always 51
void lynx_decrypt(unsigned char *result, const unsigned char *encrypted, const int length)
{
   Number m;
   uint8_t sum = 0;

   if (length != BYTES) return;
   memset(&m, 0, sizeof(m));
   for (int i = 0; i < BYTES; i++) put(m, i, MODULUS[BYTES - 1 - i]);

   for (int blocks = 256 - *encrypted++; blocks > 0; blocks--, encrypted += BYTES)
   {
      Number n, p;
      memset(&n, 0, sizeof(n));
      for (int i = 0; i < BYTES; i++) put(n, i, encrypted[i]);
      reduce(n, m);
      p = times(times(n, n, m), n, m);
      for (int i = 0; i < BYTES - 1; i++) *result++ = sum += get(p, i);
   }
}
