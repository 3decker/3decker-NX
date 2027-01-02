# The shader split's file readers: shader_split.py scan_file_in tries them in ORDER on every file job before it reads the file whole (scan_whole: BNSH, BAHS,
# MSHD, Unity, MGFX ... found inside any file). Each is a module ssr_<name>.py beside this one, so a new container format is a file of its own and one line
# here, not an edit of shader_split.py. Not a shader-chain file: no library's version depends on it; the split's reuse digest (shader_split.py
# digest_sources) follows these imports, so a change to a reader starts the kept scan results over, as a change to shader_split.py does.
#
# A reader module holds:
#   MAGICS   ((offset, bytes), ...): the magics it claims. An offset >= 0 is in the file's first 16 bytes (scan_file_in's head), and any one of them takes the
#            file; a negative offset is from the end of the file, which the reader checks itself (its takes and scan). () for a reader of archive jobs only, or of files its takes knows by name
#   JOB      None: a file job or an archive job alike; '*': an archive job only (the job's third item, made by the reader's *_jobs in shader_split.py
#            scan_jobs); any other value: an archive job whose third item starts with that tag
#   takes    (optional) takes(ss, path, rel, head, args) → bool, in place of the MAGICS test when the claim is more than a magic in the head (a second
#            condition, a file name); JOB is still checked
#   scan     scan(ss, path, rel, head, args, found, trees) → scan_file's result (rel, uniq_keys(found), var_pairs(found), trees, or another extra), or None
#            when the file is not one after all: the next reader then tries it, with what found holds
#   SINGLE_STAGE (optional) the label tags of its shaders whose every shader is a program of one stage, as a main reader's
# ss is shader_split itself (its helpers, constants and the pool's state, looked up when called): a reader imports no shader_split. No two readers claim the
# same magic or tag (peanuts/tests/test_shader_readers.py, which also tries each reader's claim on a sample of its own).
# The order is the order the readers had in scan_file_in: a reader of '*' jobs comes before linkdata, the catch-all of archive jobs (so does rfrm, which has jobs for the ranges of a large pack), and a reader of
# plain files that may give the file back (bnd2_v2, heaps, ycd, hvp, eabig, rdhs) before the ones a file of its kind could also look like.
#
# Readers of main's own data (MAIN, below): split_once calls scan_main on each main (one per build tag) after its built-in readers (BNSH, GLSLC,
# YEBIS, Retro) and before raw_shaders. A main reader module holds:
#   scan_main  scan_main(ss, img, label) → [(label, stage, control section, code area), ...]; [] at once for a main that is not one (a cheap test first:
#              it runs on every game's main)
#   TAG        the label tag of its shaders ('#<NAME>@'); SINGLE_STAGE (optional) the tags whose every shader is a program of one stage
#   claimed_spans (optional) claimed_spans(ss, img) → [(start, end)] of main its shaders came from compressed, which raw_shaders leaves out (3DECKER-NX, main_spans)
#   KIND       (optional) its name in shader_map.tsv's kind line, shown only when one of its shaders is in the map
import ssr_vfs3, ssr_arh, ssr_nlg, ssr_idrk, ssr_trinity, ssr_pdat, ssr_zip, ssr_ue_legacy, ssr_ue_io, ssr_frostbite, ssr_pkz, ssr_cra, ssr_d3cpk
import ssr_vfs3_v1   # 3DECKER-NX: Ni no Kuni: Wrath of the White Witch (Level-5), an older VFS3 (Peanuts #3847, murizada1)
import ssr_ttdat, ssr_idcl, ssr_cpk, ssr_mvgl, ssr_kpka, ssr_smash_arc, ssr_drp, ssr_bdt, ssr_bl, ssr_tiger, ssr_vc2k, ssr_linkdata, ssr_bnd2_v2, ssr_bnd2, ssr_p3a, ssr_iga, ssr_rpf6, ssr_pkd, ssr_heaps, ssr_kt, ssr_ue3, ssr_telltale
import ssr_vc2k_main
import ssr_rfx
import ssr_rfrm, ssr_snowdrop, ssr_mtarc, ssr_bea, ssr_gfpak, ssr_vbf, ssr_ycd, ssr_hvp, ssr_eabig, ssr_fzlc, ssr_rdhs, ssr_nmpl
import ssr_ipk   # 3DECKER-NX: UbiArt IPK (Rayman Legends)
import ssr_tgp0, ssr_octane   # 3DECKER-NX: Sakuna: Of Rice and Ruin, Toy Story 3
import ssr_octane_zip   # 3DECKER-NX: Cars 3: Driven to Win
import ssr_renderdragon   # 3DECKER-NX: Minecraft Legends
import ssr_noire   # 3DECKER-NX: L.A. Noire
import ssr_databin   # 3DECKER-NX: NINJA GAIDEN 3: Razor's Edge (Team Ninja)
import ssr_ktlink   # 3DECKER-NX: A.O.T. 2: Final Battle (Koei Tecmo)
import ssr_parc, ssr_parc_main   # 3DECKER-NX: Yakuza Kiwami (RGG Studio)
import ssr_hbh1   # 3DECKER-NX: Yo-kai Watch 4 (Level-5)
import ssr_forge   # 3DECKER-NX: Ubisoft's Scimitar .forge archives (Assassin's Creed: The Rebel Collection, Immortals Fenyx Rising); before linkdata, as its jobs are an archive's ranges
import ssr_civbsf, ssr_hgpak   # 3DECKER-NX: Firaxis (Civilization VI, VII), Hello Games (No Man's Sky)
import ssr_gpucode   # 3DECKER-NX: Ubisoft's GPUCODEONLY archives (Immortals Fenyx Rising)
import ssr_pak2, ssr_keen, ssr_keen_main   # 3DECKER-NX: Splintered Fate (Super Evil Megacorp; before heaps, whose magic begins alike), Darksiders Warmastered Edition (Kaiko)
import ssr_falcom   # 3DECKER-NX: PH3's .pka archives (Trails into Reverie); before linkdata, as its jobs are an archive's ranges
import ssr_bsa, ssr_asura   # 3DECKER-NX: Skyrim (Bethesda), Zombie Army 4 (Rebellion)
import ssr_lspk   # 3DECKER-NX: Larian's LSPK packages (Divinity: Original Sin 2); before linkdata, as its jobs are an archive's ranges
import ssr_datnx   # 3DECKER-NX: TT Games / Double Eleven's .DATNX archives (LEGO Harry Potter Collection); before linkdata, as its jobs are an archive's ranges
import ssr_pkh   # 3DECKER-NX: Shift / Marvelous' .pk archives (GOD EATER 3); before linkdata, as its jobs are an archive's ranges
import ssr_shadercache   # 3DECKER-NX: BioShock and BioShock 2 Remastered (Blind Squirrel)
import ssr_sharc   # 3DECKER-NX: GIANTS Engine (Farming Simulator 26)
import ssr_zxnb   # 3DECKER-NX: TMNT: Shredder's Revenge (Tribute Games); claimed by its name, so after the readers with a magic
import ssr_bndrp   # 3DECKER-NX: Pokkén Tournament DX's .drp archives (Bandai Namco Studios); claimed by their name, so after the readers with a magic
import ssr_glslcobj   # 3DECKER-NX: Monster Boy and the Cursed Kingdom (Game Atelier); claimed by its name too
import ssr_nxcx   # 3DECKER-NX: TSUKIHIME's texture archives, looked through in pieces
import ssr_zlib_main   # 3DECKER-NX: COTTON Fantasy
import ssr_kha_main   # 3DECKER-NX: CrossCode (Kha / Kinc)
import ssr_scimitar_main   # 3DECKER-NX: Assassin's Creed: The Ezio Collection, the shaders in main
import ssr_vpak   # 3DECKER-NX: METAL GEAR SOLID 4 (Master Collection Vol. 2)
import ssr_casc   # 3DECKER-NX: Blizzard's CASC storage (Diablo II: Resurrected); first, as its jobs' first bytes are whatever file the archive starts with

