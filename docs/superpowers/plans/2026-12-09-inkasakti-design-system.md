# Inkasakti Design System (ERPNext v16) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rombak fork FizMoh menjadi app Frappe `inkasakti_theme` yang berbasis token hitam-kuning Inkasakti, aman saat ERPNext di-update.

**Architecture:** Tiga lapisan CSS: token `--ik-*` (satu-satunya tempat nilai mentah) → peta variabel bawaan Frappe → gaya komponen per area (desk, web/login, spa). Isi menu, shortcut, dan angka dipisah ke `config.js`. Integrasi hanya lewat `hooks.py` + `after_request` di `inject.py`, tanpa menyentuh file inti.

**Tech Stack:** Frappe/ERPNext v16 hooks, CSS custom properties + `color-mix(in oklch)`, vanilla JS (jQuery dari Frappe), Python 3 stdlib `unittest`, Node 22 `node:test`, Pillow, font Archivo variable (OFL, `@fontsource-variable/archivo` 5.3.1).

**Spec:** `docs/superpowers/specs/2026-12-09-inkasakti-design-system-prd.md` dan `docs/superpowers/specs/2026-12-09-inkasakti-design-system-tdd.md`

## Global Constraints

- Nama app `inkasakti_theme`, path aset `/assets/inkasakti_theme`, prefix token `--ik-`, prefix class `ik-`.
- Tidak ada perubahan pada `apps/frappe`, `apps/erpnext`, `apps/hrms`; tidak ada monkey-patch, DocType, atau Custom Field.
- Hex/`rgb()` mentah hanya boleh ada di `inkasakti_theme/public/css/tokens.css` dan `inkasakti_theme/brand.py`.
- Override desk berada di bawah `html:not([data-theme="dark"])`; dark mode tetap default Frappe.
- `@layer` tidak dipakai (gaya Frappe tanpa layer akan menang).
- Teks di atas `--ik-yellow` selalu `--ik-black`; teks putih di atas kuning dilarang.
- Semua pasangan teks/latar ≥ 4,5:1, teks besar/komponen UI ≥ 3:1 (WCAG AA).
- `!important` hanya dengan komentar alasan di baris yang sama.
- Semua gerak dimatikan di `@media (prefers-reduced-motion: reduce)`. Efek "mengangkat" (`translateY`) saat hover pada kartu dihapus; hover cukup berupa perubahan warna atau garis.
- Teks UI baru dalam bahasa Inggris lewat `__()`, dengan terjemahan di `translations/id.csv`; *sentence case*, tanpa ALL CAPS.
- Logo horizontal dari pemilik: `docs/brand/logo-horizontal.png` (teks hitam, untuk latar terang) dan `docs/brand/logo-horizontal-on-dark.png` (turunan: hanya piksel hitam diganti putih). `BRAND.sidebar_logo` = `/assets/inkasakti_theme/brand/logo-horizontal-on-dark.png`; bila `null`, sidebar jatuh ke `mark.svg` + teks "Inkasakti".
- `V` di `hooks.py` = `__version__`; versi awal `1.0.0`.
- Branch kerja `inkasakti-design-system`; satu commit per task; merge ke `main` setelah Task 9.

## Review Focus

1. **Tombol primer Frappe dengan teks putih di atas kuning.** Frappe mewarnai teks `.btn-primary` putih, jadi teks tombol harus hitam di desk, login, dan SPA. Diuji di Task 3 (`test_primary_button_text_is_black`) dan Task 8.
2. **Pengguna tanpa izin baca DocType di config.** Item menu, shortcut, atau angka beranda harus hilang, bukan error atau angka "–" permanen. Diuji di Task 4 (`filter hides items the user cannot read`).
3. **App opsional tidak terpasang** (POS, Helpdesk, CRM, Manufacturing tanpa data). Shortcut atau menu yang bergantung app harus hilang. Diuji di Task 4 (`requires app`).
4. **Halaman `/hrms` yang dirender ulang** (cache, atau HRMS update mengubah `<head>`). Injeksi tidak boleh ganda dan tidak boleh merusak halaman bila pola regex tidak cocok. Diuji di Task 7 (`test_inject_is_idempotent`, `test_brand_hr_tolerates_missing_tags`).
5. **Dark mode.** Tidak boleh ada token kuning/canvas yang bocor ke dark mode. Diuji di Task 3 (`test_desk_overrides_scoped_to_light_mode`).

