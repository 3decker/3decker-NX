"""3DECKER-NX: the app's Spanish, Portuguese, Indonesian, Korean, Thai, French, Arabic, Vietnamese and Russian tables (assets/3decker-nx/i18n/{es,pt,id,ko,th,fr,ar,vi,ru}.tsv) stay readable by Lang: one tab per row, no key twice
(the second would be dead), no empty translation, the same number of {} pieces on both sides (Lang fills them in order), and the texts the follow-up
popup, the report form and Delete all build at run time have a row in every table."""
import collections
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
I18N = ROOT / 'android/app/src/main/assets/3decker-nx/i18n'

# Texts made at run time (FollowUp, FeedbackFlow, ClearDataPage), which no layout scan sees
NEEDED = [
    'We need more information', 'The developer has a question about your report #{}:', 'Your answer (optional)',
    'Your answer is added to the public report on GitHub.', 'Write an answer or attach the log.',
    'Thank you! Your answer was added to report #{}.', 'Could not send it. It will be asked again at the next start.',
    'How did it go with {}?', 'Another GPU driver may fix this.', 'The report is public: don\'t write personal data.', 'Go back',
    'Its version (for example 1.2.0)',
    'Your saves, {}.', 'Their backups, {}.', 'The builds in the app\'s storage, {}. Every game builds again.',
    'The saves of the other consoles too:', 'Back them up first: they are not in Backup saves.',
]

# The heading over what goes, in Ondevice's question before it deletes anything, and how each language says "already deleted" (ConsolesPage, after it did)
GOES = {'es': 'Se borrarán:', 'pt': 'Serão apagados:', 'fr': 'Seront supprimés\u00a0:', 'id': 'Akan dihapus:', 'ko': '삭제 예정:', 'th': 'จะถูกลบ:', 'ar': 'سيُحذف:',
        'vi': 'Sẽ bị xóa:', 'ru': 'Будет удалено:'}
DONE = {'es': 'Borrad|Se borró', 'pt': 'Apagad', 'fr': 'Supprimé', 'id': 'Dihapus', 'ko': '삭제됨', 'th': 'ลบแล้ว', 'ar': 'تم (ال)?حذف', 'vi': 'Đã xóa', 'ru': 'Удален'}
# The other questions that say what goes: the driver pages and Import again (its text in one piece, and by lines)
ASKS = ["Deleted: the app's copy of this driver.", "Deleted: this driver's copy inside the app", 'Deleted: the .nup that is there now', r'This makes the .nup of {} again']

# "Forget this job?" deletes nothing, and says so before it is done
NOTHING = {'es': 'No se borrará nada.', 'pt': 'Nada será apagado.', 'fr': 'Rien ne sera supprimé.', 'id': 'Tidak ada yang akan dihapus.', 'ko': '삭제되는 것은 없어요.',
           'th': 'จะไม่มีอะไรถูกลบ ', 'ar': 'لن يُحذف شيء.', 'vi': 'Sẽ không có gì bị xóa.', 'ru': 'Ничего не будет удалено.'}
# The Switch 2 part's own files: the same heading, by resource folder
S2_RES = ROOT / 's2/android/app/src/main/res'
S2_GOES = {'ar': 'سيُحذف:', 'de': 'Werden gelöscht:', 'es': 'Se eliminarán:', 'fr': 'Seront supprimés :', 'in': 'Akan dihapus:', 'it': 'Verranno eliminati:', 'ja': '削除対象：',
           'ko': '삭제 예정:', 'pl': 'Zostaną usunięte:', 'pt-rBR': 'Serão excluídos:', 'ru': 'Будут удалены:', 'th': 'จะถูกลบ:', 'tr': 'Silinecek:', 'uk': 'Буде видалено:',
           'vi': 'Sẽ bị xóa:', 'zh-rCN': '将删除：', 'zh-rTW': '將刪除：'}


def rows(lang):
    out = []
    for n, line in enumerate((I18N / f'{lang}.tsv').read_text(encoding='utf-8').splitlines(), 1):
        if not line or line.startswith('#'):
            continue
        out.append((n, line))
    return out


