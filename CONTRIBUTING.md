# Contributing to Kip

Contributions are welcome — especially toward **Stage 1 self-hosting**!

## Local Setup

Requirements:
- Python 3.10+ (zero external dependencies)
- A C99 compiler (`gcc` or `clang`) in `PATH`

Run all tests:
```bash
python -m unittest discover -s testler -v
```

Run an example:
```bash
python -m bootstrap.cli calistir ornekler/fibonacci.kip
```