---

## File Structure

```
inkasakti_theme/
  __init__.py            __version__
  brand.py               konstanta brand untuk Python (NAME, HR_NAME, THEME_COLOR)
  hooks.py               include CSS/JS, logo, after_request
  inject.py              CSS ke SPA + branding PWA HR
  modules.txt, patches.txt
  translations/id.csv
  public/brand/          mark.svg, logo.png (logo-master), logo-horizontal.png, logo-horizontal-on-dark.png
  public/fonts/          archivo-latin-wdth-normal.woff2, archivo-latin-ext-wdth-normal.woff2, OFL.txt
  public/css/tokens.css  fonts (@font-face) + token
  public/css/frappe-map.css
  public/css/desk/{base,sidebar,controls,list-form,home,modules}.css
  public/css/web/login.css
  public/css/spa/{spa,hrms,pos}.css
  public/js/{config,icons,home,modules,hrms_install}.js
  public/hrms/           manifest.webmanifest, icon-192/512, apple-180, favicon-196, apple-splash-*.jpg
scripts/make_icons.py
tests/
  helpers.py             path konstanta + loader CSS
  test_tokens.py  test_contrast.py  test_brand.py  test_hooks.py  test_inject.py  test_icons.py
  js/config.test.mjs  js/home.test.mjs
```

Perintah uji gabungan (dipakai di setiap task):
`python3 -m unittest discover -s tests -v && node --test tests/js/`

---

### Task 1: Rename app, versi, brand.py, dan harness uji

**Files:**
- Move: `fizmoh_theme/` → `inkasakti_theme/` (`git mv`), termasuk `inkasakti_theme/fizmoh_theme/__init__.py` → `inkasakti_theme/inkasakti_theme/__init__.py` (modul Frappe)
- Modify: `pyproject.toml`, `inkasakti_theme/__init__.py`, `inkasakti_theme/hooks.py`, `inkasakti_theme/modules.txt`
- Create: `inkasakti_theme/brand.py`, `inkasakti_theme/public/brand/mark.svg` (salin `docs/brand/mark.svg`), `inkasakti_theme/public/brand/logo.png` (salin `docs/brand/logo-master.png`), `inkasakti_theme/public/brand/logo-horizontal.png` dan `logo-horizontal-on-dark.png` (salin dari `docs/brand/`), `tests/helpers.py`, `tests/test_hooks.py`
- Delete: `inkasakti_theme/public/images/` (logo FizMoh), `screenshots/`

**Interfaces:**
- Produces: `inkasakti_theme.__version__ == "1.0.0"`; `brand.NAME = "Inkasakti"`, `brand.HR_NAME = "Inkasakti HR"`, `brand.THEME_COLOR = "#16150F"`; `hooks.A = "/assets/inkasakti_theme"`, `hooks.V = __version__`; `tests/helpers.py` mengekspor `ROOT`, `APP` (Path), `PUBLIC` (Path), `read(rel) -> str`, `css_files() -> list[Path]`, `load_hooks() -> module` (memuat `hooks.py` dengan stub modul `inkasakti_theme`).

- [ ] **Step 1: Tulis test gagal di `tests/test_hooks.py`**
  - `test_app_identity`: `hooks.app_name == "inkasakti_theme"`, `hooks.app_title == "Inkasakti Theme"`, `hooks.app_publisher == "PT Inkasakti"`, `hooks.app_email == "it@inkasakti.co.id"`, `hooks.required_apps == ["erpnext"]`.
  - `test_version_drives_cache_key`: `hooks.V == inkasakti_theme.__version__ == "1.0.0"`.
  - `test_every_included_asset_exists`: setiap path di `app_include_css`, `app_include_js`, `web_include_css`, `app_logo_url`, dan `website_context["favicon"]` (tanpa `?v=`) ada di `PUBLIC`.
  - `test_pyproject_name`: `pyproject.toml` memuat `name = "inkasakti_theme"` dan tidak memuat `fizmoh.cloud`.