class Tables(unittest.TestCase):
    def test_each_table_reads(self):
        for lang in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru'):
            with self.subTest(lang=lang):
                keys = collections.Counter()
                for n, line in rows(lang):
                    self.assertIn('\t', line, f'{lang}.tsv:{n}: no tab')
                    k, v = line.split('\t', 1)
                    keys[k] += 1
                    self.assertTrue(v.strip(), f'{lang}.tsv:{n}: empty translation for {k!r}')
                    self.assertEqual(k.count('{}'), v.count('{}'), f'{lang}.tsv:{n}: {{}} pieces differ in {k!r}')
                self.assertEqual([k for k, c in keys.items() if c > 1], [], f'{lang}.tsv: keys twice')

    def test_run_time_texts_have_rows(self):
        for lang in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru'):
            keys = {line.split('\t', 1)[0] for _, line in rows(lang)}
            with self.subTest(lang=lang):
                self.assertEqual([k for k in NEEDED if k not in keys], [])

    def test_a_question_does_not_say_it_is_done(self):
        """What is asked before deleting reads as still to come, in every language"""
        for lang, goes in GOES.items():
            t = dict(line.split('\t', 1) for _, line in rows(lang))
            with self.subTest(lang=lang):
                self.assertEqual(t['Deleted:'], goes)
                self.assertRegex(t['Deleted: {}. Your saves and your games are still here.'], '^(' + DONE[lang] + ')')   # the words below are the right ones
                for ask in ASKS:
                    found = [v for k, v in t.items() if k.startswith(ask) and 'Deleted:' in k]
                    self.assertEqual(len(found), 1, ask)
                    self.assertIsNone(re.search(r'(^|\\n)(' + DONE[lang] + ')', found[0]), found[0])

    def test_forget_says_nothing_will_be_deleted(self):
        for lang, nothing in NOTHING.items():
            with self.subTest(lang=lang):
                found = [v for k, v in (line.split('\t', 1) for _, line in rows(lang)) if k.startswith('Deleted: nothing.')]
                self.assertEqual([v.startswith(nothing) for v in found], [True], found)

    def test_switch_2_says_what_will_be_deleted(self):
        """Every language folder that has the heading, and its one use: the question, before the first delete"""
        name, found = 'prepare_deleted_n_the_working_files', {}
        for f in S2_RES.glob('values-*/strings.xml'):
            m = re.search('name="' + name + r'">"(.*?)\\n', f.read_text(encoding='utf-8'))
            if m:
                found[f.parent.name[len('values-'):]] = m.group(1)
        self.assertEqual(found, S2_GOES)
        uses = [(f.name, s.split(name, 1)[1]) for f in (ROOT / 's2/android/app/src').rglob('*.java') for s in [f.read_text(encoding='utf-8')] if name in s]
        self.assertEqual([u[0] for u in uses], ['Ondevice.java'])
        before, _, after = uses[0][1].partition('Ui.confirmDanger(')
        self.assertNotIn('deleteTree(', before)
        self.assertRegex(after, r'^[^;]*, m, Tx\.s\(R\.string\.prepare_delete\), \(\) -> \{')
        self.assertIn('deleteTree(', after)

    def test_the_bare_heading_is_only_in_a_question(self):
        """"Deleted:" alone on a line is in one text, which confirmDanger shows before the first delete"""
        uses = []
        for f in sorted((ROOT / 'android/app/src').rglob('*.java')):
            s = f.read_text(encoding='utf-8')
            uses += [(f.name, s, m.start()) for m in re.finditer(r'(?:"|\\n)Deleted:(?:\\n|")', s)]
        self.assertEqual([u[0] for u in uses], ['Ondevice.java'])
        after = uses[0][1][uses[0][2]:]
        ask = re.search(r'Ui\.confirmDanger\([^;]*?m\.toString\(\)\), "Delete", \(\) -> \{', after)
        self.assertIsNotNone(ask)
        self.assertNotIn('deleteTree(', after[:ask.start()])
        self.assertIn('deleteTree(', after[ask.end():])


if __name__ == '__main__':
    unittest.main()
