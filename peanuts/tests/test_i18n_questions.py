"""3DECKER-NX: nothing the app asks before it deletes, replaces, resets or overwrites reads as already done, in any language. The questions are read out of the
Java code (ask_texts), so a new one is looked at without being listed here. READS_DONE has, by language, how such a thing sounds once it is over; a sentence that
says it is to come (TO_COME) or that nothing goes (NOTHING) is fine."""
import functools
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ask_texts  # noqa: E402

I18N = ask_texts.ROOT / 'android/app/src/main/assets/3decker-nx/i18n'
MAIN = ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru')
# What the Switch 2 part calls them
SAME = {'in': 'id', 'pt-rBR': 'pt', 'zh-rTW': 'zh', 'zh-rCN': 'zh', '': 'en'}

READS_DONE = {
    'en': r'^(Deleted|Removed|Replaced|Cleared|Erased|Overwritten|Reset)\b(?= ?[:,]| from)|\b(was|were|has been|have been) (deleted|removed|replaced|cleared|erased|overwritten|reset)\b',
    'es': r'(?i)^(Borrad|Eliminad|Quitad|Reemplazad|Sustituid)[oa]s?\b|\bse (borr|elimin|quit|reemplaz)(ó|aron)\b|\b(fue|fueron|ha sido|han sido) (borrad|eliminad|quitad|reemplazad)',
    'pt': r'^(Apagad|Excluíd|Removid|Substituíd)[oa]s?\b|\b(foi|foram) (apagad|excluíd|removid|substituíd)',
    'fr': r'^(Supprimé|Retiré|Remplacé|Effacé)e?s?\b|\b(est|sont|a été|ont été) (supprimé|retiré|remplacé|effacé)',
    'id': r'(?i)\b(dihapus|diganti dengan|digantikan)\b',
    'ko': r'(삭제|제거|교체)(됨|했|됐|되었|된 것)',
    'th': r'(ลบ|แทนที่|เอาออก)แล้ว(?!นำเข้า)|ถูก(ลบ|แทน|เอาออก)',
    'ar': r'تم(ت)? (ال)?(حذف|إزالة|استبدال)|(^|\s)(و)?(حُذف|أُزيل|استُبدل)',
    'vi': r'\b[Đđ]ã (xóa|xoá|gỡ|thay(?! đổi))|\b[Bb]ị (xóa|xoá|gỡ|thay)\b',
    'ru': r'(?i)\b(удал[её]н|убран|замен[её]н)(о|а|ы)?\b',
    'de': r'(?i)\b(gelöscht|entfernt|ersetzt)\b',
    'it': r'(?i)\b(eliminat|rimoss|sostituit)[oaie]\b',
    'ja': r'(削除|置き換え)(しました|済み|されました)',
    'pl': r'(?i)\b(usunięt|zastąpion)[oaey]\b',
    'tr': r'(?i)\b(silindi|kaldırıldı|değiştirildi|silinen)\b',
    'uk': r'(?i)\b(видален|стерт|замінен)[оаі]\b',
    'zh': r'已(被)?(删除|刪除|移除|替换|替換)|(删除|刪除)的(内容|內容)',
}
TO_COME = {'fr': r'\b(sera|seront)\b', 'id': r'(?i)\b(akan|bisa|dapat|perlu)\b', 'th': 'จะ', 'vi': r'\b[Ss]ẽ\b', 'ru': r'(?i)\bбуд[уе]т\b', 'de': r'(?i)\b(wird|werden)\b',
           'it': r'(?i)\b(verr|vien|veng)', 'pl': r'(?i)\bzostan', 'uk': r'(?i)\bбуд[уе]', 'zh': '[将將]'}
NOTHING = {'en': r'(?i)^nothing\b', 'es': r'(?i)^no\b', 'pt': r'(?i)^(nada|nenhum)', 'ko': '것은 없', 'fr': r"(?i)\b(aucune?|rien|ni)\b|\bn.est remplacé qu", 'id': r'(?i)\btidak\b', 'th': 'ไม่[^ ]*ถูก', 'vi': r'(?i)\b(không|chưa)\b', 'ru': r'(?i)\bне\b', 'de': r'(?i)\b(nichts|kein)', 'it': r'(?i)\b(nessun|niente|non)',
           'pl': r'(?i)\b(nic|żadn|nie)', 'uk': r'(?i)\b(не|нічого|жодн)'}


def sentences(text):
    return [x.strip(' "·•') for x in re.split(r'\\n|\n|</?\w[^>]*>|(?<=[.!?;])\s|[。！？]', text) if x.strip(' "·•')]


def reads_done(lang, text):
    """The sentences of a text that read as already done"""
    lang = SAME.get(lang, lang)
    if lang == 'th':   # no full stops: a space parts what is said, and "no a, b or c is deleted" is one thing
        text = re.sub(r'ไม่มี[^:{}]*?ถูกลบ', '', text).replace(' ', '\n')
    fine = [x[lang] for x in (TO_COME, NOTHING) if lang in x]
    return [s for s in sentences(text) if re.search(READS_DONE[lang], s) and not any(re.search(x, s) for x in fine)]