ANY_JOB = '*'
ORDER = (ssr_casc, ssr_rfx, ssr_octane_zip, ssr_vpak, ssr_vfs3, ssr_vfs3_v1, ssr_arh, ssr_nlg, ssr_idrk, ssr_trinity, ssr_pdat, ssr_zip, ssr_ue_legacy, ssr_ue_io, ssr_frostbite, ssr_pkz, ssr_cra, ssr_d3cpk,
         ssr_ttdat, ssr_idcl, ssr_cpk, ssr_mvgl, ssr_kpka, ssr_smash_arc, ssr_drp, ssr_bdt, ssr_bl, ssr_tiger, ssr_vc2k, ssr_forge, ssr_gpucode, ssr_falcom, ssr_lspk, ssr_datnx, ssr_pkh, ssr_rfrm, ssr_linkdata, ssr_bnd2_v2, ssr_bnd2, ssr_p3a, ssr_iga, ssr_rpf6, ssr_pkd, ssr_pak2, ssr_heaps, ssr_kt, ssr_ue3, ssr_telltale,
         ssr_snowdrop, ssr_mtarc, ssr_bea, ssr_gfpak, ssr_vbf, ssr_ycd, ssr_hvp, ssr_eabig, ssr_databin, ssr_ktlink, ssr_fzlc, ssr_rdhs, ssr_nmpl, ssr_ipk, ssr_tgp0, ssr_octane, ssr_renderdragon, ssr_noire, ssr_hbh1, ssr_civbsf, ssr_hgpak, ssr_parc, ssr_keen, ssr_bsa, ssr_asura, ssr_shadercache, ssr_sharc, ssr_zxnb, ssr_bndrp, ssr_glslcobj, ssr_nxcx)
