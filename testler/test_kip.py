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
        self.assertIn("int main(void)", c)


if __name__ == "__main__":
    unittest.main()
