"""Recursive-descent parser and AST definitions for the Kip language."""

from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple

from .lexer import Token


class ParseError(Exception):
    """Raised when the token stream does not match Kip grammar."""


# --- AST Nodes ---

@dataclass
class Program:
    imports: List[str]
    structs: List["StructDecl"]
    functions: List["FunctionDecl"]
    consts: List["ConstDecl"] = field(default_factory=list)


@dataclass
class ConstDecl:
    name: str
    type_name: str
    value: "Expr"


@dataclass
class Param:
    name: str
    type_name: str


@dataclass
class StructDecl:
    name: str
    fields: List[Param]


@dataclass
class FunctionDecl:
    name: str
    params: List[Param]
    return_type: str
    body: List["Stmt"]


class Stmt:
    pass


@dataclass
class VarDecl(Stmt):
    name: str
    type_name: Optional[str]
    value: "Expr"


@dataclass
class AssignStmt(Stmt):
    name: str
    value: "Expr"


@dataclass
class TargetAssignStmt(Stmt):
    target: "Expr"
    value: "Expr"


@dataclass
class IfStmt(Stmt):
    condition: "Expr"
    then_body: List[Stmt]
    else_body: Optional[List[Stmt]]


@dataclass
class WhileStmt(Stmt):
    condition: "Expr"
    body: List[Stmt]


@dataclass
class ForRangeStmt(Stmt):
    var_name: str
    start: "Expr"
    end: "Expr"
    body: List[Stmt]


@dataclass
class BreakStmt(Stmt):
    pass


@dataclass
class ContinueStmt(Stmt):
    pass


@dataclass
class ReturnStmt(Stmt):
    value: Optional["Expr"]


@dataclass
class ExprStmt(Stmt):
    expr: "Expr"


class Expr:
    pass


@dataclass
class IntLit(Expr):
    value: int


@dataclass
class FloatLit(Expr):
    value: float


@dataclass
class StringLit(Expr):
    value: str


@dataclass
class BoolLit(Expr):
    value: bool


@dataclass
class ArrayLit(Expr):
    elements: List[Expr]


@dataclass
class StructLit(Expr):
    name: str
    fields: List[Tuple[str, Expr]]


@dataclass
class VarExpr(Expr):
    name: str


@dataclass
class UnaryExpr(Expr):
    op: str
    operand: Expr


