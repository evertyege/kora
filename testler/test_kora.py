"""Unit and end-to-end compiler tests for the Kora programming language."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from bootstrap.cli import build_executable, compile_source_to_c
from bootstrap.codegen_c import CodeGenError
from bootstrap.lexer import LexerError, tokenize
from bootstrap.parser import ParseError, parse_tokens


ROOT = Path(__file__).resolve().parent.parent


class KoraCompilerTests(unittest.TestCase):
    def _compile_and_run(self, source: str) -> str:
        suffix = ".exe" if os.name == "nt" else ""
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "test.kora"
            exe = Path(tmpdir) / f"test{suffix}"
            src.write_text(source, encoding="utf-8")
            build_executable(src, exe)
            res = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            return res.stdout.strip()

    def _compile_file_and_run(self, kora_file: Path) -> str:
        suffix = ".exe" if os.name == "nt" else ""
        with tempfile.TemporaryDirectory() as tmpdir:
            exe = Path(tmpdir) / f"{kora_file.stem}{suffix}"
            build_executable(kora_file, exe)
            res = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            return res.stdout.strip()

    def test_hello_world(self) -> None:
        out = self._compile_file_and_run(ROOT / "ornekler" / "merhaba.kora")
        self.assertEqual(out, "Merhaba, Dünya!")

    def test_fibonacci(self) -> None:
        out = self._compile_file_and_run(ROOT / "ornekler" / "fibonacci.kora")
        lines = out.splitlines()
        self.assertEqual(len(lines), 11)
        self.assertIn("fib( 10 ) = 55", lines[-1])

    def test_turkish_identifiers_and_conditions(self) -> None:
        out = self._compile_file_and_run(ROOT / "ornekler" / "dongu_ve_kosul.kora")
        self.assertEqual(out.splitlines(), ["Tek: 1", "Tek: 3", "Tek: 5", "Çiftlerin toplamı: 12"])

    def test_structs_and_arrays(self) -> None:
        out = self._compile_file_and_run(ROOT / "ornekler" / "yapi_ve_dizi.kora")
        self.assertEqual(out.splitlines(), ["Ege -> 95", "Deniz -> 88"])

    def test_module_imports_and_stdlib(self) -> None:
        out = self._compile_file_and_run(ROOT / "ornekler" / "modul_ornegi.kora")
        self.assertEqual(
            out.splitlines(),
            ["2^10 = 1024", "EBOB(48, 18) = 6", "İçerir mi: doğru", "*****"],
        )

    def test_prime_sieve_and_array_stdlib(self) -> None:
        out = self._compile_file_and_run(ROOT / "ornekler" / "asal_sayilar.kora")
        self.assertEqual(
            out.splitlines(),
            ["Asal adedi: 10", "Toplam: 129", "En büyük: 29", "17 asal mı: doğru"],
        )

    def test_for_range_break_continue_and_conversion(self) -> None:
        src = """
işlev ana() -> tam {
    değişken top = 0
    için i = 0 .. 10 {
        eğer i == 2 { devam }
        eğer i == 5 { kır }
        top = top + i
    }
    değişken sayi = metin_tam_sayiya("42") + 8
    yazdır(top, sayi)
    döndür 0
}
"""
        self.assertEqual(self._compile_and_run(src), "8 50")

    def test_gcode_and_ascii_stl_example(self) -> None:
        out = self._compile_file_and_run(ROOT / "ornekler" / "gcode_ve_stl.kora")
        self.assertEqual(
            out.splitlines(),
            [
                "G1 X12.500 Y4.250 Z0.200",
                "Hipotenüs: 13.203",
                "Katmanlar: 7 6",
                "cos(0): 1.0 sin(0): 0.0",
            ],
        )

    def test_binary_file_read_preserves_null_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bin_path = Path(tmpdir) / "binary_stl_mock.bin"
            bin_path.write_bytes(b"\x00\x01\x00\xffKORA\x00\x2a")
            target = bin_path.as_posix()
            src = f"""
işlev ana() -> tam {{
    değişken baytlar = dosya_bayt_oku("{target}")
    yazdır(uzunluk(baytlar), baytlar[0], baytlar[2], baytlar[3], baytlar[9])
    döndür 0
}}
"""
            self.assertEqual(self._compile_and_run(src), "10 0 0 255 42")

    def test_string_equality_and_bool(self) -> None:
        src = """
