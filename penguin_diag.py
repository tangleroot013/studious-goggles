#!/usr/bin/env python3
"""
penguin_diag.py — full diagnostic snapshot for a ChromeOS Debian (penguin)
container: system, network, shell, prompt, packages, toolchain, power tools.
Outputs a severity-ranked "next steps" list. Stdlib only, no dependencies.

Usage:
    python3 penguin_diag.py            # human-readable
    python3 penguin_diag.py --json     # machine-readable
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time

BOLD, GREEN, YELLOW, RED, DIM, RESET = (
    "\033[1m", "\033[32m", "\033[33m", "\033[31m", "\033[2m", "\033[0m"
)


def run(cmd: str, timeout: int = 6):
    try:
        r = subprocess.run(
            cmd, shell=True, executable="/bin/bash",
            capture_output=True, text=True, timeout=timeout,
        )
        out = (r.stdout or r.stderr).strip()
        return out if out else None
    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    except Exception as e:
        return f"ERROR: {e}"


def has(cmd: str) -> bool:
    return shutil.which(cmd) is not None


class Diagnostics:
    def __init__(self, json_mode: bool = False):
        self.json_mode = json_mode
        self.findings = []
        self.report = {}

    def color(self, s: str, col: str) -> str:
        return s if self.json_mode else f"{col}{s}{RESET}"

    def flag(self, severity: str, area: str, msg: str, fix: str = None):
        self.findings.append({"severity": severity, "area": area, "msg": msg, "fix": fix})

    # ---------- collectors ----------
    def check_system(self):
        pretty_name = run("grep -oP '(?<=PRETTY_NAME=\").*(?=\")' /etc/os-release 2>/dev/null")
        kernel = run("uname -mrs")
        is_penguin = "penguin" in (run("hostname") or "")
        cores = run("nproc")
        mem = run("free -h | awk '/Mem:/ {print $2\" total, \"$4\" free, \"$3\" used\"}'")
        swap = run("free -h | awk '/Swap:/ {print $2\" total, \"$3\" used\"}'")
        disk = run("df -h / | awk 'NR==2{print $3\"/\"$2\" used (\"$5\")\"}'")
        disk_pct = run("df / | awk 'NR==2{print $5}' | tr -d '%'")

        self.report["system"] = {
            "os": pretty_name, "kernel": kernel,
            "container": "ChromeOS penguin" if is_penguin else "generic Linux",
            "cores": cores, "memory": mem, "swap": swap, "disk_root": disk,
        }
        if disk_pct and disk_pct.isdigit() and int(disk_pct) >= 85:
            self.flag("high", "disk", f"Root filesystem at {disk_pct}% capacity",
                       "`du -sh ~/* | sort -rh | head -10` to find space hogs; `sudo apt clean`")

    def check_network(self):
        targets = {
            "deb.debian.org": ("Debian package repo", "high"),
            "deb.nodesource.com": ("NodeSource repo", "medium"),
            "packages.microsoft.com": ("VS Code / MS repo", "low"),
            "8.8.8.8": ("Raw internet (DNS bypass)", "high"),
        }
        results = {}
        for host, (label, sev) in targets.items():
            try:
                socket.setdefaulttimeout(2.5)
                if host[0].isdigit():
                    socket.create_connection((host, 53), timeout=2.5)
                else:
                    socket.gethostbyname(host)
                results[host] = "ok"
            except Exception as e:
                results[host] = f"fail ({e.__class__.__name__})"
                fix = ("Check ChromeOS network settings > Linux dev environment, "
                       "or `sudo systemctl restart systemd-resolved`") if not host[0].isdigit() \
                    else "No outbound connectivity at all — check host ChromeOS network / VPN / firewall"
                self.flag(sev, "network", f"Cannot reach {host} ({label})", fix)
        self.report["network"] = results

    def check_shell(self):
        parent_comm = run(f"ps -p {os.getppid()} -o comm=")
        shell_env = os.environ.get("SHELL", "unset")
        term_env = os.environ.get("TERM", "unset")
        colorterm = os.environ.get("COLORTERM", "unset")

        path_entries = [p for p in os.environ.get("PATH", "").split(":") if p]
        dupes = sorted({p for p in path_entries if path_entries.count(p) > 1})
        missing_dirs = [p for p in path_entries if not os.path.isdir(p)]

        self.report["shell"] = {
            "SHELL_env": shell_env, "parent_process": parent_comm,
            "TERM": term_env, "COLORTERM": colorterm,
            "PATH_entries": len(path_entries), "PATH_duplicates": dupes,
            "PATH_missing_dirs": missing_dirs,
        }
        if dupes:
            self.flag("low", "path",
                      f"{len(dupes)} duplicate PATH entries: {', '.join(dupes[:3])}{'...' if len(dupes) > 3 else ''}",
                      "Dedupe in ~/.zshrc: `typeset -U path PATH`")
        if missing_dirs:
            self.flag("low", "path", f"{len(missing_dirs)} PATH entries point to nonexistent dirs",
                      "Remove stale entries from ~/.zshrc / ~/.profile")
        if parent_comm and parent_comm.strip() not in ("zsh", "-zsh"):
            self.flag("medium", "shell", f"Interactive parent shell is '{parent_comm}', not zsh",
                      "If zsh is intended: `chsh -s $(which zsh)` then restart the terminal")

    def check_prompt(self):
        zsh_ver = run("zsh --version")
        starship_ver = run("starship --version | head -1")
        starship_cfg = os.path.isfile(os.path.expanduser("~/.config/starship.toml"))
        zshrc_path = os.path.expanduser("~/.zshrc")
        zshrc_lines = run(f"wc -l < {zshrc_path}") if os.path.isfile(zshrc_path) else None

        startup_time = None
        if has("zsh"):
            t0 = time.time()
            run("zsh -i -c exit", timeout=10)
            startup_time = round(time.time() - t0, 3)

        self.report["prompt"] = {
            "zsh_version": zsh_ver, "starship_version": starship_ver,
            "starship_config_present": starship_cfg,
            "zshrc_lines": zshrc_lines, "interactive_startup_sec": startup_time,
        }
        if startup_time is not None and startup_time > 0.5:
            self.flag("medium", "shell-startup", f"zsh interactive startup took {startup_time}s",
                      "Profile: add `zmodload zsh/zprof` (top) and `zprof` (bottom) of ~/.zshrc, "
                      "then run `zsh -i -c exit`")
        if starship_ver and "not found" not in (starship_ver or "").lower() and not starship_cfg:
            self.flag("low", "prompt", "Starship installed but no config at ~/.config/starship.toml",
                      "`starship preset nerd-font-symbols -o ~/.config/starship.toml`")

    def check_packages(self):
        apt_upgradable = run("apt list --upgradable 2>/dev/null | tail -n +2 | wc -l")
        apt_broken = run("dpkg --audit 2>/dev/null")
        held = run("apt-mark showhold 2>/dev/null")

        self.report["packages"] = {
            "upgradable_count": apt_upgradable,
            "dpkg_audit_issues": apt_broken,
            "held_packages": held,
        }
        if apt_upgradable and apt_upgradable.isdigit() and int(apt_upgradable) > 20:
            self.flag("medium", "packages", f"{apt_upgradable} packages pending upgrade",
                      "`sudo apt update && sudo apt upgrade` once repo network access is confirmed")
        if apt_broken:
            self.flag("high", "packages", "dpkg reports broken/inconsistent packages",
                      "`sudo apt --fix-broken install`")

    def check_toolchain(self):
        self.report["toolchain"] = {
            "python": run("python3 --version"),
            "node": run("node --version"),
            "git": run("git --version"),
            "git_user": run("git config --get user.name"),
            "git_email": run("git config --get user.email"),
            "ssh_pub_keys": run("ls -1 ~/.ssh/*.pub 2>/dev/null"),
        }
        if not self.report["toolchain"]["git_user"] or not self.report["toolchain"]["git_email"]:
            self.flag("medium", "git", "git user.name / user.email not fully configured",
                      "`git config --global user.name \"...\"` and `--global user.email \"...\"`")
        if not self.report["toolchain"]["ssh_pub_keys"]:
            self.flag("low", "git", "No SSH public key found in ~/.ssh",
                      "`ssh-keygen -t ed25519 -C \"you@example.com\"` then add to GitHub")

    def check_power_tools(self):
        tools = ["fzf", "eza", "lsd", "gh", "bat", "rg", "tmux", "fd", "jq", "htop"]
        installed = [t for t in tools if has(t)]
        missing = [t for t in tools if t not in installed]
        self.report["power_tools"] = {"installed": installed, "missing": missing}

    # ---------- orchestration ----------
    def run_all(self):
        self.check_system()
        self.check_network()
        self.check_shell()
        self.check_prompt()
        self.check_packages()
        self.check_toolchain()
        self.check_power_tools()
        self.findings.sort(key=lambda f: {"high": 0, "medium": 1, "low": 2}[f["severity"]])

    # ---------- output ----------
    def print_human(self):
        def section(title, data):
            print(self.color(f"▸ {title}", BOLD))
            for k, v in data.items():
                if isinstance(v, list):
                    v = ", ".join(v) if v else "None"
                print(f"  {k}: {v}")
            print()

        print(self.color("=" * 60, BOLD))
        print(self.color(" PENGUIN CONTAINER DIAGNOSTIC", BOLD))
        print(self.color("=" * 60, BOLD) + "\n")

        section("System", self.report["system"])
        section("Network Reachability", self.report["network"])
        section("Shell & Environment", self.report["shell"])
        section("Prompt (Zsh / Starship)", self.report["prompt"])
        section("Packages (APT)", self.report["packages"])
        section("Dev Toolchain", self.report["toolchain"])
        section("Power Tools", self.report["power_tools"])

        sev_color = {"high": RED, "medium": YELLOW, "low": DIM}
        print(self.color("▸ NEXT STEPS (priority order)", BOLD))
        if not self.findings:
            print("  " + self.color("No issues detected.", GREEN))
        else:
            for i, f in enumerate(self.findings, 1):
                tag = self.color(f["severity"].upper(), sev_color[f["severity"]])
                print(f"  {i}. [{tag}] ({f['area']}) {f['msg']}")
                if f["fix"]:
                    print(f"     -> {f['fix']}")
        print()
        print(self.color("=" * 60, BOLD))

    def print_json(self):
        self.report["findings"] = self.findings
        print(json.dumps(self.report, indent=2, default=str))


def main():
    parser = argparse.ArgumentParser(description="Penguin container diagnostic tool")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    args = parser.parse_args()

    diag = Diagnostics(json_mode=args.json)
    diag.run_all()

    if args.json:
        diag.print_json()
    else:
        diag.print_human()


if __name__ == "__main__":
    main()
