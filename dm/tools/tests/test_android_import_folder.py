"""3DECKER-NX: Import save… of a picked folder (SaveUi.copyTree, both apps): run on the JVM with stand-ins for Android's classes. A folder a provider lists or reads only in part is
refused; a file whose size the provider does not know (0, negative, none, or no such column) is not."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
J = 'app/src/main/java/dev/nxnative/android'

STUBS = r'''
class Bundle {
    String err; boolean loading;
    String getString(String k) { return k.equals("error") ? err : null; }
    boolean getBoolean(String k) { return k.equals("loading") && loading; }
}
class Uri { final String doc; Uri(String d) { doc = d; } }
class DocumentsContract {
    static final String EXTRA_ERROR = "error", EXTRA_LOADING = "loading";
    static class Document { static final String COLUMN_DOCUMENT_ID = "id", COLUMN_DISPLAY_NAME = "name", COLUMN_MIME_TYPE = "mime", COLUMN_LAST_MODIFIED = "time", COLUMN_SIZE = "size", MIME_TYPE_DIR = "dir"; }
    static Uri buildChildDocumentsUriUsingTree(Uri t, String d) { return new Uri(d); }
    static Uri buildDocumentUriUsingTree(Uri t, String d) { return new Uri(d); }
}
class SaveZip { static final int MAX_FILES = 100; static final long MAX_BYTES = 1 << 30; }
class Tx { static String s(int id) { return " GiB"; } }
class R { static class string { static final int game_gib_it_is_not_a = 0; } }
class Cursor implements AutoCloseable {
    final List<String> cols; final List<Map<String, Object>> rows; final Bundle extras; int at = -1;
    Cursor(List<String> c, List<Map<String, Object>> r, Bundle x) { cols = c; rows = r; extras = x; }
    Bundle getExtras() { return extras; }
    boolean moveToNext() { return ++at < rows.size(); }
    int getColumnIndex(String n) { return cols.indexOf(n); }
    private Object at(int i) { if (i < 0 || i >= cols.size()) throw new IllegalStateException("no column " + i); return rows.get(at).get(cols.get(i)); }
    boolean isNull(int i) { return at(i) == null; }
    String getString(int i) { return (String) at(i); }
    long getLong(int i) { return (Long) at(i); }
    public void close() {}
}
class ContentResolver {
    Map<String, List<Map<String, Object>>> dirs = new HashMap<>(); Bundle extras = new Bundle(); boolean noSize;
    Cursor query(Uri u, String[] c, Object a, Object b, Object d) {
        List<String> l = new ArrayList<>(Arrays.asList(c));
        if (noSize) l.remove("size");
        return new Cursor(l, dirs.get(u.doc), extras);
    }
    InputStream openInputStream(Uri u) { return new ByteArrayInputStream(u.doc.getBytes()); }   // a file's bytes are its document ID
}
'''

MAIN = r'''
    static Map<String, Object> row(String id, String name, String mime, Long size) {
        Map<String, Object> m = new HashMap<>(); m.put("id", id); m.put("name", name); m.put("mime", mime); m.put("time", null); m.put("size", size); return m;
    }
    static int k;
    static String copy(ContentResolver cr, File t) {
        try { copyTree(cr, new Uri("t"), "root", new File(t, "to" + k++), new long[] {SaveZip.MAX_FILES, SaveZip.MAX_BYTES}); return "ok"; }
        catch (IOException e) { return e.getMessage(); }
    }
    static void is(String got, String want) { if (!got.contains(want)) throw new AssertionError(got + " / " + want); }
    static ContentResolver one(Long size) {
        ContentResolver cr = new ContentResolver();
        cr.dirs.put("root", List.of(row("sub", "sub", "dir", null)));
        cr.dirs.put("sub", List.of(row("12345", "slot0.bin", "x", size)));
        return cr;
    }
    public static void main(String[] a) throws Exception {
        File t = new File(a[0]);
        for (Long s : new Long[] {5L, 0L, -1L, Long.MIN_VALUE, null, 3L}) is(copy(one(s), t), "ok");   // known, unknown, and a file that grew since
        ContentResolver cr = one(5L); cr.noSize = true; is(copy(cr, t), "ok");
        cr = one(5L); cr.extras = null; is(copy(cr, t), "ok");
        if (new File(t, "to0/sub/slot0.bin").length() != 5) throw new AssertionError("copied whole");
        cr = new ContentResolver(); cr.dirs.put("root", List.of(row("", "empty", "x", 0L))); is(copy(cr, t), "ok");   // a really empty file
        is(copy(one(6L), t), "slot0.bin was read only in part (5 of 6 bytes)");
        cr = one(5L); cr.extras.loading = true; is(copy(cr, t), "still loading");
        cr = one(5L); cr.extras.err = "offline"; is(copy(cr, t), "offline");
        cr = new ContentResolver(); cr.dirs.put("root", List.of(row("1", "a", "x", 1L), row("2", "a", "x", 1L))); is(copy(cr, t), "twice");
        System.out.println("ok");
    }
'''


def method(s, head):
    """the method that begins with head, to its closing brace at the same indent"""
    at = s.index(head)
    return s[at:s.index('\n    }\n', at) + 7]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ImportFolder(unittest.TestCase):
    def test_both_apps(self):
        for app in ('android', 's2/android'):
            with self.subTest(app), tempfile.TemporaryDirectory() as d:
                src = (REPO / app / J / 'SaveUi.java').read_text(encoding='utf-8')
                tree = re.search(r'    (private )?static void copyTree\(ContentResolver cr, Uri tree, String doc, File to, long\[\] left\)', src)[0]
                body = ''.join(method(src, h) for h in ('    private static long size(Cursor c)', '    private static void whole(Cursor c', tree)).replace('android.os.Bundle', 'Bundle')
                (Path(d) / 'T.java').write_text('package dev.nxnative.android;\nimport java.io.*;\nimport java.util.*;\n' + STUBS + 'public class T {\n' + body + MAIN + '}\n', encoding='utf-8', newline='')
                r = javarun.run(['javac', '-d', d, str(Path(d) / 'T.java'), str(REPO / app / J / 'CopyPlan.java')], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr[-3000:])
                r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.T', d], capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-3000:])


if __name__ == '__main__':
    unittest.main()
