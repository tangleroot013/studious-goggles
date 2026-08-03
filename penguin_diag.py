#!/usr/bin/env python3
"""
penguin_diag.py — Fast, concurrent terminal diagnostic tool for Debian penguin containers.
"""
import argparse
import concurrent.futures
import json
import os
import shutil
import socket
import subprocess
import sys
import time

BOLD = "\033[1m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
DIM = "\033[2m"
RESET = "\033[0m"

def run(cmd: str, timeout: int = 4):
    try:
        r = subprocess.run(cmd, shell=True, executable="/bin/bash", capture_output=True, text=True, timeout=timeout)
        out = (r.stdout or r.stderr).strip()
        return out if out else None
    except Exception:
        return None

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

    def check_system(self):
        pretty_name = run("grep -oP '(?<=PRETTY_NAME=\").*(?=\")' /etc/os-release 2>/dev/null") or "Debian Linux"
        kernel = run("uname -mrs") or "Unknown"
        is_penguin = "penguin" in (run("hostname") or "") or os.path.exists("/dev/wl0")
        cores = run("nproc") or "1"
        mem = run("free -h | awk '/Mem:/ {print $2\" total, \"$4\" free, \"$3\" used\"}'") or "N/A"
        swap = run("free -h | awk '/Swap:/ {print $2\" total, \"$3\" used\"}'") or "0B"
        disk = run("df -h / | awk 'NR==2{print $3\"/\"$2\" used (\"$5\")\"}'") or "N/A"
        disk_pct = run("df / | awk 'NR==2{print $5}' | tr -d '%'") or "0"

        self.report["system"] = {
            "os": pretty_name,
            "kernel": kernel,
            "container": "ChromeOS penguin" if is_penguin else "generic Linux",
            "cores": cores,
            "memory": mem,
            "swap": swap,
            "disk_root": disk,
        }
        if disk_pct.isdigit() and int(disk_pct) >= 85:
            self.flag("high", "disk", f"Root filesystem at {disk_pct}% capacity", "sudo apt clean")

    def _check_host(self, host_info):
        host, (label, sev) = host_info
        try:
            if host[0].isdigit():
                s = socket.create_connection((host, 53), timeout=1.5)
                s.close()
            else:
                socket.setdefaulttimeout(1.5)
                socket.gethostbyname(host)
            return host, "ok", None
        except Exception as e:
            err_type = e.__class__.__name__
            fix = ("Check ChromeOS network settings > Linux dev environment, or `sudo systemctl restart systemd-resolved`"
                   if not host[0].isdigit() else "No outbound connectivity — check host ChromeOS network / VPN / firewall")
            return host, f"fail ({err_type})", (sev, "network", f"Cannot reach {host} ({label})", fix)

    def check_network(self):
        targets = {
            "deb.debian.org": ("Debian package repo", "high"),
            "deb.nodesource.com": ("NodeSource repo", "medium"),
            "packages.microsoft.com": ("VS Code / MS repo", "low"),
            "8.8.8.8": ("Raw internet (DNS bypass)", "high"),
        }
        results = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(self._check_host, item) for item in targets.items()]
            for future in concurrent.futures.as_completed(futures):
                host, status, flag_data = future.result()
                results[host] = status
                if flag_data:
                    self.flag(*flag_data)
        self.report["network"] = results

    def check_shell(self):
        parent_comm = run(f"ps -p {os.getppid()} -o comm=") or "zsh"
        path_entries = [p for p in os.environ.get("PATH", "").split(":") if p]
        dupes = sorted({p for p in path_entries if path_entries.count(p) > 1})
        missing_dirs = [p for p in path_entries if not os.path.isdir(p)]

        self.report["shell"] = {
            "SHELL_env": os.environ.get("SHELL", "unset"),
            "parent_process": parent_comm,
            "TERM": os.environ.get("TERM", "unset"),
            "COLORTERM": os.environ.get("COLORTERM", "unset"),
            "PATH_entries": len(path_entries),
            "PATH_duplicates": dupes,
            "PATH_missing_dirs": missing_dirs,
        }
        if dupes:
            self.flag("low", "path", f"{len(dupes)} duplicate PATH entries", "typeset -U path PATH in ~/.zshrc")

    def check_prompt(self):
        zshrc_path = os.path.expanduser("~/.zshrc")
        startup_time = None
        if has("zsh"):
            t0 = time.time()
            run("zsh -i -c exit", timeout=4)
            startup_time = round(time.time() - t0, 3)

        self.report["prompt"] = {
            "zsh_version": run("zsh --version") or "N/A",
            "starship_version": run("starship --version | head -1") or "N/A",
            "starship_config_present": os.path.isfile(os.path.expanduser("~/.config/starship.toml")),
            "zshrc_lines": run(f"wc -l < {zshrc_path}") if os.path.isfile(zshrc_path) else None,
            "interactive_startup_sec": startup_time,
        }
        if startup_time is not None and startup_time > 0.5:
            self.flag("medium", "shell-startup", f"zsh interactive startup took {startup_time}s", "Add zprof to ~/.zshrc")

    def check_packages(self):
        apt_upgradable = run("apt list --upgradable 2>/dev/null | tail -n +2 | wc -l", timeout=3) or "0"
        self.report["packages"] = {
            "upgradable_count": apt_upgradable,
            "dpkg_audit_issues": run("dpkg --audit 2>/dev/null", timeout=3),
            "held_packages": run("apt-mark showhold 2>/dev/null", timeout=3),
        }
        if apt_upgradable.isdigit() and int(apt_upgradable) > 20:
            self.flag("medium", "packages", f"{apt_upgradable} packages pending upgrade", "sudo apt update && sudo apt upgrade")

    def check_toolchain(self):
        self.report["toolchain"] = {
            "python": run("python3 --version"),
            "node": run("node --version"),
            "git": run("git --version"),
            "git_user": run("git config --get user.name"),
            "git_email": run("git config --get user.email"),
            "ssh_pub_keys": run("ls -1 ~/.ssh/*.pub 2>/dev/null"),
        }

    def check_power_tools(self):
        tools = ["fzf", "eza", "lsd", "gh", "bat", "rg", "tmux", "fd", "jq", "htop"]
        self.report["power_tools"] = {
            "installed": [t for t in tools if has(t)],
            "missing": [t for t in tools if not has(t)],
        }

    def run_all(self):
        self.check_system()
        self.check_network()
        self.check_shell()
        self.check_prompt()
        self.check_packages()
        self.check_toolchain()
        self.check_power_tools()
        self.findings.sort(key=lambda f: {"high": 0, "medium": 1, "low": 2}.get(f["severity"], 3))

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
                tag = self.color(f["severity"].upper(), sev_color.get(f["severity"], DIM))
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
