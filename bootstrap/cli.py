"""CLI entry point for the Kip Stage-0 bootstrap compiler."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .codegen_c import CodeGenError, generate_c
from .lexer import LexerError, tokenize
from .parser import ParseError, parse_tokens


def compile_source_to_c(source: str) -> str:
    tokens = tokenize(source)
    program = parse_tokens(tokens)
    return generate_c(program)


def find_c_compiler() -> str:
    for candidate in ("gcc", "clang", "cc"):
        found = shutil.which(candidate)
        if found:
            return found
    raise RuntimeError("C derleyicisi bulunamadı (gcc, clang veya cc PATH içinde olmalı).")


def build_executable(kip_path: Path, output_path: Path, emit_c_only: bool = False) -> Path:
    source = kip_path.read_text(encoding="utf-8")
    c_code = compile_source_to_c(source)

    if emit_c_only:
        output_path.write_text(c_code, encoding="utf-8")
        return output_path

    cc = find_c_compiler()
    with tempfile.TemporaryDirectory() as tmpdir:
        c_file = Path(tmpdir) / f"{kip_path.stem}.c"
        c_file.write_text(c_code, encoding="utf-8")
        cmd = [cc, "-std=c99", "-O2", str(c_file), "-o", str(output_path)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"C derleme hatası:\n{res.stderr}")
    return output_path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="kip",
        description="Kip Türkçe Programlama Dili — Aşama 0 Bootstrap Derleyici",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_c = sub.add_parser("c-uret", help="Kip dosyasından C99 kaynak kodu üret")
    p_c.add_argument("dosya", type=Path)
    p_c.add_argument("-o", "--cikti", type=Path, default=None)

    p_build = sub.add_parser("derle", help="Kip dosyasını çalıştırılabilir ikiliye derle")
    p_build.add_argument("dosya", type=Path)
    p_build.add_argument("-o", "--cikti", type=Path, default=None)

    p_run = sub.add_parser("calistir", help="Kip dosyasını derle ve hemen çalıştır")
    p_run.add_argument("dosya", type=Path)

    args = parser.parse_args(argv)
    src_path: Path = args.dosya
    if not src_path.exists():
        print(f"Hata: '{src_path}' dosyası bulunamadı.", file=sys.stderr)
        return 1

    try:
        if args.command == "c-uret":
            out = args.cikti or src_path.with_suffix(".c")
            build_executable(src_path, out, emit_c_only=True)
            print(f"C kodu üretildi: {out}")
            return 0

        if args.command == "derle":
            suffix = ".exe" if os.name == "nt" else ""
            out = args.cikti or src_path.with_suffix(suffix)
            build_executable(src_path, out, emit_c_only=False)
            print(f"Derlendi: {out}")
            return 0

        if args.command == "calistir":
            suffix = ".exe" if os.name == "nt" else ""
            with tempfile.TemporaryDirectory() as tmpdir:
                exe = Path(tmpdir) / f"{src_path.stem}{suffix}"
                build_executable(src_path, exe, emit_c_only=False)
                run_res = subprocess.run([str(exe)])
                return run_res.returncode

    except (LexerError, ParseError, CodeGenError, RuntimeError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
