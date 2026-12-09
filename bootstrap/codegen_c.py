"""C99 code generator for the Kip language."""

from typing import Dict, List

from .parser import (
    AssignStmt,
    BinaryExpr,
    BoolLit,
    CallExpr,
    Expr,
    ExprStmt,
    FloatLit,
    FunctionDecl,
    IfStmt,
    IntLit,
    Program,
    ReturnStmt,
    Stmt,
    StringLit,
    UnaryExpr,
    VarDecl,
    VarExpr,
    WhileStmt,
)


TYPE_MAP = {
    "tam": "int64_t",
    "ondalık": "double",
    "metin": "const char*",
    "mantık": "bool",
    "hiç": "void",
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
        self.fn_return_types: Dict[str, str] = {fn.name: fn.return_type for fn in program.functions}
        self.lines: List[str] = []
        self.indent = 0

    def _emit(self, line: str = "") -> None:
        if line:
            self.lines.append("    " * self.indent + line)
        else:
            self.lines.append("")

    def generate(self) -> str:
        self._emit("#include <stdio.h>")
        self._emit("#include <stdint.h>")
        self._emit("#include <stdbool.h>")
        self._emit("#include <string.h>")
        self._emit("#ifdef _WIN32")
        self._emit("#include <windows.h>")
        self._emit("#endif")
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
            return "int main(void)"
        ret = TYPE_MAP[fn.return_type]
        params = ", ".join(f"{TYPE_MAP[p.type_name]} {mangle(p.name)}" for p in fn.params) or "void"
        return f"{ret} {mangle(fn.name)}({params})"

    def _gen_function(self, fn: FunctionDecl) -> None:
        env: Dict[str, str] = {p.name: p.type_name for p in fn.params}
        self._emit(self._fn_signature(fn) + " {")
        self.indent += 1

        if fn.name == "ana":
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
        if isinstance(expr, VarExpr):
            if expr.name not in env:
                raise CodeGenError(f"Tanımsız değişken: '{expr.name}'")
            return env[expr.name]
        if isinstance(expr, UnaryExpr):
            if expr.op == "!":
                return "mantık"
            return self._infer_type(expr.operand, env)
        if isinstance(expr, BinaryExpr):
            if expr.op in ("==", "!=", "<", "<=", ">", ">=", "&&", "||"):
                return "mantık"
            lt = self._infer_type(expr.left, env)
            rt = self._infer_type(expr.right, env)
            if lt == "ondalık" or rt == "ondalık":
                return "ondalık"
            return lt
        if isinstance(expr, CallExpr):
            if expr.callee == "yazdır":
                return "hiç"
            if expr.callee not in self.fn_return_types:
                raise CodeGenError(f"Tanımsız işlev: '{expr.callee}'")
            return self.fn_return_types[expr.callee]
        raise CodeGenError(f"Bilinmeyen ifade türü: {type(expr).__name__}")

    def _gen_stmt(self, stmt: Stmt, env: Dict[str, str], is_main: bool) -> None:
        if isinstance(stmt, VarDecl):
            inferred = self._infer_type(stmt.value, env)
            vtype = stmt.type_name or inferred
            env[stmt.name] = vtype
            c_val = self._gen_expr(stmt.value, env)
            self._emit(f"{TYPE_MAP[vtype]} {mangle(stmt.name)} = {c_val};")
            return

        if isinstance(stmt, AssignStmt):
            if stmt.name not in env:
                raise CodeGenError(f"Atama yapılan değişken tanımlı değil: '{stmt.name}'")
            c_val = self._gen_expr(stmt.value, env)
            self._emit(f"{mangle(stmt.name)} = {c_val};")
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

        if isinstance(stmt, ReturnStmt):
            if stmt.value is None:
                self._emit("return 0;" if is_main else "return;")
            else:
                val = self._gen_expr(stmt.value, env)
                self._emit(f"return {val};")
            return

        if isinstance(stmt, ExprStmt):
            if isinstance(stmt.expr, CallExpr) and stmt.expr.callee == "yazdır":
                self._gen_print(stmt.expr.args, env)
                return
            self._emit(f"{self._gen_expr(stmt.expr, env)};")
            return

        raise CodeGenError(f"Bilinmeyen deyim türü: {type(stmt).__name__}")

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

    def _gen_expr(self, expr: Expr, env: Dict[str, str]) -> str:
        if isinstance(expr, IntLit):
            return f"{expr.value}LL"
        if isinstance(expr, FloatLit):
            return repr(expr.value)
        if isinstance(expr, StringLit):
            return _escape_c_string(expr.value)
        if isinstance(expr, BoolLit):
            return "true" if expr.value else "false"
        if isinstance(expr, VarExpr):
            if expr.name not in env:
                raise CodeGenError(f"Tanımsız değişken: '{expr.name}'")
            return mangle(expr.name)
        if isinstance(expr, UnaryExpr):
            return f"({expr.op}{self._gen_expr(expr.operand, env)})"
        if isinstance(expr, BinaryExpr):
            lt = self._infer_type(expr.left, env)
            rt = self._infer_type(expr.right, env)
            left_c = self._gen_expr(expr.left, env)
            right_c = self._gen_expr(expr.right, env)
            if lt == "metin" and rt == "metin" and expr.op in ("==", "!="):
                cmp_op = "==" if expr.op == "==" else "!="
                return f"(strcmp({left_c}, {right_c}) {cmp_op} 0)"
            return f"({left_c} {expr.op} {right_c})"
        if isinstance(expr, CallExpr):
            if expr.callee not in self.fn_return_types:
                raise CodeGenError(f"Tanımsız işlev: '{expr.callee}'")
            args_c = ", ".join(self._gen_expr(a, env) for a in expr.args)
            return f"{mangle(expr.callee)}({args_c})"
        raise CodeGenError(f"Bilinmeyen ifade türü: {type(expr).__name__}")


def generate_c(program: Program) -> str:
    return CCodeGenerator(program).generate()
