[![CI](https://github.com/tangleroot013/studious-goggles/actions/workflows/ci.yml/badge.svg)](https://github.com/tangleroot013/studious-goggles/actions/workflows/ci.yml)

# penguin-diag

Standalone, dependency-free diagnostic tool for a ChromeOS Debian (penguin)
container. Reports system resources, network reachability, shell/PATH
hygiene, zsh + Starship startup performance, APT package health, dev
toolchain status, and installed CLI power tools — then emits a
severity-ranked list of concrete next steps.

## Usage

```bash
python3 penguin_diag.py          # human-readable report
python3 penguin_diag.py --json   # machine-readable output
```

## Tests

```bash
python3 -m pytest tests/
```

## Requirements

Python 3.9+, stdlib only. No pip dependencies.
