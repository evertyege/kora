"""Recursive-descent parser and AST definitions for the Kip language."""

from dataclasses import dataclass
from typing import List, Optional, Tuple

from .lexer import Token


class ParseError(Exception):
    """Raised when the token stream does not match Kip grammar."""


# --- AST Nodes ---

@dataclass
class Program:
    functions: List["FunctionDecl"]


@dataclass
class Param:
    name: str
    type_name: str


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
class IfStmt(Stmt):
    condition: "Expr"
    then_body: List[Stmt]
    else_body: Optional[List[Stmt]]


@dataclass
class WhileStmt(Stmt):
    condition: "Expr"
    body: List[Stmt]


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


# --- Parser ---

VALID_TYPES = {"tam", "ondalık", "metin", "mantık", "hiç"}


class Parser:
    def __init__(self, tokens: List[Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    def _peek(self) -> Token:
        return self.tokens[self.pos]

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
        functions: List[FunctionDecl] = []
        while self._peek().kind != "EOF":
            functions.append(self._parse_function())
        return Program(functions)

    def _parse_type(self) -> str:
        tok = self._expect("IDENT", "Tip adı bekleniyordu (tam, ondalık, metin, mantık, hiç)")
        if tok.value not in VALID_TYPES:
            raise ParseError(f"Satır {tok.line}, sütun {tok.col}: Geçersiz tip '{tok.value}'")
        return tok.value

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

        if tok.kind == "DONDUR":
            self._advance()
            if self._peek().kind == "RBRACE":
                return ReturnStmt(None)
            return ReturnStmt(self._parse_expr())

        # Assignment: IDENT = expr
        if tok.kind == "IDENT" and self.pos + 1 < len(self.tokens) and self.tokens[self.pos + 1].kind == "ASSIGN":
            name = self._advance().value
            self._advance()  # '='
            return AssignStmt(name, self._parse_expr())

        return ExprStmt(self._parse_expr())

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
        return self._parse_primary()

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

        if tok.kind == "LPAREN":
            self._advance()
            expr = self._parse_expr()
            self._expect("RPAREN", "')' bekleniyordu")
            return expr

        if tok.kind == "IDENT":
            name = self._advance().value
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


def parse_tokens(tokens: List[Token]) -> Program:
    return Parser(tokens).parse()