@functools.lru_cache(None)
def table(lang):
    return dict(line.split('\t', 1) for line in (I18N / f'{lang}.tsv').read_text(encoding='utf-8').splitlines() if '\t' in line and line[0] != '#')


@functools.lru_cache(None)
def s2_texts():
    return {f.parent.name[7:]: dict(re.findall(r'<(?:string|plurals) name="(\w+)"[^>]*>(.*?)</(?:string|plurals)>', f.read_text(encoding='utf-8'), re.S))
            for f in sorted(ask_texts.S2_RES.glob('values*/strings.xml'))}


@functools.lru_cache(None)
def asked():
    """({English row: where it is asked}, {resource name: where}, [(where, text in the code)])"""
    rows, names, code = {}, {}, []
    for half in ask_texts.SRC:
        for f, line, _, texts, used, _ in ask_texts.questions(half):
            for k in ask_texts.rows_of(texts, table('es')):
                rows.setdefault(k, f'{half} {f}:{line}')
            code += [(f'{half} {f}:{line}', t) for t in texts]
            for n in used:
                names.setdefault(n, f'{half} {f}:{line}')
    return rows, names, code


# The row's English: why its words are right. The user is the one already removed
FINE = ("Games no longer offer this user. Their saves stay on the phone: each game's Saves tab shows them as a removed user's, to back up, copy to another user or delete.",)


def found():
    rows, names, code = asked()
    rows = {k: w for k, w in rows.items() if k not in FINE}
    out = [(lang, where, s) for k, where in rows.items() for lang in MAIN for s in reads_done(lang, table(lang).get(k, ''))]
    out += [('en', where, s) for where, t in code for s in reads_done('en', t)]   # a text with no row yet too
    return out + [(lang or 'en', f'{where} {n}', s) for n, where in names.items() for lang, t in s2_texts().items() for s in reads_done(lang, t.get(n, ''))]


class Questions(unittest.TestCase):
    def test_none_reads_as_done(self):
        self.assertEqual(found(), [])

    def test_the_questions_are_found(self):
        """The reader of the code still sees them: the ones that can lose the most, each way a question is made, and about as many as there are"""
        rows, names, _ = asked()
        for k in ('Will be deleted:', "Nothing will be deleted. The screen stops showing the job.", 'This makes the .nup of {} again', '{} ({}) is deleted. The game keeps playing from its built copy',
                  'Your current save is replaced with {}.', "Each game's current save is replaced with the one found.", 'Deletes {}. This can\'t be undone: the game needs a new build',
                  'The save is backed up first', 'This deletes what only this app holds', 'This goes:', 'The new pack replaces it', 'The dual-screen companion is deleted', 'The state a slot had is replaced.'):
            with self.subTest(row=k):
                self.assertTrue([r for r in rows if r.startswith(k)])
        for n in ('home_delete_copy_confirm', 'prepare_forget_message', 'prepare_deleted_n_the_working_files', 'game_delete_what', 'game_mods_remove_note', 'game_restore_save_message',
                  'game_remove_driver_message', 'game_in_all_cannot_be_undone', 'nx_only_delete'):
            with self.subTest(name=n):
                self.assertIn(n, names)
        for half, least in (('main', 120), ('s2', 40)):
            qs = ask_texts.questions(half)
            self.assertGreaterEqual(len(qs), least)
            calls = sum(len(re.findall(r'(?<!void )\bconfirmDanger\(', ask_texts.read(f))) for f in ask_texts.files(half))
            self.assertEqual(sum(q[5] for q in qs), calls)

    def test_what_sounds_done_is_told(self):
        """Each language's words for it, on texts shown after a deletion and on the ones this test was made for"""
        after = [t for k, t in (('es', 'Se borró: {}.'), ('pt', 'Apagado: {}.'), ('fr', 'Supprimé\u00a0: {}.'), ('id', 'Dihapus: {}.'), ('ko', '삭제됨: {}.'), ('th', 'ลบแล้ว: {}'), ('ar', 'تم حذف: {}.'), ('vi', 'Đã xóa: {}.'),
                                 ('ru', 'Удалено: {}.'), ('de', 'Gelöscht: %1$s.'), ('it', 'Eliminato: %1$s.'), ('ja', '削除しました：%1$s。'), ('pl', 'Usunięto: %1$s.'), ('tr', 'Silindi: %1$s.'), ('uk', 'Видалено: %1$s.'),
                                 ('zh', '已删除：%1$s。'), ('zh', '已刪除：%1$s。'), ('en', 'Deleted: {}.')) if not reads_done(k, t)]
        self.assertEqual(after, [])


if __name__ == '__main__':
    unittest.main()