- [ ] **Step 2: Jalankan** `python3 -m unittest tests.test_hooks -v` → FAIL (`No module named inkasakti_theme` / assertion).
- [ ] **Step 3: Implementasi.** `git mv`; `__init__.py` berisi `__version__ = "1.0.0"`; `hooks.py` mengimpor `__version__` dan memakai `V = __version__`. Untuk sementara, include tetap menunjuk file CSS/JS yang ada (sudah dipindah folder), kecuali logo yang menunjuk `brand/logo.png` dan favicon `brand/mark.svg`. Di `pyproject.toml`: nama, authors `PT Inkasakti <it@inkasakti.co.id>`, URL `https://github.com/inkasakti/inkasakti-theme`. `modules.txt` = `Inkasakti Theme`. `import fizmoh_theme` di `inject.py` diganti `inkasakti_theme`.
- [ ] **Step 4: Jalankan** `python3 -m unittest tests.test_hooks -v` → PASS.
- [ ] **Step 5: Commit** `git checkout -b inkasakti-design-system` lalu `git commit -m "refactor: rename app to inkasakti_theme, versioned cache key"`

### Task 2: Token dan font

**Files:**
- Create: `inkasakti_theme/public/css/tokens.css`, `inkasakti_theme/public/fonts/archivo-latin-wdth-normal.woff2`, `.../archivo-latin-ext-wdth-normal.woff2`, `.../OFL.txt` (dari `npm pack @fontsource-variable/archivo@5.3.1`), `tests/test_tokens.py`, `tests/test_contrast.py`
- Delete: `public/css/fonts.css`, font IBM Plex Sans Arabic dan Jakarta

**Interfaces:**
- Produces (token di `:root`): warna `--ik-yellow #FFBA01`, `--ik-yellow-strong color-mix(in oklch, var(--ik-yellow), black 12%)`, `--ik-yellow-soft #FFF3CC`, `--ik-yellow-ink #8A6400`, `--ik-black #040001`, `--ik-night #16150F`, `--ik-canvas #F4F4F2`, `--ik-surface #FFFFFF`, `--ik-text var(--ik-black)`, `--ik-text-muted #5E5B55`, `--ik-text-on-dark #FFFFFF`, `--ik-text-on-dark-muted #A9A59C`, `--ik-line #DEDCD6`, `--ik-field-line #8C887F`, `--ik-success`, `--ik-danger`, `--ik-info` (dipilih implementer, lolos kontras ≥ 4,5:1 di putih dan canvas, dan bukan kuning/oranye); fokus `--ik-focus`; font `--ik-font: "Archivo", system-ui, sans-serif`, `--ik-wide: 112%`; skala `--ik-text-xs..3xl = 12,13,14,16,20,24,32px`; ruang `--ik-space-1..8 = 4,8,12,16,20,24,32,48px`; radius `--ik-radius-sm 8px`, `-md 14px`, `-lg 22px`, `-pill 999px`; bayangan `--ik-shadow-1`, `--ik-shadow-2`; gerak `--ik-ease`, `--ik-dur-fast 120ms`, `--ik-dur 200ms`. `@font-face` family `"Archivo"`, `font-stretch 62% 125%`, `font-weight 100 900`, `font-display swap`, dengan dua `unicode-range` (latin, latin-ext).
- `tests/test_contrast.py` mengekspor `PAIRS` (list `(fg_token, bg_token, min_ratio)`) yang diperluas oleh task berikutnya.

- [ ] **Step 1: Tulis test gagal.**
  - `test_tokens.py::test_no_raw_colors_outside_tokens`: regex `#[0-9a-fA-F]{3,8}\b|rgba?\(` tidak ditemukan di file CSS/JS mana pun di `public/` selain `tokens.css` (komentar diabaikan).
  - `test_tokens.py::test_every_used_token_is_defined`: setiap `var(--ik-…)` di CSS/JS terdefinisi di `tokens.css`.
  - `test_tokens.py::test_font_files_exist_and_no_arabic_font`: kedua woff2 Archivo ada; tidak ada file `IBMPlexSansArabic*` atau `jakarta*`.
  - `test_contrast.py::test_pairs_meet_wcag`: hitung rasio WCAG dari nilai hex di `tokens.css` untuk `PAIRS` = `[("--ik-black","--ik-yellow",4.5), ("--ik-text","--ik-canvas",4.5), ("--ik-text-muted","--ik-canvas",4.5), ("--ik-text-muted","--ik-surface",4.5), ("--ik-yellow-ink","--ik-surface",4.5), ("--ik-text-on-dark","--ik-night",4.5), ("--ik-text-on-dark-muted","--ik-night",4.5), ("--ik-yellow","--ik-night",3), ("--ik-field-line","--ik-surface",3), ("--ik-text","--ik-yellow-soft",4.5), ("--ik-success","--ik-surface",4.5), ("--ik-danger","--ik-surface",4.5), ("--ik-info","--ik-surface",4.5)]`.
  - `test_contrast.py::test_white_on_yellow_is_forbidden`: rasio `#FFFFFF` di atas `--ik-yellow` < 3 (bukti aturan), dan tidak ada file CSS yang memasangkan `color: var(--ik-text-on-dark)`/`var(--ik-surface)` dalam blok yang `background` sama dengan `var(--ik-yellow)`.
