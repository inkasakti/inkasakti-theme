"""Run from a Linux Frappe bench to install or upgrade the Inkasakti POS terminal."""
import argparse
import fcntl
import subprocess
from datetime import datetime, timezone
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[2] / "terminal"


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def link_terminal(bench):
    target = bench / "apps" / "easy_pos"
    if target.resolve() == SOURCE:
        return
    if target.exists() or target.is_symlink():
        if not (target / "easy_pos" / "hooks.py").is_file():
            raise SystemExit(f"Path {target} tidak dikenali sebagai aplikasi easy_pos.")
        backup_dir = bench / "archived" / "inkasakti-pos"
        backup_dir.mkdir(parents=True, exist_ok=True)
        suffix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = backup_dir / f"easy_pos-{suffix}"
        target.rename(backup)
        print(f"Checkout sebelumnya disimpan di {backup}", flush=True)
        try:
            target.symlink_to(SOURCE, target_is_directory=True)
        except OSError:
            backup.rename(target)
            raise
    else:
        target.symlink_to(SOURCE, target_is_directory=True)


def install(bench, site):
    if not (SOURCE / "easy_pos" / "hooks.py").is_file():
        raise SystemExit("Sumber terminal v3 tidak ditemukan pada checkout tema.")
    result = subprocess.check_output(["bench", "--site", site, "list-apps"], text=True)
    installed = {line.split()[0] for line in result.splitlines() if line.strip()}
    if not {"erpnext", "inkasakti_theme"}.issubset(installed):
        raise SystemExit("Site memerlukan ERPNext dan Inkasakti Theme.")
    if not (bench / "apps" / "payments").exists():
        run("bench", "get-app", "https://github.com/frappe/payments.git")

    link_terminal(bench)
    run("bench", "pip", "install", "-e", str(SOURCE))
    apps_file = bench / "sites" / "apps.txt"
    registered = apps_file.read_text().splitlines()
    if "easy_pos" not in registered:
        with apps_file.open("a") as out:
            out.write("\neasy_pos\n")
    for app in ("payments", "easy_pos"):
        if app not in installed:
            run("bench", "--site", site, "install-app", app)
    run("bench", "--site", site, "migrate")
    run("yarn", "install", "--frozen-lockfile", cwd=SOURCE / "posapp")
    run("yarn", "build", cwd=SOURCE / "posapp")
    run("bench", "build", "--app", "easy_pos")
    run("bench", "--site", site, "clear-cache")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("site")
    site = parser.parse_args().site
    bench = Path.cwd()
    if Path(site).name != site or not (bench / "sites" / site / "site_config.json").is_file():
        raise SystemExit("Jalankan dari direktori bench dengan nama site yang terdaftar.")
    with (bench / "sites" / ".inkasakti-pos-install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        install(bench, site)
