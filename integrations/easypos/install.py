"""Install the pinned Inkasakti POS terminal from the root of a Frappe bench."""
import argparse
import subprocess
from pathlib import Path


UPSTREAM = "https://github.com/aashishvashisht6/EasyPOS.git"
REVISION = "a637bfca32a108a0ff24445bfdc9de81ed6c9c6f"
PATCH = Path(__file__).resolve().with_name("inkasakti.patch")


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def install(site):
    bench = Path.cwd()
    if not (bench / "sites" / site / "site_config.json").is_file():
        raise SystemExit("Jalankan dari direktori bench dengan nama site yang terdaftar.")
    apps = bench / "apps"
    installed = subprocess.check_output(["bench", "--site", site, "list-apps"], text=True)
    installed = {line.split()[0] for line in installed.splitlines() if line.strip()}
    if not {"erpnext", "inkasakti_theme"}.issubset(installed):
        raise SystemExit("Site memerlukan ERPNext dan Inkasakti Theme.")
    if not (apps / "payments").exists():
        run("bench", "get-app", "https://github.com/frappe/payments.git")
    app = apps / "easy_pos"
    if not app.exists():
        run("bench", "get-app", "--skip-assets", "--branch", "develop", UPSTREAM)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=app, text=True).strip()
    if head != REVISION:
        dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=app)
        if dirty or "easy_pos" in installed:
            raise SystemExit("Checkout EasyPOS yang sudah ada berbeda dari revisi integrasi. Periksa sebelum mengganti versi.")
        run("git", "fetch", UPSTREAM, REVISION, cwd=app)
        run("git", "checkout", "--detach", REVISION, cwd=app)
    applied = subprocess.run(["git", "apply", "--reverse", "--check", str(PATCH)], cwd=app, capture_output=True)
    if applied.returncode:
        run("git", "apply", "--check", str(PATCH), cwd=app)
        run("git", "apply", str(PATCH), cwd=app)
    for dependency in ("payments", "easy_pos"):
        if dependency not in installed:
            run("bench", "--site", site, "install-app", dependency)
    run("bench", "--site", site, "migrate")
    run("yarn", "install", "--frozen-lockfile", cwd=app / "posapp")
    run("bench", "build", "--app", "easy_pos")
    entry = app / "easy_pos" / "www" / "posapp.html"
    if not entry.is_file() or "POS Inkasakti" not in entry.read_text():
        run("yarn", "build", cwd=app / "posapp")
    run("bench", "--site", site, "clear-cache")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("site")
    install(parser.parse_args().site)