- [ ] **Step 2: Jalankan** `python3 -m unittest tests.test_tokens tests.test_contrast -v` → FAIL (`tokens.css` belum ada; hex di file lama). `test_no_raw_colors_outside_tokens` akan tetap gagal sampai Task 8 dan ditandai `@unittest.expectedFailure` dengan komentar `# removed in Task 8`.
- [ ] **Step 3: Implementasi** `tokens.css` dengan nilai di atas. Ganti `fonts.css` di `hooks.py` (`app_include_css` dan `web_include_css`) dengan `tokens.css` sebagai file pertama.
- [ ] **Step 4: Jalankan** test → PASS (kecuali expectedFailure).
- [ ] **Step 5: Commit** `git commit -m "feat: Inkasakti tokens and Archivo font"`

### Task 3: Peta Frappe + desk dasar dan kontrol

**Files:**
- Create: `public/css/frappe-map.css`, `public/css/desk/base.css`, `public/css/desk/controls.css`, `public/css/desk/list-form.css`, `public/css/desk/sidebar.css`
- Delete: `public/css/desk.css`, `public/css/pages.css` (isinya dipindah dan ditulis ulang dengan token)
- Modify: `hooks.py` (`app_include_css` = tokens, frappe-map, desk/base, desk/sidebar, desk/controls, desk/list-form, desk/home, desk/modules)
- Test: `tests/test_desk_css.py`

**Interfaces:**
- Consumes: token Task 2.
- Produces: variabel Frappe yang dipetakan (daftar di TDD §6.1) dan class penanda aktif `.ik-pillar` (pseudo-element batang 3px `--ik-yellow` + titik bulat 7px), dipakai Task 4 untuk menu aktif dan tab aktif.

- [ ] **Step 1: Tulis test gagal di `tests/test_desk_css.py`**
  - `test_frappe_variables_mapped`: `frappe-map.css` mendefinisikan setiap variabel di TDD §6.1 dan nilainya hanya `var(--ik-…)`/`color-mix(…var(--ik-…)…)`.
  - `test_primary_button_text_is_black`: `controls.css` memuat aturan untuk `.btn-primary` (termasuk `:hover`, `:focus-visible`, `:disabled`) dengan `color: var(--ik-black)`.
  - `test_desk_overrides_scoped_to_light_mode`: setiap aturan di `frappe-map.css` dan `desk/*.css` berada di dalam blok `html:not([data-theme="dark"])` (cek: file dibuka dengan selector itu dan tidak ada selector tingkat atas lain kecuali `@media`).
  - `test_focus_visible_and_reduced_motion`: `base.css` memuat `:focus-visible` dengan `box-shadow: var(--ik-focus)` dan blok `@media (prefers-reduced-motion: reduce)` yang mengatur `transition` dan `animation` ke `none`.
  - `test_no_hover_lift`: tidak ada `translateY(` di `public/css/desk/`.
  - `test_important_is_commented`: setiap baris yang memuat `!important` juga memuat `/*`.
- [ ] **Step 2: Jalankan** `python3 -m unittest tests.test_desk_css -v` → FAIL.
- [ ] **Step 3: Implementasi.** Pindahkan aturan dari `desk.css`/`pages.css` ke file per area sesuai TDD §6.2. Ganti setiap hex dengan token. Sidebar memakai `--ik-night` + teks on-dark; tab aktif dan item aktif memakai `.ik-pillar`. Hapus efek lift.
- [ ] **Step 4: Jalankan** test → PASS. Tambahkan pasangan kontras baru (`--ik-text-on-dark-muted` di `--ik-night` sudah ada) bila ada kombinasi baru.
- [ ] **Step 5: Commit** `git commit -m "feat: map Frappe desk variables to Inkasakti tokens"`

### Task 4: config.js, icons.js, beranda + sidebar