MAIN = (ssr_vc2k_main, ssr_parc_main, ssr_keen_main, ssr_zlib_main, ssr_kha_main, ssr_scimitar_main)
SINGLE_STAGE = tuple(t for m in MAIN + ORDER for t in getattr(m, 'SINGLE_STAGE', ()))
KINDS = tuple((m.KIND, m.TAG) for m in MAIN if getattr(m, 'KIND', None))
HEAD = 16   # the bytes of a file's start scan_file_in reads


class Reader:
    """One reader module, as scan_file_in tries it"""
    __slots__ = ('name', 'module', 'magics', 'job', 'head', 'own_takes', 'scan')

    def __init__(self, m):
        self.name, self.module = m.__name__.removeprefix('ssr_'), m
        self.magics, self.job, self.own_takes, self.scan = tuple(m.MAGICS), m.JOB, getattr(m, 'takes', None), m.scan
        self.head = tuple((o, b) for o, b in self.magics if o >= 0)

    def takes(self, ss, path, rel, head, args):
        if self.job is not None and not (len(args) > 2 and (self.job == ANY_JOB or args[2][0] == self.job)): return False
        if self.own_takes is not None: return self.own_takes(ss, path, rel, head, args)
        return not self.head or any(head[o:o + len(b)] == b for o, b in self.head)

    def __repr__(self): return f'Reader({self.name})'


READERS = tuple(Reader(m) for m in ORDER)


def scan(ss, path, rel, head, args, found, trees):
    """The result of the first reader that takes the file and does not give it back, or None (scan_file_in then reads the file whole)"""
    for r in READERS:
        if r.takes(ss, path, rel, head, args) and (res := r.scan(ss, path, rel, head, args, found, trees)) is not None: return res
    return None


def scan_main(ss, img, label):
    """The shaders the main readers (MAIN) find in one main's data, in MAIN's order"""
    out = []
    for m in MAIN: out += m.scan_main(ss, img, label)
    return out


def main_spans(ss, img):   # 3DECKER-NX: peanuts-native #3508
    """The (start, end) spans of main's data the main readers decoded (claimed_spans), for raw_shaders to leave out; [] for a main without any"""
    out = []
    for m in MAIN:
        if f := getattr(m, 'claimed_spans', None): out += f(ss, img)
    return out
