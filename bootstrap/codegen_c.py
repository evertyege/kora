"""C99 code generator for the Kip language (Stage 0.5: structs, arrays, strings, file IO)."""

from typing import Dict, List, Optional, Set

from .parser import (
    ArrayLit,
    ConstDecl,
    AssignStmt,
    BinaryExpr,
    BoolLit,
    BreakStmt,
    CallExpr,
    ContinueStmt,
    Expr,
    ExprStmt,
    FieldExpr,
    FloatLit,
    ForRangeStmt,
    FunctionDecl,
    IfStmt,
    IndexExpr,
    IntLit,
    Program,
    ReturnStmt,
    Stmt,
    StringLit,
    StructDecl,
    StructLit,
    TargetAssignStmt,
    UnaryExpr,
    VarDecl,
    VarExpr,
    WhileStmt,
)


BUILTIN_TYPE_MAP = {
    "tam": "int64_t",
    "ondalık": "double",
    "metin": "const char*",
    "mantık": "bool",
    "hiç": "void",
}

BUILTIN_FN_RETURNS = {
    "yazdır": "hiç",
    "uzunluk": "tam",
    "bayt_kodu": "tam",
    "karakter": "metin",
    "alt_metin": "metin",
    "metin_birlestir": "metin",
    "tam_metne": "metin",
    "metin_tam_sayiya": "tam",
    "metin_ondaliga": "ondalık",
    "ondalik_metne": "metin",
    "karekok": "ondalık",
    "sin": "ondalık",
    "cos": "ondalık",
    "tavan": "ondalık",
    "taban": "ondalık",
    "bol": "dizi[metin]",
    "dosya_oku": "metin",
    "dosya_bayt_oku": "dizi[tam]",
    "dosya_yaz": "mantık",
    "arguman_sayisi": "tam",
    "arguman": "metin",
    "ekle": "hiç",
    "tama": "tam",
    "ondaliga": "ondalık",
    "yuvarla": "tam",
    "tan": "ondalık",
    "asin": "ondalık",
    "acos": "ondalık",
    "atan2": "ondalık",
    "kuvvet": "ondalık",
    "dosya_ekle": "mantık",
    "dosya_var_mi": "mantık",
    "girdi_oku": "metin",
    "cikis": "hiç",
    "rastgele": "tam",
}

_TR_MAP = str.maketrans(
    {
        "ç": "_c",
        "Ç": "_C",
        "ğ": "_g",
        "Ğ": "_G",
        "ı": "_i",
        "İ": "_I",
        "ö": "_o",
        "Ö": "_O",
        "ş": "_s",
        "Ş": "_S",
        "ü": "_u",
        "Ü": "_U",
    }
)


class CodeGenError(Exception):
    """Raised when semantic or type errors are encountered during C generation."""


def mangle(name: str) -> str:
    """Convert any UTF-8 Kip identifier into a safe C99 identifier."""
    mapped = name.translate(_TR_MAP)
    safe = "".join(ch if ch.isascii() and (ch.isalnum() or ch == "_") else f"_u{ord(ch):x}" for ch in mapped)
    return f"kip_{safe}"


def is_array_type(kip_type: str) -> bool:
    return kip_type.startswith("dizi[") and kip_type.endswith("]")


def array_elem_type(kip_type: str) -> str:
    return kip_type[5:-1]


def array_c_name(elem_kip_type: str) -> str:
    if is_array_type(elem_kip_type):
        return f"kip_dizi_{array_c_name(array_elem_type(elem_kip_type))}"
    return f"kip_dizi_{mangle(elem_kip_type)}"


def _escape_c_string(s: str) -> str:
    out: List[str] = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