**Files:**
- Create: `public/js/config.js`, `public/js/icons.js`, `tests/js/config.test.mjs`, `tests/js/home.test.mjs`
- Modify: `public/js/home.js` (tulis ulang tanpa data hardcode, tanpa fitur `fizmoh_hr`), `public/css/home.css` → `public/css/desk/home.css`
- Modify: `hooks.py` (`app_include_js` = config.js, icons.js, home.js, modules.js — urutan ini wajib)

**Interfaces:**
- Produces `window.ik_config` dengan bentuk:
  - `BRAND: { name: "Inkasakti", mark: "/assets/inkasakti_theme/brand/mark.svg", sidebar_logo: "/assets/inkasakti_theme/brand/logo-horizontal-on-dark.png" }`
  - `FIGURES: [{ label, doctype, filters, route, icon, tone: "yellow"|"night"|"plain" }]`: 1) "Active sales orders" `Sales Order` `{docstatus:1, status:["not in",["Completed","Closed","Cancelled"]]}` tone yellow; 2) "Work orders in progress" `Work Order` `{docstatus:1, status:["in",["Not Started","In Process"]]}` tone night (Bin tidak punya `item_group`, sehingga stok kain tidak bisa dihitung dengan `frappe.db.count`; stok kain lewat shortcut laporan Stock Balance); 3) "Present today" `Attendance` `{status:"Present", attendance_date: "today", docstatus:1}` (nilai `"today"` diubah jadi tanggal hari ini oleh `home.js`); 4) "Unpaid sales invoices" `Sales Invoice` `{docstatus:1, outstanding_amount:[">",0]}`.
  - `SHORTCUTS: [{ label, route, doctype, perm: "read"|"create", icon, app? }]`: New sales order, New sales invoice, Stock entry, New work order (`app` tidak perlu; doctype `Work Order`), New employee, Apply for leave.
  - `MENU: [{ title, icon, links: [{ label, route, doctype }] }]` urutan: Sales, Buying, Stock, Manufacturing (BOM, Work Order, Job Card, Production Plan), Employees and attendance, Payroll, Accounting, Reports, Settings.
  - `MODULES` dan `ALIAS` (dipindah dari `modules.js`, tanpa field `colour`; entri Oman/kafe/WPS/Gratuity dihapus; tambah modul "Manufacturing" dengan BOM/Work Order/Job Card).
- Produces `window.ik_icons = { svg(name) -> string }`.
- Produces di `home.js`: `ik_home.filter(items, ctx) -> items` (fungsi murni; `ctx = { can_read(doctype), can_create(doctype), has_app(app) }`), `ik_home.render()`.

- [ ] **Step 1: Tulis test gagal (Node, `node:test`, muat file dengan `vm` dan `window` palsu).**
  - `config.test.mjs`: "every menu link and figure has label, route starting with /desk or /, and doctype"; "no FizMoh-only entries" (tidak ada `fizmoh`, `Cafe`, `Gratuity`, `WPS`, `Document gallery`); "Manufacturing menu has BOM, Work Order, Job Card"; "no module defines colour"; "BRAND.sidebar_logo points to an existing file under public/brand".
  - `home.test.mjs`: "filter hides items the user cannot read" (`can_read` false untuk `Sales Invoice` → item hilang); "filter uses can_create for perm create"; "requires app" (item dengan `app:"helpdesk"` hilang bila `has_app` false); "sidebar uses mark plus name when sidebar_logo is null, img when set" (render ke string lewat `ik_home.sidebar_html(config, ctx)`); "escapes labels" (label `<b>` keluar ter-escape).
- [ ] **Step 2: Jalankan** `node --test tests/js/` → FAIL.
- [ ] **Step 3: Implementasi** `config.js`, `icons.js` (path SVG dari `home.js`/`modules.js` lama digabung), `home.js` dengan `filter`, `sidebar_html`, `render`. Kartu angka memakai class `ik-figure--yellow|night|plain`. Kesalahan `frappe.db.count` → kartu dihapus. Hapus `android`, `popup`, `attendance`.
- [ ] **Step 4: Jalankan** `node --test tests/js/` dan `python3 -m unittest discover -s tests` → PASS.
- [ ] **Step 5: Commit** `git commit -m "feat: config-driven home dashboard and sidebar"`

### Task 5: Header modul

**Files:**
- Modify: `public/js/modules.js` (baca `window.ik_config.MODULES/ALIAS`, hapus `CONFIG` inline dan `style="--fz-accent"`), `public/css/modules.css` → `public/css/desk/modules.css`
- Test: `tests/js/modules.test.mjs`

