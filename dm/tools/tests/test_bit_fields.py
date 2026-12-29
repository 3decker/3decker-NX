"""The bit fields of the vendored translator's BitUtils.cs (PackBitFields, UnpackBitFields: dm/third_party/ryujinx and its s2/ copy), written anew in 2.0.6 because the
code they replaced had no licence. ROWS and DIGEST are what the replaced code answered: DIGEST is the SHA-256 of its results over CASES generated layouts and values,
odd ones too (widths over 64, too few widths, none), exceptions by their type. Needs the .NET 10 SDK; no game files."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SOURCES = [REPO / t / 'dm/third_party/ryujinx/src/Ryujinx.Common/Utilities/BitUtils.cs' for t in ('', 's2')]
CASES = 400000
DIGEST = '8f3fd068f73be8d222a73afe38d6d9a900e4be47b3f19c030c36f942d57d6403'
ROWS = '''\
1,2/8,32=100000002
255,4294967295/8,32=ffffffffff
511,2/8,32=1ff00000002
1,2,3/4,4,4=123
5/=5
1,7/7,1=9
1,2,3/8,8=IndexOutOfRangeException
/8=IndexOutOfRangeException
201:8,32=0,513
8765432112345678:4,8,12=3,69,1656
5:0,4=0,5
8765432112345678:32,32,8=2013265920,554841174,120
1:=
'''
PROJECT = '''<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>'''
PROGRAM = '''
using System; using System.IO; using System.Linq; using Ryujinx.Common;
static class Program
{
    static ulong s = 0x9E3779B97F4A7C15;
    static ulong Next() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
    static string Try(Func<string> f) { try { return f(); } catch (Exception e) { return e.GetType().Name; } }
    static string Pack(uint[] v, byte[] w) => Try(() => v.PackBitFields(w).ToString("x"));
    static string Unpack(ulong p, byte[] w) => Try(() => string.Join(",", p.UnpackBitFields(w)));
    static T[] List<T>(string t, Func<string, T> f) => t.Length == 0 ? [] : t.Split(',').Select(f).ToArray();
    static void Main(string[] args)
    {
        using var o = new StreamWriter(Console.OpenStandardOutput()) { NewLine = "\\n" };
        foreach (string row in File.ReadAllLines(args[0]))
        {
            string q = row[..row.IndexOf('=')]; int c = q.IndexOf(':');
            if (c < 0) { string[] t = q.Split('/'); o.WriteLine(q + "=" + Pack(List(t[0], uint.Parse), List(t[1], byte.Parse))); }
            else o.WriteLine(q + "=" + Unpack(Convert.ToUInt64(q[..c], 16), List(q[(c + 1)..], byte.Parse)));
        }
        o.WriteLine("--");
        for (int n = int.Parse(args[1]); n > 0; n--)
        {
            int most = (Next() % 4) switch { 0 => 9, 1 => 33, 2 => 65, _ => 256 };
            byte[] w = new byte[Next() % 9]; for (int i = 0; i < w.Length; i++) w[i] = (byte)(Next() % (ulong)most);
            uint[] v = new uint[n % 5 == 0 ? (int)(Next() % 9) : w.Length];
            for (int i = 0; i < v.Length; i++) v[i] = (uint)(Next() >> (int)(32 + Next() % 32));
            o.WriteLine(Pack(v, w) + " " + Unpack(Next(), w));
        }
    }
}
'''


def answers(source, work):
    """→ (the lines for ROWS, the digest of the generated cases) of one BitUtils.cs, compiled on its own"""
    work = Path(work)
    (work / 'fields.csproj').write_text(PROJECT, encoding='utf-8'); (work / 'Program.cs').write_text(PROGRAM, encoding='utf-8')
    (work / 'rows.txt').write_text(ROWS, encoding='utf-8'); shutil.copyfile(source, work / 'BitUtils.cs')
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1')
    b = subprocess.run(['dotnet', 'build', '-c', 'Release', '-v', 'quiet', '-o', 'out'], cwd=work, env=env, capture_output=True, text=True)
    if b.returncode: raise AssertionError(b.stdout + b.stderr)
    r = subprocess.run(['dotnet', 'out/fields.dll', 'rows.txt', str(CASES)], cwd=work, env=env, capture_output=True, check=True)
    rows, cases = r.stdout.split(b'--\n', 1)
    if cases.count(b'\n') != CASES: raise AssertionError('the cases are not all there')
    return rows.decode(), hashlib.sha256(cases).hexdigest()


def sdk():
    if not shutil.which('dotnet'): return False
    r = subprocess.run(['dotnet', '--list-sdks'], capture_output=True, text=True)
    return any(line.startswith('10.') for line in r.stdout.splitlines())


class BitFields(unittest.TestCase):
    def test_both_trees_have_the_same_file(self):
        self.assertEqual(SOURCES[0].read_bytes(), SOURCES[1].read_bytes())

    def test_no_code_under_another_licence(self):
        for s in SOURCES:
            self.assertNotIn('gist.github.com', s.read_text(encoding='utf-8'))
            self.assertFalse((s.parent / 'HexUtils.cs').exists(), 'HexUtils.cs was CPOL code, which the GPL does not allow')

    @unittest.skipUnless(sdk(), 'the .NET 10 SDK is not here')
    def test_the_results_are_the_replaced_code_s(self):
        with tempfile.TemporaryDirectory(prefix='bit_fields_') as d:
            rows, digest = answers(SOURCES[0], d)
        self.assertEqual(rows, ROWS)
        self.assertEqual(digest, DIGEST)


if __name__ == '__main__':
    unittest.main()
