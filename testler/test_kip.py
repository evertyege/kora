"""Unit and end-to-end compiler tests for the Kip Stage-0 bootstrap."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from bootstrap.cli import build_executable, compile_source_to_c
from bootstrap.lexer import LexerError, tokenize
from bootstrap.parser import ParseError


ROOT = Path(__file__).resolve().parent.parent


class KipCompilerTests(unittest.TestCase):
    def _compile_and_run(self, source: str) -> str:
        suffix = ".exe" if os.name == "nt" else ""
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "test.kip"
            exe = Path(tmpdir) / f"test{suffix}"
            src.write_text(source, encoding="utf-8")
            build_executable(src, exe)
            res = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            return res.stdout.strip()

    def test_hello_world(self) -> None:
        out = self._compile_and_run((ROOT / "ornekler" / "merhaba.kip").read_text(encoding="utf-8"))
        self.assertEqual(out, "Merhaba, Dünya!")

    def test_fibonacci(self) -> None:
        out = self._compile_and_run((ROOT / "ornekler" / "fibonacci.kip").read_text(encoding="utf-8"))
        lines = out.splitlines()
        self.assertEqual(len(lines), 11)
        self.assertIn("fib( 10 ) = 55", lines[-1])

    def test_turkish_identifiers_and_conditions(self) -> None:
        out = self._compile_and_run((ROOT / "ornekler" / "dongu_ve_kosul.kip").read_text(encoding="utf-8"))
        lines = out.splitlines()
        self.assertEqual(lines, ["Tek: 1", "Tek: 3", "Tek: 5", "Çiftlerin toplamı: 12"])

    def test_string_equality_and_bool(self) -> None:
        src = """
işlev ana() -> tam {
    değişken dil = "Kip"
    eğer dil == "Kip" ve değil yanlış {
        yazdır(doğru)
    }
    döndür 0
}
"""
        out = self._compile_and_run(src)
        self.assertEqual(out, "doğru")

    def test_lexer_error_on_unterminated_string(self) -> None:
        with self.assertRaises(LexerError):
            tokenize('işlev ana() -> tam { yazdır("merhaba) }')

    def test_parser_error_on_invalid_type(self) -> None:
        tokens = tokenize("işlev ana(x: bilinmeyen) -> tam { döndür 0 }")
        with self.assertRaises(ParseError):
            from bootstrap.parser import parse_tokens

            parse_tokens(tokens)

    def test_c_generation_contains_main(self) -> None:
        c = compile_source_to_c("işlev ana() -> tam { döndür 0 }")
        self.assertIn("int main(", c)

    def test_structs_and_arrays(self) -> None:
        out = self._compile_and_run((ROOT / "ornekler" / "yapi_ve_dizi.kip").read_text(encoding="utf-8"))
        self.assertEqual(out.splitlines(), ["Ege -> 95", "Deniz -> 88"])

    def test_array_indexing_and_mutation(self) -> None:
        src = """
işlev ana() -> tam {
    değişken sayılar: dizi[tam] = [10, 20]
    ekle(sayılar, 30)
    sayılar[1] = 25
    yazdır(sayılar[0] + sayılar[1] + sayılar[2], uzunluk(sayılar))
    döndür 0
}
"""
        self.assertEqual(self._compile_and_run(src), "65 3")

    def test_string_helpers_and_file_io(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            target = (Path(tmpdir) / "deneme.txt").as_posix()
            src = f"""
işlev ana() -> tam {{
    değişken met = "Merhaba" + " " + tam_metne(2026)
    değişken parça = alt_metin(met, 0, 7)
    değişken ok = dosya_yaz("{target}", met)
    değişken okunan = dosya_oku("{target}")
    yazdır(ok, parça, karakter(met, 0), uzunluk(okunan))
    döndür 0
}}
"""
            self.assertEqual(self._compile_and_run(src), "doğru Merhaba M 12")

    def test_self_hosting_fixpoint(self) -> None:
        """Stage 1 (kip1) -> Stage 2 (kip2) -> Stage 3 (kip3) must reach a byte-for-byte C99 fixpoint."""
        suffix = ".exe" if os.name == "nt" else ""
        compiler_src = ROOT / "derleyici" / "kip_derleyici.kip"
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            kip1 = tmp / f"kip1{suffix}"
            kip2_c = tmp / "kip2.c"
            kip2 = tmp / f"kip2{suffix}"
            kip3_c = tmp / "kip3.c"

            build_executable(compiler_src, kip1)

            res1 = subprocess.run([str(kip1), str(compiler_src), str(kip2_c)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res1.returncode, 0, msg=res1.stderr)

            cc = subprocess.run(["gcc", "-std=c99", "-O2", str(kip2_c), "-o", str(kip2)], capture_output=True, text=True)
            self.assertEqual(cc.returncode, 0, msg=cc.stderr)

            res2 = subprocess.run([str(kip2), str(compiler_src), str(kip3_c)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res2.returncode, 0, msg=res2.stderr)

            self.assertEqual(kip2_c.read_bytes(), kip3_c.read_bytes())

            sample_c = tmp / "sample.c"
            sample_exe = tmp / f"sample{suffix}"
            res3 = subprocess.run([str(kip2), str(ROOT / "ornekler" / "yapi_ve_dizi.kip"), str(sample_c)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res3.returncode, 0, msg=res3.stderr)
            cc2 = subprocess.run(["gcc", "-std=c99", "-O2", str(sample_c), "-o", str(sample_exe)], capture_output=True, text=True)
            self.assertEqual(cc2.returncode, 0, msg=cc2.stderr)
            run_sample = subprocess.run([str(sample_exe)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run_sample.returncode, 0)
            self.assertEqual(run_sample.stdout.strip().splitlines(), ["Ege -> 95", "Deniz -> 88"])


if __name__ == "__main__":
    unittest.main()