**Interfaces:**
- Consumes: `ik_config.MODULES`, `ik_config.ALIAS`, `ik_icons.svg`, `ik_home.filter`.
- Produces: `ik_module.build(name, ctx) -> string|null`.

- [ ] **Step 1: Tulis test gagal** `modules.test.mjs`: "build returns null for unknown module"; "build for Manufacturing lists BOM figure"; "no inline style attribute in output"; "unreadable doctypes are filtered out".
- [ ] **Step 2: Jalankan** `node --test tests/js/modules.test.mjs` → FAIL.
- [ ] **Step 3: Implementasi** `build` mengembalikan string HTML (dibungkus jQuery oleh pemanggil). Ikon modul: lingkaran `--ik-yellow-soft` + ikon `--ik-yellow-ink`.
- [ ] **Step 4: Jalankan** → PASS.
- [ ] **Step 5: Commit** `git commit -m "feat: uniform module headers from config"`

### Task 6: Halaman login

**Files:**
- Modify: `public/css/login.css` → `public/css/web/login.css`; `hooks.py` (`web_include_css` = tokens.css, web/login.css)
- Test: `tests/test_login_css.py`

- [ ] **Step 1: Tulis test gagal:** `test_scoped_to_login_pages` (semua aturan di bawah `body[data-path="login"], body[data-path="update-password"]`); `test_login_button_yellow_with_black_text` (`.btn-login` `background: var(--ik-yellow)` dan `color: var(--ik-black)`); `test_navbar_hidden_only_on_login`.
- [ ] **Step 2: Jalankan** `python3 -m unittest tests.test_login_css -v` → FAIL.
- [ ] **Step 3: Implementasi** sesuai TDD §6.4 (canvas, kartu `--ik-surface` radius md, logo `brand/logo-horizontal.png` lebar maks 240px, judul `font-stretch: var(--ik-wide)`).
- [ ] **Step 4: Jalankan** → PASS.
- [ ] **Step 5: Commit** `git commit -m "feat: Inkasakti login page"`

### Task 7: App HR (PWA): ikon, manifest, inject, terjemahan

**Files:**
- Create: `scripts/make_icons.py`, `inkasakti_theme/translations/id.csv`, `tests/test_icons.py`, `tests/test_inject.py`
- Modify: `inject.py`, `public/hrms/manifest.webmanifest`, `public/js/hrms_install.js`, `public/css/hrms.css` → `public/css/spa/hrms.css`
- Regenerate: semua file di `public/hrms/*.png|jpg`

**Interfaces:**
- Consumes: `brand.HR_NAME`, `brand.THEME_COLOR`, `docs/brand/mark.svg`.
- Produces: `make_icons.main(mark_svg: Path, out_dir: Path) -> list[Path]` (render via `rsvg-convert`, splash dengan Pillow: latar `#16150F`, mark kuning di tengah dengan tinggi 28% sisi pendek); `inject.links(app) -> str`, `inject.brand_hr(html) -> str`, `inject.after_request(response, request)`.

- [ ] **Step 1: Tulis test gagal.**
  - `test_icons.py::test_all_icon_sizes`: `icon-192.png` 192², `icon-512.png` 512², `apple-180.png` 180², `favicon-196.png` 196², dan setiap `apple-splash-W-H.jpg` berukuran persis W×H (set nama file sama dengan yang ada sekarang); piksel tengah splash berwarna kuning brand (toleransi ±8), piksel pojok `#16150F`.
  - `test_inject.py` (stub modul `frappe` dengan `get_installed_apps()` dan objek response/request palsu): `test_hr_title_and_manifest` (`<title>Inkasakti HR</title>`, `theme-color` = `brand.THEME_COLOR`, manifest → `/assets/inkasakti_theme/hrms/manifest.webmanifest?v=1.0.0`); `test_inject_is_idempotent` (memanggil `after_request` dua kali → tag `<link>` theme hanya muncul sekali); `test_brand_hr_tolerates_missing_tags` (HTML tanpa `<title>`/manifest → tidak error, HTML dikembalikan dengan link CSS); `test_non_html_untouched` (mimetype JSON → data tidak berubah); `test_no_apk_flag` (output tidak memuat `data-apk`).
  - `test_brand.py::test_manifest_names`: manifest `name`/`short_name` = `Inkasakti HR`, `theme_color` = `#16150F`, `background_color` = `#16150F`.
  - `test_brand.py::test_translations_cover_new_strings`: setiap string `__("…")` di `public/js/*.js` ada di kolom pertama `translations/id.csv`; termasuk `Login to Frappe HR,Masuk ke Inkasakti HR`.
