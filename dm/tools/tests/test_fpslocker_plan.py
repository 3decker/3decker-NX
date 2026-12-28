"""Expected-byte transactions and ARM64 relocations in the actual pre-seal Warehouse loader."""
import pathlib
import subprocess
import tempfile
import shutil
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[3]
@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler (cc)')
class CodePlans(unittest.TestCase):
    def test_transaction_and_relocations(self):
        c=r'''
#include <assert.h>
#include <stdio.h>
#include "fpslocker_plan.h"
static unsigned char pool[0x10000];   // aligned by hand: a Windows object file takes 8 KB at most
#define image ((unsigned char *)(((uintptr_t)pool+0x3fff)&~(uintptr_t)0x3fff))
static void put(unsigned o,uint32_t v) { memcpy(image+o,&v,4); }
static uint32_t get(unsigned o) { uint32_t v;memcpy(&v,image+o,4);return v; }
static void seed(void) { memset(image,0,0xc000);put(0x100,0x52800033);put(0x110,1);for (unsigned o=0x200;o<0x20c;o+=4) put(o,0xd503201f); }
int main(void) {
 const char *bid="8c08b9719e085f91847b5e0f935d9488";
 const char *s="8c08b9719e085f91847b5e0f935d9488,r0x100,33008052,f303002a;"
 "8c08b9719e085f91847b5e0f935d9488,o0x110,01000000,02000000;"
 "8c08b9719e085f91847b5e0f935d9488,m0x200,1f2003d5,p10:0x4;"
 "8c08b9719e085f91847b5e0f935d9488,m0x204,1f2003d5,420540bd;"
 "8c08b9719e085f91847b5e0f935d9488,m0x208,1f2003d5,l0x0;"
 "8c08b9719e085f91847b5e0f935d9488,c0x0,-,p7:0x10;"
 "8c08b9719e085f91847b5e0f935d9488,c0x4,-,e1400039;"
 "8c08b9719e085f91847b5e0f935d9488,c0x8,-,t0x300;"
 "8c08b9719e085f91847b5e0f935d9488,d0x0,-,0000803f;"
 "8c08b9719e085f91847b5e0f935d9488,clock,-,1";
 struct fpw_plan p={0};assert(fpw_plan_parse(s,bid,&p)==9 && p.clock && p.aux);
 seed();assert(fpw_plan_apply(&p,image,0x4000,0x4000,0x8000,0)==8);
 assert(get(0x100)==0x2a0003f3 && get(0x110)==1 && get(0x8000)==0x3f800000);
 // ADRP x10 points eight pages forward; BL points exactly to the auxiliary code page.
 assert(get(0x200)==(0x9000000a|(2u<<5)));
 assert(get(0x208)==(0x94000000u|((0x4000-0x208)/4)));
 assert(get(0x4008)==(0x14000000u|(((0x300-0x4008)/4)&0x3ffffff)));
 seed();assert(fpw_plan_apply(&p,image,0x4000,0,0,1)==2);
 assert(get(0x100)==0x2a0003f3 && get(0x110)==2 && get(0x200)==0xd503201f); // owned restores only
 seed();put(0x208,0);assert(fpw_plan_apply(&p,image,0x4000,0x4000,0x8000,0)==-2);
 assert(get(0x100)==0x52800033 && get(0x200)==0xd503201f && !get(0x8000)); // no partial writes
 // 3DECKER-NX: the row a mod changed is named, and the owned start still restores the known words (loader.c fpslocker_skip_plan)
 uint32_t have=1;const struct fpw_insn *d=fpw_plan_differs(&p,image,0x4000,&have);assert(d && d->off==0x208 && d->expected==0xd503201f && !have);
 assert(fpw_plan_apply(&p,image,0x4000,0,0,1)==2 && get(0x100)==0x2a0003f3 && !get(0x208));
 seed();assert(!fpw_plan_differs(&p,image,0x4000,&have));
 assert(fpw_plan_parse(s,"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",&p)==0 && !p.clock);
 assert(fpw_plan_parse("bad,m0x200,1f2003d5,p10:0x4",bid,&p)==-1);
 assert(fpw_plan_parse("8c08b9719e085f91847b5e0f935d9488,m0x200,1f2003d5,p32:0x4",bid,&p)==-1);
 assert(fpw_plan_parse("8c08b9719e085f91847b5e0f935d9488,c0x4000,-,1f2003d5",bid,&p)==-1);
 assert(fpw_plan_parse("8c08b9719e085f91847b5e0f935d9488,m0x200,1f2003d5,p10:0x4000",bid,&p)==1);
 seed();assert(fpw_plan_apply(&p,image,0x4000,0x4000,0x8000,0)==-3 && get(0x200)==0xd503201f);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            src=pathlib.Path(td)/'plan.c';exe=pathlib.Path(td)/'plan';src.write_text(c, encoding='utf-8', newline='')
            subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror','-fsanitize=undefined','-I',str(ROOT/'dm/host'),str(src),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler (cc)')
class Skipped(unittest.TestCase):
    def test_a_changed_word_starts_the_game_without_the_plan(self):
        # the loader's own two functions, between its marks
        t=(ROOT/'dm/host/loader.c').read_text(encoding='utf-8')
        body=t[t.index('static int g_fps_plan_skipped;'):t.index('static void fpslocker_seal(')]
        c=r'''
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include "fpslocker_plan.h"
typedef struct { const char *name,*build_id;uint8_t *base;uint64_t size,text_end,fpslocker_code_off,fpslocker_data_off;unsigned fpslocker_active,fpslocker_clock;void *fpslocker_plan; } module_t;
static int died,nenv;static const char *env[32][2];   // an environment of the test's own
static int set(const char *k,const char *v) { for (int i=0;i<nenv;i++) if (!strcmp(env[i][0],k)) { env[i][1]=v;return 0; } env[nenv][0]=k;env[nenv++][1]=v;return 0; }
static const char *get(const char *k) { for (int i=0;i<nenv;i++) if (!strcmp(env[i][0],k)) return env[i][1];return "unset"; }
#define setenv(k,v,o) set(k,v)
#define getenv get
static void die(const char *f,...) { (void)f;died=1; }
#define LOG(...) (printf(__VA_ARGS__),puts(""))
static void plat_icache_invalidate(void *p,uint64_t n) { (void)p;(void)n; }
static void aspect_apply_plan(module_t *m) { (void)m; }
'''+body+r'''
int main(void) {
 static uint8_t image[0x4000] __attribute__((aligned(16)));const char *bid="8c08b9719e085f91847b5e0f935d9488";
 module_t m={"main",bid,image,sizeof image,0x1000,0,0,1,1,NULL};
 uint32_t w=0xd503201f;
 for (int i=0;i<2;i++) {
  struct fpw_plan *p=calloc(1,sizeof *p);assert(fpw_plan_parse("8c08b9719e085f91847b5e0f935d9488,m0x200,1f2003d5,420540bd",bid,p)==1);
  m.fpslocker_plan=p;memcpy(image+0x200,&w,4);setenv("DM_FPS_TARGET","60",1);
  fpslocker_apply_plan(&m);
  if (!i) { assert(m.fpslocker_active && !dm_fpslocker_plan_skipped() && !strcmp(getenv("DM_FPS_TARGET"),"60"));w=0x12345678; }
 }
 assert(!died && dm_fpslocker_plan_skipped() && !m.fpslocker_active && !m.fpslocker_clock && !m.fpslocker_plan);
 assert(!strcmp(getenv("DM_FPS_TARGET"),"0") && !strcmp(getenv("DM_FPSLOCKER"),"") && !memcmp(image+0x200,&w,4));
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            src=pathlib.Path(td)/'skip.c';exe=pathlib.Path(td)/'skip'
            src.write_text(c, encoding='utf-8', newline='')
            subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-I',str(ROOT/'dm/host'),str(src),'-o',str(exe)],check=True)
            r=subprocess.run([str(exe)],check=True,capture_output=True,text=True)
            self.assertIn('is 12345678, not d503201f',r.stdout)
if __name__=='__main__':unittest.main()