class CCodeGenerator:
    def __init__(self, program: Program) -> None:
        self.program = program
        self.structs: Dict[str, StructDecl] = {s.name: s for s in program.structs}
        self.fn_return_types: Dict[str, str] = {fn.name: fn.return_type for fn in program.functions}
        self.fn_param_types: Dict[str, List[str]] = {fn.name: [p.type_name for p in fn.params] for fn in program.functions}
        self.consts: Dict[str, ConstDecl] = {c.name: c for c in getattr(program, "consts", [])}
        self.cur_ret: str = "hiç"
        self._scan_env: Dict[str, str] = {}
        self.array_elem_types: List[str] = []
        self._seen_array_elems: Set[str] = set()
        self.lines: List[str] = []
        self.indent = 0
        self._tmp_counter = 0

    def _next_tmp(self) -> str:
        self._tmp_counter += 1
        return f"_kip_tmp_{self._tmp_counter}"

    def _emit(self, line: str = "") -> None:
        if line:
            self.lines.append("    " * self.indent + line)
        else:
            self.lines.append("")

    def _c_type(self, kip_type: str) -> str:
        if kip_type in BUILTIN_TYPE_MAP:
            return BUILTIN_TYPE_MAP[kip_type]
        if kip_type in self.structs:
            return mangle(kip_type)
        if is_array_type(kip_type):
            elem = array_elem_type(kip_type)
            self._register_array_type(elem)
            return array_c_name(elem) + "*"
        raise CodeGenError(f"Bilinmeyen tip: '{kip_type}'")

    def _base_env(self) -> Dict[str, str]:
        return {c.name: c.type_name for c in self.consts.values()}

    def _register_array_type(self, elem_type: str) -> None:
        if is_array_type(elem_type):
            self._register_array_type(array_elem_type(elem_type))
        if elem_type not in self._seen_array_elems:
            self._seen_array_elems.add(elem_type)
            self.array_elem_types.append(elem_type)

    def _collect_array_types(self) -> None:
        for s in self.program.structs:
            for f in s.fields:
                if is_array_type(f.type_name):
                    self._register_array_type(array_elem_type(f.type_name))
        for c in self.consts.values():
            if is_array_type(c.type_name):
                raise CodeGenError(f"Sabit '{c.name}' dizi tipinde olamaz")
        for fn in self.program.functions:
            for p in fn.params:
                if is_array_type(p.type_name):
                    self._register_array_type(array_elem_type(p.type_name))
            if is_array_type(fn.return_type):
                self._register_array_type(array_elem_type(fn.return_type))
            scan_env = self._base_env()
            scan_env.update({p.name: p.type_name for p in fn.params})
            self._scan_env = scan_env
            self._scan_stmts_for_arrays(fn.body, scan_env)

    def _scan_stmts_for_arrays(self, stmts: List[Stmt], env: Dict[str, str]) -> None:
        for stmt in stmts:
            if isinstance(stmt, ExprStmt):
                self._scan_expr_for_arrays(stmt.expr)
            elif isinstance(stmt, VarDecl):
                t = stmt.type_name or self._infer_type(stmt.value, env)
                env[stmt.name] = t
                if is_array_type(t):
                    self._register_array_type(array_elem_type(t))
                self._scan_expr_for_arrays(stmt.value)
            elif isinstance(stmt, AssignStmt):
                self._scan_expr_for_arrays(stmt.value)
            elif isinstance(stmt, TargetAssignStmt):
                self._scan_expr_for_arrays(stmt.target)
                self._scan_expr_for_arrays(stmt.value)
            elif isinstance(stmt, ReturnStmt):
                if stmt.value is not None:
                    self._scan_expr_for_arrays(stmt.value)
            elif isinstance(stmt, IfStmt):
                self._scan_expr_for_arrays(stmt.condition)
                self._scan_stmts_for_arrays(stmt.then_body, dict(env))
                if stmt.else_body:
                    self._scan_stmts_for_arrays(stmt.else_body, dict(env))
            elif isinstance(stmt, WhileStmt):
                self._scan_expr_for_arrays(stmt.condition)
                self._scan_stmts_for_arrays(stmt.body, dict(env))
            elif isinstance(stmt, ForRangeStmt):
                self._scan_expr_for_arrays(stmt.start)
                self._scan_expr_for_arrays(stmt.end)
                sub_env = dict(env)
                sub_env[stmt.var_name] = "tam"
                self._scan_stmts_for_arrays(stmt.body, sub_env)

    def _scan_expr_for_arrays(self, expr: Expr) -> None:
        if isinstance(expr, ArrayLit):
            for e in expr.elements:
                self._scan_expr_for_arrays(e)
            if expr.elements:
                try:
                    self._register_array_type(self._infer_type(expr.elements[0], self._scan_env))
                except CodeGenError:
                    pass
        elif isinstance(expr, StructLit):
            for _, e in expr.fields:
                self._scan_expr_for_arrays(e)
        elif isinstance(expr, FieldExpr):
            self._scan_expr_for_arrays(expr.target)
        elif isinstance(expr, CallExpr):
            if expr.callee == "bol":
                self._register_array_type("metin")
            elif expr.callee == "dosya_bayt_oku":
                self._register_array_type("tam")
            for a in expr.args:
                self._scan_expr_for_arrays(a)
        elif isinstance(expr, BinaryExpr):
            self._scan_expr_for_arrays(expr.left)
            self._scan_expr_for_arrays(expr.right)
        elif isinstance(expr, UnaryExpr):
            self._scan_expr_for_arrays(expr.operand)
        elif isinstance(expr, IndexExpr):
            self._scan_expr_for_arrays(expr.target)
            self._scan_expr_for_arrays(expr.index)

    def _emit_runtime_helpers(self) -> None:
        self._emit("static int kip_argc = 0;")
        self._emit("static char** kip_argv = NULL;")
        self._emit("")
        self._emit("static const char* kip_rt_birlestir(const char* a, const char* b) {")
        self._emit("    size_t la = strlen(a), lb = strlen(b);")
        self._emit("    char* buf = (char*)malloc(la + lb + 1);")
        self._emit("    memcpy(buf, a, la);")
        self._emit("    memcpy(buf + la, b, lb + 1);")
        self._emit("    return buf;")
        self._emit("}")
        self._emit("")
        self._emit("static int64_t kip_rt_bayt_kodu(const char* s, int64_t i) {")
        self._emit("    int64_t len = (int64_t)strlen(s);")
        self._emit("    if (i < 0 || i >= len) return -1;")
        self._emit("    return (int64_t)(unsigned char)s[i];")
        self._emit("}")
        self._emit("")
        self._emit("static const char* kip_rt_karakter(const char* s, int64_t i) {")
        self._emit("    int64_t len = (int64_t)strlen(s);")
        self._emit('    if (i < 0 || i >= len) return "";')
        self._emit("    char* buf = (char*)malloc(2);")
        self._emit("    buf[0] = s[i]; buf[1] = '\\0';")
        self._emit("    return buf;")
        self._emit("}")
        self._emit("")
        self._emit("static const char* kip_rt_alt_metin(const char* s, int64_t bas, int64_t son) {")
        self._emit("    int64_t len = (int64_t)strlen(s);")
        self._emit("    if (bas < 0) bas = 0;")
        self._emit("    if (son > len) son = len;")
        self._emit('    if (bas >= son) return "";')
        self._emit("    size_t n = (size_t)(son - bas);")
        self._emit("    char* buf = (char*)malloc(n + 1);")
        self._emit("    memcpy(buf, s + bas, n);")
        self._emit("    buf[n] = '\\0';")
        self._emit("    return buf;")
        self._emit("}")
        self._emit("")
        self._emit("static const char* kip_rt_tam_metne(int64_t n) {")
        self._emit("    char* buf = (char*)malloc(32);")
        self._emit('    snprintf(buf, 32, "%lld", (long long)n);')
        self._emit("    return buf;")
        self._emit("}")
        self._emit("")
        self._emit("static int64_t kip_rt_metin_tam_sayiya(const char* s) {")
        self._emit("    return (int64_t)strtoll(s, NULL, 10);")
        self._emit("}")
        self._emit("")
        self._emit("static double kip_rt_metin_ondaliga(const char* s) {")
        self._emit("    return strtod(s, NULL);")
        self._emit("}")
        self._emit("")
        self._emit("static const char* kip_rt_ondalik_metne(double x, int64_t basamak) {")
        self._emit("    if (basamak < 0) basamak = 0;")
        self._emit("    if (basamak > 15) basamak = 15;")
        self._emit("    char* buf = (char*)malloc(64);")
        self._emit('    snprintf(buf, 64, "%.*f", (int)basamak, x);')
        self._emit("    return buf;")
        self._emit("}")
        self._emit("")
        self._emit("static const char* kip_rt_dosya_oku(const char* yol) {")
        self._emit('    FILE* f = fopen(yol, "rb");')
        self._emit('    if (!f) return "";')
        self._emit("    fseek(f, 0, SEEK_END);")
        self._emit("    long sz = ftell(f);")
        self._emit("    fseek(f, 0, SEEK_SET);")
        self._emit("    if (sz < 0) { fclose(f); return \"\"; }")
        self._emit("    char* buf = (char*)malloc((size_t)sz + 1);")
        self._emit("    size_t rd = fread(buf, 1, (size_t)sz, f);")
        self._emit("    buf[rd] = '\\0';")
        self._emit("    fclose(f);")
        self._emit("    return buf;")
        self._emit("}")
        self._emit("")
        self._emit("static bool kip_rt_dosya_yaz(const char* yol, const char* icerik) {")
        self._emit('    FILE* f = fopen(yol, "wb");')
        self._emit("    if (!f) return false;")
        self._emit("    size_t n = strlen(icerik);")
        self._emit("    size_t wr = fwrite(icerik, 1, n, f);")
        self._emit("    fclose(f);")
        self._emit("    return wr == n;")
        self._emit("}")
        self._emit("")
        self._emit("static bool kip_rt_dosya_ekle(const char* yol, const char* icerik) {")
        self._emit('    FILE* f = fopen(yol, "ab");')
        self._emit("    if (!f) return false;")
        self._emit("    size_t n = strlen(icerik);")
        self._emit("    size_t wr = fwrite(icerik, 1, n, f);")
        self._emit("    fclose(f);")
        self._emit("    return wr == n;")
        self._emit("}")
        self._emit("")
        self._emit("static bool kip_rt_dosya_var_mi(const char* yol) {")
        self._emit('    FILE* f = fopen(yol, "rb");')
        self._emit("    if (!f) return false;")
        self._emit("    fclose(f);")
        self._emit("    return true;")
        self._emit("}")
        self._emit("")
        self._emit("static const char* kip_rt_girdi_oku(void) {")
        self._emit("    size_t cap = 128, len = 0;")
        self._emit("    char* buf = (char*)malloc(cap);")
        self._emit("    int c;")
        self._emit("    while ((c = fgetc(stdin)) != EOF && c != '\\n') {")
        self._emit("        if (c == '\\r') continue;")
        self._emit("        if (len + 1 >= cap) { cap *= 2; buf = (char*)realloc(buf, cap); }")
        self._emit("        buf[len++] = (char)c;")
        self._emit("    }")
        self._emit("    buf[len] = '\\0';")
        self._emit("    return buf;")
        self._emit("}")
        self._emit("")
        self._emit("static int64_t kip_rt_rastgele(int64_t n) {")
        self._emit("    static int tohum = 0;")
        self._emit("    if (!tohum) { srand((unsigned)time(NULL)); tohum = 1; }")
        self._emit("    if (n <= 0) return 0;")
        self._emit("    return (int64_t)(((uint64_t)rand() * 32768u + (uint64_t)rand()) % (uint64_t)n);")
        self._emit("}")
        self._emit("")
        self._emit("static int64_t kip_rt_arguman_sayisi(void) { return (int64_t)kip_argc; }")
        self._emit("static const char* kip_rt_arguman(int64_t i) {")
        self._emit('    if (i < 0 || i >= (int64_t)kip_argc) return "";')
        self._emit("    return kip_argv[i];")
        self._emit("}")
        self._emit("")

    def _emit_array_type(self, elem_type: str) -> None:
        c_elem = self._c_type(elem_type)
        arr_t = array_c_name(elem_type)
        self._emit(f"struct {arr_t} {{ {c_elem}* veri; int64_t uzunluk; int64_t kapasite; }};")
        self._emit(f"static {arr_t}* {arr_t}_yeni(void) {{")
        self._emit(f"    return ({arr_t}*)calloc(1, sizeof({arr_t}));")
        self._emit("}")
        self._emit(f"static void {arr_t}_ekle({arr_t}* d, {c_elem} val) {{")
        self._emit("    if (d->uzunluk >= d->kapasite) {")
        self._emit("        int64_t yeni = d->kapasite == 0 ? 4 : d->kapasite * 2;")
        self._emit(f"        d->veri = ({c_elem}*)realloc(d->veri, (size_t)yeni * sizeof({c_elem}));")
        self._emit("        d->kapasite = yeni;")
        self._emit("    }")
        self._emit("    d->veri[d->uzunluk++] = val;")
        self._emit("}")
        self._emit(f"static {arr_t}* {arr_t}_dolu(int64_t n, {c_elem}* v) {{")
        self._emit(f"    {arr_t}* d = {arr_t}_yeni();")
        self._emit(f"    for (int64_t i = 0; i < n; i++) {arr_t}_ekle(d, v[i]);")
        self._emit("    return d;")
        self._emit("}")
        self._emit("")
        if elem_type == "metin":
            self._emit("static kip_dizi_kip_metin* kip_rt_bol(const char* s, const char* ayrac) {")
            self._emit("    kip_dizi_kip_metin* d = kip_dizi_kip_metin_yeni();")
            self._emit("    size_t alen = strlen(ayrac);")
            self._emit('    if (alen == 0) { kip_dizi_kip_metin_ekle(d, s); return d; }')
            self._emit("    const char* p = s;")
            self._emit("    while (1) {")
            self._emit("        const char* found = strstr(p, ayrac);")
            self._emit("        if (!found) {")
            self._emit("            size_t rem = strlen(p);")
            self._emit("            char* part = (char*)malloc(rem + 1);")
            self._emit("            memcpy(part, p, rem + 1);")
            self._emit("            kip_dizi_kip_metin_ekle(d, part);")
            self._emit("            break;")
            self._emit("        }")
            self._emit("        size_t len = (size_t)(found - p);")
            self._emit("        char* part = (char*)malloc(len + 1);")
            self._emit("        memcpy(part, p, len); part[len] = '\\0';")
            self._emit("        kip_dizi_kip_metin_ekle(d, part);")
            self._emit("        p = found + alen;")
            self._emit("    }")
            self._emit("    return d;")
            self._emit("}")
            self._emit("")
        elif elem_type == "tam":
            self._emit("static kip_dizi_kip_tam* kip_rt_dosya_bayt_oku(const char* yol) {")
            self._emit("    kip_dizi_kip_tam* d = kip_dizi_kip_tam_yeni();")
            self._emit('    FILE* f = fopen(yol, "rb");')
            self._emit("    if (!f) return d;")
            self._emit("    fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);")
            self._emit("    if (sz > 0) {")
            self._emit("        unsigned char* raw = (unsigned char*)malloc((size_t)sz);")
            self._emit("        size_t rd = fread(raw, 1, (size_t)sz, f);")
            self._emit("        for (size_t i = 0; i < rd; i++) kip_dizi_kip_tam_ekle(d, (int64_t)raw[i]);")
            self._emit("        free(raw);")
            self._emit("    }")
            self._emit("    fclose(f);")
            self._emit("    return d;")
            self._emit("}")
            self._emit("")

    def generate(self) -> str:
        for fn in self.program.functions:
            if fn.name in BUILTIN_FN_RETURNS:
                raise CodeGenError(f"'{fn.name}' yerleşik bir işlev adıdır; başka bir ad seçin")
        self._collect_array_types()

        self._emit("#include <stdio.h>")
        self._emit("#include <stdlib.h>")
        self._emit("#include <stdint.h>")
        self._emit("#include <stdbool.h>")
        self._emit("#include <string.h>")
        self._emit("#include <math.h>")
        self._emit("#include <time.h>")
        self._emit("#ifdef _WIN32")
        self._emit("#include <windows.h>")
        self._emit("#endif")
        self._emit("")

        self._emit_runtime_helpers()

        # Dizi tipleri için ileri bildirim (diziler referans tipidir: yığındaki başlığa işaretçi)
        for elem_type in self.array_elem_types:
            arr_t = array_c_name(elem_type)
            self._emit(f"typedef struct {arr_t} {arr_t};")
        self._emit("")

        # Yerleşik eleman tipli diziler (yapılardan önce)
        for elem_type in self.array_elem_types:
            if elem_type in self.structs:
                continue
            self._emit_array_type(elem_type)

        # Struct definitions (emit array[Struct] right after each struct if used)
        for s in self.program.structs:
            self._emit("typedef struct {")
            self.indent += 1
            for f in s.fields:
                self._emit(f"{self._c_type(f.type_name)} {mangle(f.name)};")
            self.indent -= 1
            self._emit(f"}} {mangle(s.name)};")
            self._emit("")
            if s.name in self._seen_array_elems:
                self._emit_array_type(s.name)

        # Global sabitler
        for c in self.consts.values():
            c_t = self._c_type(c.type_name)
            self._emit(f"static const {c_t} {mangle(c.name)} = {self._gen_expr(c.value, self._base_env(), c.type_name)};")
        if self.consts:
            self._emit("")

        # Forward declarations
        for fn in self.program.functions:
            if fn.name == "ana":
                continue
            self._emit(self._fn_signature(fn) + ";")
        self._emit("")

        for fn in self.program.functions:
            self._gen_function(fn)
            self._emit("")

        return "\n".join(self.lines)

    def _fn_signature(self, fn: FunctionDecl) -> str:
        if fn.name == "ana":
            return "int main(int argc, char** argv)"
        ret = self._c_type(fn.return_type)
        params = ", ".join(f"{self._c_type(p.type_name)} {mangle(p.name)}" for p in fn.params) or "void"
        return f"{ret} {mangle(fn.name)}({params})"

    def _gen_function(self, fn: FunctionDecl) -> None:
        env: Dict[str, str] = self._base_env()
        env.update({p.name: p.type_name for p in fn.params})
        self.cur_ret = fn.return_type
        self._emit(self._fn_signature(fn) + " {")
        self.indent += 1

        if fn.name == "ana":
            self._emit("kip_argc = argc;")
            self._emit("kip_argv = argv;")
            self._emit("#ifdef _WIN32")
            self._emit("SetConsoleOutputCP(65001);")
            self._emit("#endif")

        for stmt in fn.body:
            self._gen_stmt(stmt, env, fn.name == "ana")

        if fn.name == "ana" and (not fn.body or not isinstance(fn.body[-1], ReturnStmt)):
            self._emit("return 0;")

        self.indent -= 1
        self._emit("}")

    def _infer_type(self, expr: Expr, env: Dict[str, str]) -> str:
        if isinstance(expr, IntLit):
            return "tam"
        if isinstance(expr, FloatLit):
            return "ondalık"
        if isinstance(expr, StringLit):
            return "metin"
        if isinstance(expr, BoolLit):
            return "mantık"
        if isinstance(expr, ArrayLit):
            if not expr.elements:
                return "dizi[tam]"
            return f"dizi[{self._infer_type(expr.elements[0], env)}]"
        if isinstance(expr, StructLit):
            return expr.name
        if isinstance(expr, VarExpr):
            if expr.name not in env:
                raise CodeGenError(f"Tanımsız değişken: '{expr.name}'")
            return env[expr.name]
        if isinstance(expr, IndexExpr):
            t = self._infer_type(expr.target, env)
            if is_array_type(t):
                return array_elem_type(t)
            if t == "metin":
                return "metin"
            raise CodeGenError(f"'{t}' tipinde indeksleme yapılamaz")
        if isinstance(expr, FieldExpr):
            t = self._infer_type(expr.target, env)
            if t not in self.structs:
                raise CodeGenError(f"'{t}' bir yapı değil")
            for f in self.structs[t].fields:
                if f.name == expr.field:
                    return f.type_name
            raise CodeGenError(f"'{t}' yapısında '{expr.field}' alanı yok")
        if isinstance(expr, UnaryExpr):
            if expr.op == "!":
                return "mantık"
            return self._infer_type(expr.operand, env)
        if isinstance(expr, BinaryExpr):
            if expr.op in ("==", "!=", "<", "<=", ">", ">=", "&&", "||"):
                return "mantık"
            lt = self._infer_type(expr.left, env)
            rt = self._infer_type(expr.right, env)
            if lt == "metin" or rt == "metin":
                return "metin"
            if lt == "ondalık" or rt == "ondalık":
                return "ondalık"
            return lt
        if isinstance(expr, CallExpr):
            if expr.callee in BUILTIN_FN_RETURNS:
                return BUILTIN_FN_RETURNS[expr.callee]
            if expr.callee not in self.fn_return_types:
                raise CodeGenError(f"Tanımsız işlev: '{expr.callee}'")
            return self.fn_return_types[expr.callee]
        raise CodeGenError(f"Bilinmeyen ifade türü: {type(expr).__name__}")

    def _gen_stmt(self, stmt: Stmt, env: Dict[str, str], is_main: bool) -> None:
        if isinstance(stmt, VarDecl):
            if stmt.name in self.consts:
                raise CodeGenError(f"'{stmt.name}' bir sabit adıdır; aynı adla değişken tanımlanamaz")
            vtype = stmt.type_name or self._infer_type(stmt.value, env)
            env[stmt.name] = vtype
            c_type = self._c_type(vtype)
            c_val = self._gen_expr(stmt.value, env, vtype)
            self._emit(f"{c_type} {mangle(stmt.name)} = {c_val};")
            return

        if isinstance(stmt, AssignStmt):
            if stmt.name not in env:
                raise CodeGenError(f"Atama yapılan değişken tanımlı değil: '{stmt.name}'")
            if stmt.name in self.consts:
                raise CodeGenError(f"Sabit '{stmt.name}' değiştirilemez")
            c_val = self._gen_expr(stmt.value, env, env[stmt.name])
            self._emit(f"{mangle(stmt.name)} = {c_val};")
            return

        if isinstance(stmt, TargetAssignStmt):
            lhs = self._gen_lvalue(stmt.target, env)
            val = self._gen_expr(stmt.value, env, self._infer_type(stmt.target, env))
            self._emit(f"{lhs} = {val};")
            return

        if isinstance(stmt, IfStmt):
            cond = self._gen_expr(stmt.condition, env)
            self._emit(f"if ({cond}) {{")
            self.indent += 1
            then_env = dict(env)
            for s in stmt.then_body:
                self._gen_stmt(s, then_env, is_main)
            self.indent -= 1
            if stmt.else_body is not None:
                self._emit("} else {")
                self.indent += 1
                else_env = dict(env)
                for s in stmt.else_body:
                    self._gen_stmt(s, else_env, is_main)
                self.indent -= 1
            self._emit("}")
            return

        if isinstance(stmt, WhileStmt):
            cond = self._gen_expr(stmt.condition, env)
            self._emit(f"while ({cond}) {{")
            self.indent += 1
            loop_env = dict(env)
            for s in stmt.body:
                self._gen_stmt(s, loop_env, is_main)
            self.indent -= 1
            self._emit("}")
            return

        if isinstance(stmt, ForRangeStmt):
            start_c = self._gen_expr(stmt.start, env)
            end_c = self._gen_expr(stmt.end, env)
            v_c = mangle(stmt.var_name)
            end_tmp = self._next_tmp()
            self._emit(f"int64_t {end_tmp} = {end_c};")
            self._emit(f"for (int64_t {v_c} = {start_c}; {v_c} < {end_tmp}; {v_c}++) {{")
            self.indent += 1
            loop_env = dict(env)
            loop_env[stmt.var_name] = "tam"
            for s in stmt.body:
                self._gen_stmt(s, loop_env, is_main)
            self.indent -= 1
            self._emit("}")
            return

        if isinstance(stmt, BreakStmt):
            self._emit("break;")
            return

        if isinstance(stmt, ContinueStmt):
            self._emit("continue;")
            return

        if isinstance(stmt, ReturnStmt):
            if stmt.value is None:
                self._emit("return 0;" if is_main else "return;")
            else:
                val = self._gen_expr(stmt.value, env, self.cur_ret)
                self._emit(f"return {val};")
            return

        if isinstance(stmt, ExprStmt):
            if isinstance(stmt.expr, CallExpr) and stmt.expr.callee == "yazdır":
                self._gen_print(stmt.expr.args, env)
                return
            if isinstance(stmt.expr, CallExpr) and stmt.expr.callee == "ekle":
                self._gen_array_append(stmt.expr.args, env)
                return
            self._emit(f"{self._gen_expr(stmt.expr, env)};")
            return

        raise CodeGenError(f"Bilinmeyen deyim türü: {type(stmt).__name__}")

    def _gen_lvalue(self, expr: Expr, env: Dict[str, str]) -> str:
        if isinstance(expr, VarExpr):
            return mangle(expr.name)
        if isinstance(expr, FieldExpr):
            return f"({self._gen_expr(expr.target, env)}).{mangle(expr.field)}"
        if isinstance(expr, IndexExpr):
            t = self._infer_type(expr.target, env)
            if not is_array_type(t):
                raise CodeGenError(f"'{t}' indeks atamasını desteklemiyor")
            return f"({self._gen_expr(expr.target, env)})->veri[{self._gen_expr(expr.index, env)}]"
        raise CodeGenError("Geçersiz sol-taraf ifadesi")

    def _gen_array_append(self, args: List[Expr], env: Dict[str, str]) -> None:
        if len(args) != 2:
            raise CodeGenError("'ekle' 2 argüman alır: ekle(dizi, eleman)")
        arr_expr, val_expr = args
        arr_t = self._infer_type(arr_expr, env)
        if not is_array_type(arr_t):
            raise CodeGenError("'ekle' ilk argümanı bir dizi olmalıdır")
        elem_t = array_elem_type(arr_t)
        c_arr_t = array_c_name(elem_t)
        c_arr = self._gen_expr(arr_expr, env)
        c_val = self._gen_expr(val_expr, env, elem_t)
        self._emit(f"{c_arr_t}_ekle({c_arr}, {c_val});")

    def _gen_print(self, args: List[Expr], env: Dict[str, str]) -> None:
        if not args:
            self._emit('printf("\\n");')
            return
        fmt_parts: List[str] = []
        c_args: List[str] = []
        for arg in args:
            t = self._infer_type(arg, env)
            c_expr = self._gen_expr(arg, env)
            if t == "tam":
                fmt_parts.append("%lld")
                c_args.append(f"(long long)({c_expr})")
            elif t == "ondalık":
                fmt_parts.append("%g")
                c_args.append(c_expr)
            elif t == "metin":
                fmt_parts.append("%s")
                c_args.append(c_expr)
            elif t == "mantık":
                fmt_parts.append("%s")
                c_args.append(f'(({c_expr}) ? "doğru" : "yanlış")')
            else:
                raise CodeGenError(f"'yazdır' '{t}' tipini yazdıramaz")

        fmt = " ".join(fmt_parts) + "\\n"
        self._emit(f'printf("{fmt}", {", ".join(c_args)});')

    def _gen_expr(self, expr: Expr, env: Dict[str, str], expected: Optional[str] = None) -> str:
        if isinstance(expr, IntLit):
            return f"{expr.value}LL"
        if isinstance(expr, FloatLit):
            return repr(expr.value)
        if isinstance(expr, StringLit):
            return _escape_c_string(expr.value)
        if isinstance(expr, BoolLit):
            return "true" if expr.value else "false"
        if isinstance(expr, StructLit):
            if expr.name not in self.structs:
                raise CodeGenError(f"Tanımsız yapı: '{expr.name}'")
            decl = {f.name: f.type_name for f in self.structs[expr.name].fields}
            given = {fname for fname, _ in expr.fields}
            parts_l = []
            for fname, fval in expr.fields:
                if fname not in decl:
                    raise CodeGenError(f"'{expr.name}' yapısında '{fname}' alanı yok")
                parts_l.append(f".{mangle(fname)} = {self._gen_expr(fval, env, decl[fname])}")
            # verilmeyen dizi alanları boş dizi olarak başlatılır (NULL kalmasın)
            for fname, ftype in decl.items():
                if fname not in given and is_array_type(ftype):
                    parts_l.append(f".{mangle(fname)} = {array_c_name(array_elem_type(ftype))}_yeni()")
            parts = ", ".join(parts_l)
            return f"(({mangle(expr.name)}){{ {parts} }})"
        if isinstance(expr, ArrayLit):
            if expected is not None and is_array_type(expected):
                elem_t = array_elem_type(expected)
            elif expr.elements:
                elem_t = self._infer_type(expr.elements[0], env)
            else:
                elem_t = "tam"
            self._register_array_type(elem_t)
            arr_t = array_c_name(elem_t)
            if not expr.elements:
                return f"{arr_t}_yeni()"
            c_elem = self._c_type(elem_t)
            items = ", ".join(self._gen_expr(e, env, elem_t) for e in expr.elements)
            return f"{arr_t}_dolu({len(expr.elements)}, ({c_elem}[]){{{items}}})"
        if isinstance(expr, VarExpr):
            if expr.name not in env:
                raise CodeGenError(f"Tanımsız değişken: '{expr.name}'")
            return mangle(expr.name)
        if isinstance(expr, FieldExpr):
            return f"({self._gen_expr(expr.target, env)}).{mangle(expr.field)}"
        if isinstance(expr, IndexExpr):
            t = self._infer_type(expr.target, env)
            if t == "metin":
                return f"kip_rt_karakter({self._gen_expr(expr.target, env)}, {self._gen_expr(expr.index, env)})"
            return f"({self._gen_expr(expr.target, env)})->veri[{self._gen_expr(expr.index, env)}]"
        if isinstance(expr, UnaryExpr):
            return f"({expr.op}{self._gen_expr(expr.operand, env)})"
        if isinstance(expr, BinaryExpr):
            lt = self._infer_type(expr.left, env)
            rt = self._infer_type(expr.right, env)
            left_c = self._gen_expr(expr.left, env)
            right_c = self._gen_expr(expr.right, env)
            if lt == "metin" and rt == "metin":
                if expr.op == "+":
                    return f"kip_rt_birlestir({left_c}, {right_c})"
                if expr.op in ("==", "!="):
                    cmp_op = "==" if expr.op == "==" else "!="
                    return f"(strcmp({left_c}, {right_c}) {cmp_op} 0)"
            return f"({left_c} {expr.op} {right_c})"
        if isinstance(expr, CallExpr):
            if expr.callee == "uzunluk":
                t = self._infer_type(expr.args[0], env)
                arg_c = self._gen_expr(expr.args[0], env)
                if t == "metin":
                    return f"((int64_t)strlen({arg_c}))"
                if is_array_type(t):
                    return f"(({arg_c})->uzunluk)"
                raise CodeGenError(f"'uzunluk' '{t}' tipini desteklemiyor")
            if expr.callee == "bayt_kodu":
                return f"kip_rt_bayt_kodu({self._gen_expr(expr.args[0], env)}, {self._gen_expr(expr.args[1], env)})"
            if expr.callee == "karakter":
                return f"kip_rt_karakter({self._gen_expr(expr.args[0], env)}, {self._gen_expr(expr.args[1], env)})"
            if expr.callee == "alt_metin":
                return f"kip_rt_alt_metin({self._gen_expr(expr.args[0], env)}, {self._gen_expr(expr.args[1], env)}, {self._gen_expr(expr.args[2], env)})"
            if expr.callee == "metin_birlestir":
                return f"kip_rt_birlestir({self._gen_expr(expr.args[0], env)}, {self._gen_expr(expr.args[1], env)})"
            if expr.callee == "tam_metne":
                return f"kip_rt_tam_metne({self._gen_expr(expr.args[0], env)})"
            if expr.callee == "metin_tam_sayiya":
                return f"kip_rt_metin_tam_sayiya({self._gen_expr(expr.args[0], env)})"
            if expr.callee == "metin_ondaliga":
                return f"kip_rt_metin_ondaliga({self._gen_expr(expr.args[0], env)})"
            if expr.callee == "ondalik_metne":
                return f"kip_rt_ondalik_metne({self._gen_expr(expr.args[0], env)}, {self._gen_expr(expr.args[1], env)})"
            if expr.callee == "karekok":
                return f"sqrt((double)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "sin":
                return f"sin((double)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "cos":
                return f"cos((double)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "tavan":
                return f"ceil((double)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "taban":
                return f"floor((double)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "bol":
                return f"kip_rt_bol({self._gen_expr(expr.args[0], env)}, {self._gen_expr(expr.args[1], env)})"
            if expr.callee == "dosya_bayt_oku":
                return f"kip_rt_dosya_bayt_oku({self._gen_expr(expr.args[0], env)})"
            if expr.callee == "dosya_oku":
                return f"kip_rt_dosya_oku({self._gen_expr(expr.args[0], env)})"
            if expr.callee == "dosya_yaz":
                return f"kip_rt_dosya_yaz({self._gen_expr(expr.args[0], env)}, {self._gen_expr(expr.args[1], env)})"
            if expr.callee == "arguman_sayisi":
                return "kip_rt_arguman_sayisi()"
            if expr.callee == "arguman":
                return f"kip_rt_arguman({self._gen_expr(expr.args[0], env)})"
            if expr.callee == "tama":
                return f"((int64_t)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "ondaliga":
                return f"((double)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "yuvarla":
                return f"((int64_t)floor((double)({self._gen_expr(expr.args[0], env)}) + 0.5))"
            if expr.callee in ("tan", "asin", "acos"):
                return f"{expr.callee}((double)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "atan2":
                return f"atan2((double)({self._gen_expr(expr.args[0], env)}), (double)({self._gen_expr(expr.args[1], env)}))"
            if expr.callee == "kuvvet":
                return f"pow((double)({self._gen_expr(expr.args[0], env)}), (double)({self._gen_expr(expr.args[1], env)}))"
            if expr.callee == "dosya_ekle":
                return f"kip_rt_dosya_ekle({self._gen_expr(expr.args[0], env)}, {self._gen_expr(expr.args[1], env)})"
            if expr.callee == "dosya_var_mi":
                return f"kip_rt_dosya_var_mi({self._gen_expr(expr.args[0], env)})"
            if expr.callee == "girdi_oku":
                return "kip_rt_girdi_oku()"
            if expr.callee == "cikis":
                return f"exit((int)({self._gen_expr(expr.args[0], env)}))"
            if expr.callee == "rastgele":
                return f"kip_rt_rastgele({self._gen_expr(expr.args[0], env)})"
            if expr.callee not in self.fn_return_types:
                raise CodeGenError(f"Tanımsız işlev: '{expr.callee}'")
            ptypes = self.fn_param_types[expr.callee]
            if len(ptypes) != len(expr.args):
                raise CodeGenError(f"'{expr.callee}' {len(ptypes)} argüman alır, {len(expr.args)} verildi")
            args_c = ", ".join(self._gen_expr(a, env, ptypes[i]) for i, a in enumerate(expr.args))
            return f"{mangle(expr.callee)}({args_c})"
        raise CodeGenError(f"Bilinmeyen ifade türü: {type(expr).__name__}")


def generate_c(program: Program) -> str:
    return CCodeGenerator(program).generate()
