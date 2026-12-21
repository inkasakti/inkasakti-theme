"""Run from a Linux Frappe bench to install or upgrade the Inkasakti Delivery PWA (/delivery)."""
import argparse
import fcntl
import shutil
import subprocess
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[2]
APP = SOURCE / "delivery_app"


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def build_pwa():
    """The bundle (public/delivery, www/delivery.html) is not committed, so every deploy builds it."""
    if not (APP / "package.json").is_file():
        raise SystemExit("Sumber delivery_app tidak ditemukan pada checkout tema.")
    if shutil.which("yarn"):
        frozen = ["--frozen-lockfile"] if (APP / "yarn.lock").is_file() else []
        run("yarn", "install", *frozen, cwd=APP)
        run("yarn", "build", cwd=APP)
    elif shutil.which("npm"):
        run("npm", "ci" if (APP / "package-lock.json").is_file() else "install", cwd=APP)
        run("npm", "run", "build", cwd=APP)
    else:
        raise SystemExit("yarn atau npm diperlukan untuk membangun delivery_app.")
    for built in (SOURCE / "inkasakti_theme" / "public" / "delivery" / "sw.js", SOURCE / "inkasakti_theme" / "www" / "delivery.html"):
        if not built.is_file():
            raise SystemExit(f"Build delivery_app tidak menghasilkan {built}.")


def install(bench, site):
    result = subprocess.check_output(["bench", "--site", site, "list-apps"], text=True)
    installed = {line.split()[0] for line in result.splitlines() if line.strip()}
    if not {"erpnext", "inkasakti_theme"}.issubset(installed):
        raise SystemExit("Site memerlukan ERPNext dan Inkasakti Theme.")
    # The build lands in this checkout, so the bench must serve inkasakti_theme from it.
    if (bench / "apps" / "inkasakti_theme").resolve() != SOURCE:
        raise SystemExit("apps/inkasakti_theme pada bench bukan checkout ini; jalankan skrip dari checkout yang dipakai bench.")

    build_pwa()
    run("bench", "--site", site, "migrate")
    run("bench", "build", "--app", "inkasakti_theme")
    run("bench", "--site", site, "clear-cache")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("site")
    site = parser.parse_args().site
    bench = Path.cwd()
    if Path(site).name != site or not (bench / "sites" / site / "site_config.json").is_file():
        raise SystemExit("Jalankan dari direktori bench dengan nama site yang terdaftar.")
    with (bench / "sites" / ".inkasakti-delivery-install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        install(bench, site)
