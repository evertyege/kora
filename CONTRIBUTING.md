# Contributing to Kora

Contributions are welcome!

## Local Setup

Requirements:
- Python 3.10+ (zero external dependencies)
- A C99 compiler (`gcc` or `clang`) in `PATH`

Run all tests (including Stage 1/2/3 self-hosting fixpoint verification):
```bash
python -m unittest discover -s testler -v
```

Run an example:
```bash
python -m bootstrap.cli calistir ornekler/modul_ornegi.kora
```
