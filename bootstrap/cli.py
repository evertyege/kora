"""CLI entry point for the Kip Stage-0 bootstrap compiler."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Set

from .codegen_c import CodeGenError, generate_c
from .lexer import LexerError, tokenize
from .parser import ParseError, Program, parse_tokens, scan_struct_names


def load_program_with_imports(entry_path: Path) -> Program:
    """Parse entry_path and recursively merge all imported .kora modules.

    Önce tüm modüller taranıp yapı adları toplanır; böylece bir dosya, başka bir dosyada
    tanımlı yapıları tip olarak kullanabilir. Hata mesajlarına dosya adı eklenir.
    """
    visited: Set[Path] = set()
    order: list = []  # (path, tokens) — bağımlılıklar önce
    all_struct_names: Set[str] = set()

    def _scan(path: Path) -> None:
        resolved = path.resolve()
        if resolved in visited:
            return
        visited.add(resolved)
        if not resolved.exists():
            raise RuntimeError(f"İçe aktarılan dosya bulunamadı: '{path}'")
        try:
            tokens = tokenize(resolved.read_text(encoding="utf-8"))
        except LexerError as exc:
            raise LexerError(f"{resolved.name}: {exc}") from None
        all_struct_names.update(scan_struct_names(tokens))
        # içe aktarma yollarını belirlemek için baştaki 'içe_aktar "..."' satırlarına bak
        i = 0
        imports = []
        while i + 1 < len(tokens) and tokens[i].kind == "ICE_AKTAR" and tokens[i + 1].kind == "STRING":
            imports.append(tokens[i + 1].value)
            i += 2
        for imp in imports:
            _scan(resolved.parent / imp)
        order.append((resolved, tokens))

    _scan(entry_path)

    all_structs = []
    all_functions = []
    all_consts = []
    for resolved, tokens in order:
        try:
            prog = parse_tokens(tokens, all_struct_names)
        except ParseError as exc:
            raise ParseError(f"{resolved.name}: {exc}") from None
        all_structs.extend(prog.structs)
        all_consts.extend(prog.consts)
        all_functions.extend(prog.functions)
    return Program([], all_structs, all_functions, all_consts)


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


def build_executable(kora_path: Path, output_path: Path, emit_c_only: bool = False) -> Path:
    program = load_program_with_imports(kora_path)
    c_code = generate_c(program)

    if emit_c_only:
        output_path.write_text(c_code, encoding="utf-8")
        return output_path

    cc = find_c_compiler()
    with tempfile.TemporaryDirectory() as tmpdir:
        c_file = Path(tmpdir) / f"{kora_path.stem}.c"
        c_file.write_text(c_code, encoding="utf-8")
        cmd = [cc, "-std=c99", "-O2", str(c_file), "-o", str(output_path), "-lm"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"C derleme hatası:\n{res.stderr}")
    return output_path


def run_repl() -> int:
    """Interactive Kora REPL that compiles and executes statements via C99."""
    print("Kora Etkileşimli Kabuk (çıkmak için 'çıkış' yazın)")
    history: list[str] = []
    suffix = ".exe" if os.name == "nt" else ""
    while True:
        try:
            line = input("kora> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        if line in ("çıkış", "cikis", "exit", "quit"):
            return 0
        history.append(line)
        snippet = "işlev ana() -> tam {\n" + "\n".join(history) + "\n    döndür 0\n}\n"
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                src = Path(tmpdir) / "repl.kora"
                exe = Path(tmpdir) / f"repl{suffix}"
                src.write_text(snippet, encoding="utf-8")
                build_executable(src, exe, emit_c_only=False)
                subprocess.run([str(exe)])
        except (LexerError, ParseError, CodeGenError, RuntimeError) as exc:
            history.pop()
            print(f"Hata: {exc}", file=sys.stderr)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="kora",
        description="Kora Türkçe Programlama Dili — Aşama 0 Bootstrap Derleyici",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_c = sub.add_parser("c-uret", help="Kora dosyasından C99 kaynak kodu üret")
    p_c.add_argument("dosya", type=Path)
    p_c.add_argument("-o", "--cikti", type=Path, default=None)

    p_build = sub.add_parser("derle", help="Kora dosyasını çalıştırılabilir ikiliye derle")
    p_build.add_argument("dosya", type=Path)
    p_build.add_argument("-o", "--cikti", type=Path, default=None)

    p_run = sub.add_parser("calistir", help="Kora dosyasını derle ve hemen çalıştır")
    p_run.add_argument("dosya", type=Path)

    sub.add_parser("kabuk", help="Etkileşimli Kora kabuğunu (REPL) başlat")

    args = parser.parse_args(argv)
    if args.command == "kabuk":
        return run_repl()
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