işlev ana() -> tam {
    değişken dil = "Kora"
    eğer dil == "Kora" ve değil yanlış {
        yazdır(doğru)
    }
    döndür 0
}
"""
        self.assertEqual(self._compile_and_run(src), "doğru")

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

    def test_lexer_error_on_unterminated_string(self) -> None:
        with self.assertRaises(LexerError):
            tokenize('işlev ana() -> tam { yazdır("merhaba) }')

    def test_parser_error_on_invalid_type(self) -> None:
        tokens = tokenize("işlev ana(x: bilinmeyen) -> tam { döndür 0 }")
        with self.assertRaises(ParseError):
            parse_tokens(tokens)

    def test_c_generation_contains_main(self) -> None:
        c = compile_source_to_c("işlev ana() -> tam { döndür 0 }")
        self.assertIn("int main(", c)

    # --- v0.4 ---

    V04_BEKLENEN = [
        "5 16",
        "1 2",
        "Kora 1 3",
        "7 0",
        "2 2 4",
        "3 -3 3 3.5",
        "3.1416 1024 3.14159",
        "0.5463 1.5708 0.0",
    ]

    def test_v04_ozellikleri(self) -> None:
        out = self._compile_file_and_run(ROOT / "ornekler" / "v04_ozellikleri.kora")
        self.assertEqual(out.splitlines(), self.V04_BEKLENEN)

    def test_diziler_referans_tipidir(self) -> None:
        out = self._compile_and_run(
            "işlev f(d: dizi[tam]) -> hiç { ekle(d, 1) }\n"
            "işlev ana() -> tam {\n"
            "    değişken a: dizi[tam] = []\n"
            "    değişken b = a\n"
            "    f(a)\n    f(b)\n"
            "    yazdır(uzunluk(a), uzunluk(b))\n"
            "    döndür 0\n}\n"
        )
        self.assertEqual(out, "2 2")

    def test_yapi_alanindaki_bos_dizi_otomatik_baslar(self) -> None:
        out = self._compile_and_run(
            "yapı K { a: dizi[tam], ad: metin }\n"
            "işlev ana() -> tam {\n"
            "    değişken k = K { ad: \"x\" }\n"
            "    ekle(k.a, 5)\n"
            "    yazdır(uzunluk(k.a), k.a[0])\n"
            "    döndür 0\n}\n"
        )
        self.assertEqual(out, "1 5")

    def test_dosya_ekle_ve_var_mi(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            yol = (Path(tmpdir) / "o.txt").as_posix()
            out = self._compile_and_run(
                f'işlev ana() -> tam {{\n'
                f'    yazdır(dosya_var_mi("{yol}"))\n'
                f'    dosya_yaz("{yol}", "a\\n")\n'
                f'    dosya_ekle("{yol}", "b\\n")\n'
                f'    yazdır(dosya_var_mi("{yol}"), uzunluk(dosya_oku("{yol}")))\n'
                f'    döndür 0\n}}\n'
            )
        self.assertEqual(out.splitlines(), ["yanlış", "doğru 4"])

    def test_sabit_degistirilemez(self) -> None:
        with self.assertRaises(CodeGenError):
            self._compile_and_run("sabit A: tam = 1\nişlev ana() -> tam {\n    A = 2\n    döndür 0\n}\n")

    def test_yerlesik_ad_kullanilamaz(self) -> None:
        with self.assertRaises(CodeGenError):
            compile_source_to_c("işlev sin(x: ondalık) -> ondalık { döndür x }\nişlev ana() -> tam { döndür 0 }\n")

    def test_argüman_sayisi_kontrolu(self) -> None:
        with self.assertRaises(CodeGenError):
            compile_source_to_c("işlev f(a: tam) -> tam { döndür a }\nişlev ana() -> tam { yazdır(f(1, 2))\n döndür 0 }\n")

    def test_hata_mesajinda_dosya_adi(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            (tmp / "kotu.kora").write_text("işlev f( {\n", encoding="utf-8")
            (tmp / "ana.kora").write_text('içe_aktar "kotu.kora"\nişlev ana() -> tam { döndür 0 }\n', encoding="utf-8")
            with self.assertRaises(ParseError) as ctx:
                build_executable(tmp / "ana.kora", tmp / "x")
            self.assertIn("kotu.kora", str(ctx.exception))

    def test_standart_kutuphane_v04(self) -> None:
        kut = (ROOT / "kutuphane").as_posix()
        out = self._compile_and_run(
            f'içe_aktar "{kut}/matematik.kora"\n'
            f'içe_aktar "{kut}/metin.kora"\n'
            f'içe_aktar "{kut}/dizi.kora"\n'
            "işlev ana() -> tam {\n"
            '    yazdır(okek(4, 6), faktoriyel(5), asal_mi(97), asal_mi(91))\n'
            '    yazdır("[" + kirp("  a b \\n") + "]", baslar_mi("kora", "ko"), biter_mi("kora", "ra"))\n'
            '    yazdır(degistir("a-b-c", "-", "+"), kucuk_harf("KoRa"), buyuk_harf("kOra"), tersle("abc"))\n'
            "    değişken s = dizi_sirala([5, 2, 9, 1, 5, 0])\n"
            "    yazdır(s[0], s[1], s[5], dizi_toplam(s))\n"
            "    döndür 0\n}\n"
        )
        self.assertEqual(
            out.splitlines(),
            ["12 120 doğru yanlış", "[a b] doğru doğru", "a+b+c kora KORA cba", "0 1 9 22"],
        )

    def test_self_hosting_fixpoint_modules_and_diagnostics(self) -> None:
        """Stage 1 (kora1) -> Stage 2 (kora2) -> Stage 3 (kora3) fixpoint, module compilation, and error reporting."""
        suffix = ".exe" if os.name == "nt" else ""
        compiler_src = ROOT / "derleyici" / "kora_derleyici.kora"
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            kora1 = tmp / f"kora1{suffix}"
            kora2_c = tmp / "kora2.c"
            kora2 = tmp / f"kora2{suffix}"
            kora3_c = tmp / "kora3.c"

            build_executable(compiler_src, kora1)

            res1 = subprocess.run([str(kora1), str(compiler_src), str(kora2_c)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res1.returncode, 0, msg=res1.stdout + res1.stderr)

            cc = subprocess.run(["gcc", "-std=c99", "-O2", str(kora2_c), "-o", str(kora2), "-lm"], capture_output=True, text=True)
            self.assertEqual(cc.returncode, 0, msg=cc.stderr)

            res2 = subprocess.run([str(kora2), str(compiler_src), str(kip3_c := kora3_c)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res2.returncode, 0, msg=res2.stdout + res2.stderr)

            # Byte-for-byte fixpoint verification
            self.assertEqual(kora2_c.read_bytes(), kip3_c.read_bytes())

            # Self-hosted kora2 compiles multi-file module example
            mod_c = tmp / "modul.c"
            mod_exe = tmp / f"modul{suffix}"
            res_mod = subprocess.run([str(kora2), str(ROOT / "ornekler" / "modul_ornegi.kora"), str(mod_c)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res_mod.returncode, 0, msg=res_mod.stdout + res_mod.stderr)
            cc_mod = subprocess.run(["gcc", "-std=c99", "-O2", str(mod_c), "-o", str(mod_exe), "-lm"], capture_output=True, text=True)
            self.assertEqual(cc_mod.returncode, 0, msg=cc_mod.stderr)
            run_mod = subprocess.run([str(mod_exe)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run_mod.returncode, 0)
            self.assertEqual(
                run_mod.stdout.strip().splitlines(),
                ["2^10 = 1024", "EBOB(48, 18) = 6", "İçerir mi: doğru", "*****"],
            )

            # v0.4 özellik paritesi: kendi kendini derleyen kora2 de aynı çıktıyı üretmeli
            v4_c = tmp / "v04.c"
            v4_exe = tmp / f"v04{suffix}"
            res_v4 = subprocess.run([str(kora2), str(ROOT / "ornekler" / "v04_ozellikleri.kora"), str(v4_c)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res_v4.returncode, 0, msg=res_v4.stdout + res_v4.stderr)
            cc_v4 = subprocess.run(["gcc", "-std=c99", "-O2", "-Wall", str(v4_c), "-o", str(v4_exe), "-lm"], capture_output=True, text=True)
            self.assertEqual(cc_v4.returncode, 0, msg=cc_v4.stderr)
            run_v4 = subprocess.run([str(v4_exe)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run_v4.stdout.splitlines(), self.V04_BEKLENEN)

            # Self-hosted kora2 compiles G-code & ASCII STL example with math + split + float formatting
            gc_c = tmp / "gcode.c"
            gc_exe = tmp / f"gcode{suffix}"
            res_gc = subprocess.run([str(kora2), str(ROOT / "ornekler" / "gcode_ve_stl.kora"), str(gc_c)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res_gc.returncode, 0, msg=res_gc.stdout + res_gc.stderr)
            cc_gc = subprocess.run(["gcc", "-std=c99", "-O2", str(gc_c), "-o", str(gc_exe), "-lm"], capture_output=True, text=True)
            self.assertEqual(cc_gc.returncode, 0, msg=cc_gc.stderr)
            run_gc = subprocess.run([str(gc_exe)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run_gc.returncode, 0)
            self.assertEqual(
                run_gc.stdout.strip().splitlines(),
                ["G1 X12.500 Y4.250 Z0.200", "Hipotenüs: 13.203", "Katmanlar: 7 6", "cos(0): 1.0 sin(0): 0.0"],
            )

            # Self-hosted kora2 reports line/column on syntax error
            bad_kora = tmp / "hatali.kora"
            bad_kora.write_text("işlev ana() -> tam {\n  değişken x = @\n  döndür 0\n}\n", encoding="utf-8")
            res_bad = subprocess.run([str(kora2), str(bad_kora), str(tmp / "bad.c")], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(res_bad.returncode, 0)
            self.assertIn("Satır 2", res_bad.stdout)


if __name__ == "__main__":
    unittest.main()