- [ ] **Step 2: Jalankan** `python3 -m unittest tests.test_icons tests.test_inject tests.test_brand -v` → FAIL.
- [ ] **Step 3: Implementasi.** `inject.py` mengambil nama dan warna dari `brand.py`; cabang `fizmoh_hr`/`data-apk` dihapus. `hrms_install.js`: hapus jalur APK, teks lewat `__()`. Jalankan `python3 scripts/make_icons.py docs/brand/mark.svg inkasakti_theme/public/hrms`. Isi `id.csv`.
- [ ] **Step 4: Jalankan** → PASS.
- [ ] **Step 5: Commit** `git commit -m "feat: Inkasakti HR app branding and icons"`

### Task 8: SPA (POS, CRM, Helpdesk) dan pembersihan hex terakhir

**Files:**
- Modify: `public/css/spa.css` → `public/css/spa/spa.css`, `public/css/pos.css` → `public/css/spa/pos.css`; `inject.py` (`links()` menyisipkan `tokens.css` lalu `spa/spa.css` lalu `spa/<app>.css`)
- Modify: `tests/test_tokens.py` (hapus `expectedFailure`)

- [ ] **Step 1: Hapus `@unittest.expectedFailure`** dari `test_no_raw_colors_outside_tokens`; tambah `test_spa_primary_text_black` (aturan tombol primer di `spa.css` memakai `color: var(--ik-black)`) dan `test_inject_links_order` di `test_inject.py` (urutan `tokens.css` < `spa/spa.css` < `spa/pos.css` untuk app `pos`).
- [ ] **Step 2: Jalankan** `python3 -m unittest discover -s tests -v` → FAIL (hex sisa di spa/pos).
- [ ] **Step 3: Implementasi** penggantian hex → token; selector frappe-ui dipertahankan seperlunya (TDD §6.6); hapus lift `translateY`.
- [ ] **Step 4: Jalankan** seluruh suite (`python3 -m unittest discover -s tests -v && node --test tests/js/`) → PASS; `grep -rniI fizmoh --exclude-dir=.git .` hanya menemukan `LICENSE`, `NOTICE.md`, `docs/`.
- [ ] **Step 5: Commit** `git commit -m "feat: SPA styling on tokens, no raw colors left"`

### Task 9: Dokumentasi, preview, rilis

**Files:**
- Modify: `README.md` (Bahasa Indonesia: pasang, update, ganti logo horizontal lewat `BRAND.sidebar_logo`, ubah token, jalankan test), `NOTICE.md` (kredit fork FizMoh; aset brand Inkasakti bukan MIT), `LICENSE` (tambahkan baris hak cipta PT Inkasakti, pertahankan FizMoh)
- Create: `docs/design-system.md` (katalog token + aturan kuning + pilar), `docs/preview.html` (memuat `../inkasakti_theme/public/css/tokens.css` dan menampilkan palet, skala teks, tombol primer/default, input, kartu figure 3 tone, sidebar dengan pilar)
- Test: `tests/test_brand.py::test_no_fizmoh_branding` (grep semua file kecuali `LICENSE`, `NOTICE.md`, `docs/`)

- [ ] **Step 1: Tulis test gagal** `test_no_fizmoh_branding` dan `test_readme_has_install_commands` (README memuat `bench get-app https://github.com/inkasakti/inkasakti-theme` dan `install-app inkasakti_theme`).
- [ ] **Step 2: Jalankan** → FAIL.
- [ ] **Step 3: Tulis dokumen dan preview.** Render `docs/preview.html` dengan Playwright/Chromium (lebar 1280 dan 390) untuk tinjauan visual; tangkapan layar dikirim ke pemilik, tidak di-commit.
- [ ] **Step 4: Jalankan seluruh suite** → PASS.
- [ ] **Step 5: Commit, merge, tag, push**
```bash
git commit -m "docs: README, design system catalog, preview"
git checkout main && git merge --no-ff inkasakti-design-system
git tag v1.0.0 && git -c push.negotiate=true push origin main --tags
```
Lalu kirim ke pemilik perintah pemasangan dari TDD §9 dan daftar cek manual TDD §8.
