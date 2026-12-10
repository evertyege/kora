"""UTF-8 aware lexer for the Kip Turkish programming language."""

from dataclasses import dataclass
from typing import List


KEYWORDS = {
    "işlev": "ISLEV",
    "yapı": "YAPI",
    "içe_aktar": "ICE_AKTAR",
    "sabit": "SABIT",
    "değişken": "DEGISKEN",
    "eğer": "EGER",
    "değilse": "DEGILSE",
    "iken": "IKEN",
    "için": "ICIN",
    "kır": "KIR",
    "devam": "DEVAM",
    "döndür": "DONDUR",
    "doğru": "DOGRU",
    "yanlış": "YANLIS",
    "ve": "VE",
    "veya": "VEYA",
    "değil": "DEGIL",
}


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    line: int
    col: int


class LexerError(Exception):
    """Raised when the lexer encounters an unexpected character or unterminated literal."""


def _is_ident_start(ch: str) -> bool:
    return ch == "_" or ch.isalpha()


def _is_ident_part(ch: str) -> bool:
    return ch == "_" or ch.isalnum()


def tokenize(source: str) -> List[Token]:
    """Convert Kip source code into a flat list of tokens ending with EOF."""
    tokens: List[Token] = []
    i = 0
    line = 1
    col = 1
    n = len(source)

    while i < n:
        ch = source[i]

        if ch in (" ", "\t", "\r"):
            i += 1
            col += 1
            continue

        if ch == "\n":
            i += 1
            line += 1
            col = 1
            continue

        # Line comment
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            while i < n and source[i] != "\n":
                i += 1
            continue

        start_col = col

        # Two-character operators
        two = source[i : i + 2]
        two_map = {
            "->": "ARROW",
            "..": "DOTDOT",
            "==": "EQ",
            "!=": "NEQ",
            "<=": "LTE",
            ">=": "GTE",
        }
        if two in two_map:
            tokens.append(Token(two_map[two], two, line, start_col))
            i += 2
            col += 2
            continue

        # Single-character tokens
        one_map = {
            "+": "PLUS",
            "-": "MINUS",
            "*": "STAR",
            "/": "SLASH",
            "%": "PERCENT",
            "=": "ASSIGN",
            "<": "LT",
            ">": "GT",
            "(": "LPAREN",
            ")": "RPAREN",
            "{": "LBRACE",
            "}": "RBRACE",
            ",": "COMMA",
            ":": "COLON",
            "[": "LBRACKET",
            "]": "RBRACKET",
            ".": "DOT",
        }
        if ch in one_map:
            tokens.append(Token(one_map[ch], ch, line, start_col))
            i += 1
            col += 1
            continue

        # String literal
        if ch == '"':
            i += 1
            col += 1
            buf: List[str] = []
            closed = False
            while i < n:
                c = source[i]
                if c == "\\":
                    if i + 1 >= n:
                        raise LexerError(f"Satır {line}, sütun {col}: Tamamlanmamış kaçış dizisi")
                    nxt = source[i + 1]
                    esc = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}.get(nxt)
                    if esc is None:
                        raise LexerError(f"Satır {line}, sütun {col}: Bilinmeyen kaçış '\\{nxt}'")
                    buf.append(esc)
                    i += 2
                    col += 2
                    continue
                if c == '"':
                    closed = True
                    i += 1
                    col += 1
                    break
                if c == "\n":
                    raise LexerError(f"Satır {line}, sütun {start_col}: Kapatılmamış metin sabiti")
                buf.append(c)
                i += 1
                col += 1
            if not closed:
                raise LexerError(f"Satır {line}, sütun {start_col}: Kapatılmamış metin sabiti")
            tokens.append(Token("STRING", "".join(buf), line, start_col))
            continue

        # Number literal (integer or float)
        if ch.isdigit():
            start = i
            is_float = False
            while i < n and source[i].isdigit():
                i += 1
                col += 1
            if i < n and source[i] == "." and i + 1 < n and source[i + 1].isdigit():
                is_float = True
                i += 1
                col += 1
                while i < n and source[i].isdigit():
                    i += 1
                    col += 1
            kind = "FLOAT" if is_float else "INT"
            tokens.append(Token(kind, source[start:i], line, start_col))
            continue

        # Identifier or keyword
        if _is_ident_start(ch):
            start = i
            while i < n and _is_ident_part(source[i]):
                i += 1
                col += 1
            word = source[start:i]
            kind = KEYWORDS.get(word, "IDENT")
            tokens.append(Token(kind, word, line, start_col))
            continue

        raise LexerError(f"Satır {line}, sütun {col}: Beklenmeyen karakter '{ch}'")

    tokens.append(Token("EOF", "", line, col))
    return tokens