@dataclass
class BinaryExpr(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class CallExpr(Expr):
    callee: str
    args: List[Expr]


@dataclass
class IndexExpr(Expr):
    target: Expr
    index: Expr


@dataclass
class FieldExpr(Expr):
    target: Expr
    field: str


# --- Parser ---

BUILTIN_TYPES = {"tam", "ondalık", "metin", "mantık", "hiç"}


class Parser:
    def __init__(self, tokens: List[Token], known_structs: Optional[Set[str]] = None) -> None:
        self.tokens = tokens
        self.pos = 0
        # İçe aktarılan dosyalarda tanımlı yapı adları da tip olarak geçerlidir
        self.struct_names: Set[str] = set(known_structs or ())

    def _peek(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def _advance(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _match(self, *kinds: str) -> Optional[Token]:
        if self._peek().kind in kinds:
            return self._advance()
        return None

    def _expect(self, kind: str, msg: str) -> Token:
        tok = self._peek()
        if tok.kind != kind:
            raise ParseError(f"Satır {tok.line}, sütun {tok.col}: {msg} (bulunan: '{tok.value or tok.kind}')")
        return self._advance()

    def parse(self) -> Program:
        imports: List[str] = []
        structs: List[StructDecl] = []
        functions: List[FunctionDecl] = []
        consts: List[ConstDecl] = []
        while self._peek().kind == "ICE_AKTAR":
            self._advance()
            path_tok = self._expect("STRING", "'içe_aktar' sonrası dosya yolu bekleniyordu")
            imports.append(path_tok.value)
        while self._peek().kind != "EOF":
            if self._peek().kind == "YAPI":
                decl = self._parse_struct()
                self.struct_names.add(decl.name)
                structs.append(decl)
            elif self._peek().kind == "SABIT":
                consts.append(self._parse_const())
            else:
                functions.append(self._parse_function())
        return Program(imports, structs, functions, consts)

    def _parse_const(self) -> ConstDecl:
        self._expect("SABIT", "'sabit' anahtar kelimesi bekleniyordu")
        name = self._expect("IDENT", "Sabit adı bekleniyordu").value
        self._expect("COLON", "Sabit adından sonra ':' ve tip bekleniyordu")
        type_name = self._parse_type()
        self._expect("ASSIGN", "'=' bekleniyordu")
        value = self._parse_expr()
        return ConstDecl(name, type_name, value)

    def _parse_type(self) -> str:
        tok = self._expect("IDENT", "Tip adı bekleniyordu (tam, ondalık, metin, mantık, hiç, dizi[T] veya yapı)")
        if tok.value == "dizi":
            self._expect("LBRACKET", "'dizi' tipinden sonra '[' bekleniyordu")
            inner = self._parse_type()
            self._expect("RBRACKET", "']' bekleniyordu")
            return f"dizi[{inner}]"
        if tok.value in BUILTIN_TYPES or tok.value in self.struct_names:
            return tok.value
        raise ParseError(f"Satır {tok.line}, sütun {tok.col}: Geçersiz tip '{tok.value}'")

    def _parse_struct(self) -> StructDecl:
        self._expect("YAPI", "'yapı' anahtar kelimesi bekleniyordu")
        name = self._expect("IDENT", "Yapı adı bekleniyordu").value
        self._expect("LBRACE", "'{' bekleniyordu")
        fields: List[Param] = []
        while self._peek().kind not in ("RBRACE", "EOF"):
            f_name = self._expect("IDENT", "Alan adı bekleniyordu").value
            self._expect("COLON", "Alan tipinden önce ':' bekleniyordu")
            f_type = self._parse_type()
            fields.append(Param(f_name, f_type))
            self._match("COMMA")
        self._expect("RBRACE", "'}' bekleniyordu")
        return StructDecl(name, fields)

    def _parse_function(self) -> FunctionDecl:
        self._expect("ISLEV", "'işlev' anahtar kelimesi bekleniyordu")
        name_tok = self._expect("IDENT", "İşlev adı bekleniyordu")
        self._expect("LPAREN", "'(' bekleniyordu")

        params: List[Param] = []
        if self._peek().kind != "RPAREN":
            while True:
                p_name = self._expect("IDENT", "Parametre adı bekleniyordu").value
                self._expect("COLON", "Parametre tipinden önce ':' bekleniyordu")
                p_type = self._parse_type()
                params.append(Param(p_name, p_type))
                if not self._match("COMMA"):
                    break
        self._expect("RPAREN", "')' bekleniyordu")

        return_type = "hiç"
        if self._match("ARROW"):
            return_type = self._parse_type()

        body = self._parse_block()
        return FunctionDecl(name_tok.value, params, return_type, body)

    def _parse_block(self) -> List[Stmt]:
        self._expect("LBRACE", "'{' bekleniyordu")
        stmts: List[Stmt] = []
        while self._peek().kind not in ("RBRACE", "EOF"):
            stmts.append(self._parse_stmt())
        self._expect("RBRACE", "'}' bekleniyordu")
        return stmts

    def _parse_stmt(self) -> Stmt:
        tok = self._peek()

        if tok.kind == "DEGISKEN":
            self._advance()
            name = self._expect("IDENT", "Değişken adı bekleniyordu").value
            type_name: Optional[str] = None
            if self._match("COLON"):
                type_name = self._parse_type()
            self._expect("ASSIGN", "'=' bekleniyordu")
            value = self._parse_expr()
            return VarDecl(name, type_name, value)

        if tok.kind == "EGER":
            self._advance()
            cond = self._parse_expr()
            then_body = self._parse_block()
            else_body: Optional[List[Stmt]] = None
            if self._match("DEGILSE"):
                if self._peek().kind == "EGER":
                    else_body = [self._parse_stmt()]
                else:
                    else_body = self._parse_block()
            return IfStmt(cond, then_body, else_body)

        if tok.kind == "IKEN":
            self._advance()
            cond = self._parse_expr()
            body = self._parse_block()
            return WhileStmt(cond, body)

        if tok.kind == "ICIN":
            self._advance()
            var_name = self._expect("IDENT", "Döngü değişkeni adı bekleniyordu").value
            self._expect("ASSIGN", "'=' bekleniyordu")
            start_expr = self._parse_expr()
            self._expect("DOTDOT", "'..' aralık operatörü bekleniyordu")
            end_expr = self._parse_expr()
            body = self._parse_block()
            return ForRangeStmt(var_name, start_expr, end_expr, body)

        if tok.kind == "KIR":
            self._advance()
            return BreakStmt()

        if tok.kind == "DEVAM":
            self._advance()
            return ContinueStmt()

        if tok.kind == "DONDUR":
            self._advance()
            if self._peek().kind == "RBRACE":
                return ReturnStmt(None)
            return ReturnStmt(self._parse_expr())

        expr = self._parse_expr()
        if self._match("ASSIGN"):
            val = self._parse_expr()
            if isinstance(expr, VarExpr):
                return AssignStmt(expr.name, val)
            if isinstance(expr, (FieldExpr, IndexExpr)):
                return TargetAssignStmt(expr, val)
            raise ParseError(f"Satır {tok.line}, sütun {tok.col}: Geçersiz atama hedefi")

        return ExprStmt(expr)

    def _parse_expr(self) -> Expr:
        return self._parse_or()

    def _parse_or(self) -> Expr:
        expr = self._parse_and()
        while self._match("VEYA"):
            right = self._parse_and()
            expr = BinaryExpr("||", expr, right)
        return expr

    def _parse_and(self) -> Expr:
        expr = self._parse_equality()
        while self._match("VE"):
            right = self._parse_equality()
            expr = BinaryExpr("&&", expr, right)
        return expr

    def _parse_equality(self) -> Expr:
        expr = self._parse_comparison()
        while True:
            tok = self._match("EQ", "NEQ")
            if not tok:
                break
            right = self._parse_comparison()
            expr = BinaryExpr(tok.value, expr, right)
        return expr

    def _parse_comparison(self) -> Expr:
        expr = self._parse_term()
        while True:
            tok = self._match("LT", "LTE", "GT", "GTE")
            if not tok:
                break
            right = self._parse_term()
            expr = BinaryExpr(tok.value, expr, right)
        return expr

    def _parse_term(self) -> Expr:
        expr = self._parse_factor()
        while True:
            tok = self._match("PLUS", "MINUS")
            if not tok:
                break
            right = self._parse_factor()
            expr = BinaryExpr(tok.value, expr, right)
        return expr

    def _parse_factor(self) -> Expr:
        expr = self._parse_unary()
        while True:
            tok = self._match("STAR", "SLASH", "PERCENT")
            if not tok:
                break
            right = self._parse_unary()
            expr = BinaryExpr(tok.value, expr, right)
        return expr

    def _parse_unary(self) -> Expr:
        tok = self._match("MINUS", "DEGIL")
        if tok:
            op = "!" if tok.kind == "DEGIL" else "-"
            return UnaryExpr(op, self._parse_unary())
        return self._parse_postfix()

    def _parse_postfix(self) -> Expr:
        expr = self._parse_primary()
        while True:
            if self._match("LBRACKET"):
                idx = self._parse_expr()
                self._expect("RBRACKET", "']' bekleniyordu")
                expr = IndexExpr(expr, idx)
            elif self._match("DOT"):
                field = self._expect("IDENT", "Alan adı bekleniyordu").value
                expr = FieldExpr(expr, field)
            else:
                break
        return expr

    def _parse_primary(self) -> Expr:
        tok = self._peek()

        if tok.kind == "INT":
            self._advance()
            return IntLit(int(tok.value))
        if tok.kind == "FLOAT":
            self._advance()
            return FloatLit(float(tok.value))
        if tok.kind == "STRING":
            self._advance()
            return StringLit(tok.value)
        if tok.kind == "DOGRU":
            self._advance()
            return BoolLit(True)
        if tok.kind == "YANLIS":
            self._advance()
            return BoolLit(False)

        if tok.kind == "LBRACKET":
            self._advance()
            elems: List[Expr] = []
            if self._peek().kind != "RBRACKET":
                while True:
                    elems.append(self._parse_expr())
                    if not self._match("COMMA"):
                        break
            self._expect("RBRACKET", "']' bekleniyordu")
            return ArrayLit(elems)

        if tok.kind == "LPAREN":
            self._advance()
            expr = self._parse_expr()
            self._expect("RPAREN", "')' bekleniyordu")
            return expr

        if tok.kind == "IDENT":
            name = self._advance().value
            if name in self.struct_names and self._match("LBRACE"):
                fields: List[Tuple[str, Expr]] = []
                while self._peek().kind not in ("RBRACE", "EOF"):
                    f_name = self._expect("IDENT", "Alan adı bekleniyordu").value
                    self._expect("COLON", "':' bekleniyordu")
                    f_val = self._parse_expr()
                    fields.append((f_name, f_val))
                    self._match("COMMA")
                self._expect("RBRACE", "'}' bekleniyordu")
                return StructLit(name, fields)

            if self._match("LPAREN"):
                args: List[Expr] = []
                if self._peek().kind != "RPAREN":
                    while True:
                        args.append(self._parse_expr())
                        if not self._match("COMMA"):
                            break
                self._expect("RPAREN", "')' bekleniyordu")
                return CallExpr(name, args)
            return VarExpr(name)

        raise ParseError(f"Satır {tok.line}, sütun {tok.col}: İfade bekleniyordu (bulunan: '{tok.value or tok.kind}')")


def parse_tokens(tokens: List[Token], known_structs: Optional[Set[str]] = None) -> Program:
    return Parser(tokens, known_structs).parse()


def scan_struct_names(tokens: List[Token]) -> Set[str]:
    """Bir dosyanın token'larından 'yapı Ad' tanımlarını çıkarır (dosyalar arası tip adları için)."""
    names: Set[str] = set()
    for i, tok in enumerate(tokens[:-1]):
        if tok.kind == "YAPI" and tokens[i + 1].kind == "IDENT":
            names.add(tokens[i + 1].value)
    return names
