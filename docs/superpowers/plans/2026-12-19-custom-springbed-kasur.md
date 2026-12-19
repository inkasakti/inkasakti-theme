# Custom Springbed dan Kasur Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mengaktifkan kategori Springbed (dengan dipan springbed opsional) dan Kasur di halaman `/posapp/custom`, harga dari Item Price, memakai alur keranjang/draft/Sales Order + DP yang sudah ada.

**Architecture:** Rumus murni baru di `custom_order/rules.py`. Katalog dan hitung harga tiga kategori baru di modul baru `custom_order/bed.py`; `api.py` hanya mendelegasikan. Settings Single bertambah field dan 3 child table. Frontend: form per kategori, `specsFromForm` murni di `utils/customOrder.js`, halaman memegang 1–2 spec/quote sekaligus.

**Tech Stack:** Frappe 16 / ERPNext 16 (Python, unittest dengan `tests/frappe_stub`), React 19 + Vite (posapp), `node --test`.

**Spec:** `docs/superpowers/specs/2026-12-19-custom-springbed-kasur-design.md` (lanjutan dari `docs/superpowers/specs/2026-12-17-produk-custom-design.md`).

## Global Constraints

- Harga hanya dihitung di server dari Item Price; tidak ada angka harga di kode atau frontend.
- Kombinasi tanpa harga ditolak; tidak pernah memakai harga ukuran lain ("{label} tidak tersedia untuk ukuran {acuan}.").
- Item JS 1–JS 9 dan JD yang ada dipakai ulang; tidak membuat item duplikat.
- Nama Price List mengikuti pola yang ada: `Custom Springbed | Motif`, `Custom Springbed | Knitting`, `Custom Springbed | Latex 1.5`, `Custom Springbed | Latex 2.5`, `Custom Dipan Springbed`, `Custom Kasur`.
- Item baru: template `CS-DIPAN-SB-SINGLE-BED-MOTIF`, `CS-DIPAN-SB-CONFY`, `CS-DIPAN-SB-STANDAR`, `CS-DIPAN-SB-STANDAR-TANPA-SANDARAN` (varian `-90`…`-200`, atribut `Size`, grup `Custom | Dipan Springbed`, non-stock, UOM `Pcs`); tambahan `CS-TAMBAH-SANDARAN-KAYU`, `CS-TAMBAH-KANCING`, `CS-TAMBAH-SINGLE-BED-KNITTING` (grup `Custom | Tambahan`, non-stock, harga di `price_list_tambahan`).
- Twin: lebar > ukuran twin terbesar ditolak ("Springbed Twin maksimal 120 cm."); dipan springbed tidak untuk twin.
- Kasur: hanya kolom biru (Update 2026); HQ tanpa harga = nonaktif.
- Pesan untuk kasir dalam Bahasa Indonesia; teks UI baru lewat `__()` dan masuk `terminal/easy_pos/locale/main.pot` + `id.po`.
- Tes: `PYTHONUTF8=1 python -m unittest discover -s tests` dan `node --test tests/js/*.test.mjs` hijau; lint posapp tidak melebihi baseline (1 error escpos.js, 1 warning Closing); `build` posapp lulus.
- Pola kode sofa/dipan dipertahankan: `rules.py` tanpa frappe, akses data lewat helper `api._rows/_prices/_variants/_attribute_map`, settings lewat `settings.load()`.

## Review Focus

- Lebar yang dibulatkan ke ukuran tanpa harga (Latex, lebar 95 → acuan 100) harus ditolak, bukan naik ke 120. (Task 1, Task 3)
- Dipan Confy lebar 90/100: ditolak walau 120 berharga; ukuran baku = semua varian `Size`, bukan hanya yang berharga. (Task 3)
- Draft dimuat ulang: `compute(hasil["spesifikasi"])` untuk springbed/dipan springbed/kasur menerima kunci tambahan (`konfigurasi`, `tambahan`, `ukuran`, `nama`) dan memberi total sama. (Task 3)
- `custom_ik_kain` adalah Link ke Item: baris springbed/kasur/dipan springbed tidak boleh mengisi nama jenis kain ("Latex 1.5") ke field itu. (Task 3)
- Kasur HQ / item tanpa harga: katalog menandai nonaktif, `compute` menolak. (Task 3)

---

### Task 1: Rumus ukuran murni

**Files:**
- Modify: `inkasakti_theme/custom_order/rules.py`
- Test: `tests/test_custom_order_rules.py`

**Interfaces:**
- Produces:
  - `size_quote(prices_by_size: dict, width, label: str, prorata: bool = True, extras: tuple = ()) -> Quote`. `prices_by_size` = {ukuran: harga atau None}; semua kunci adalah ukuran baku. `extras` = tuple `(label, amount)` dihitung apa adanya (tidak diprorata). `Quote.base_size` = acuan.
  - `aksesori_quote(price, label="Aksesori") -> Quote` (parameter `label` baru, default sama).

- [ ] **Step 1: Tulis tes gagal** di `tests/test_custom_order_rules.py`:
  - `test_size_quote_rounds_up`: `{90: 2198000, 120: 2798000}`, lebar 95, label "Springbed Motif" → `unit_total == 2798000`, `base_size == 120`, baris pertama berlabel memuat "acuan 120".
  - `test_size_quote_unpriced_base_rejected`: `{90: None, 100: None, 120: 4384000}`, lebar 95, label "Latex 1.5" → `RuleError` dengan pesan tepat `"Latex 1.5 tidak tersedia untuk ukuran 100."`.
  - `test_size_quote_prorata`: `{200: 5155000}`, lebar 220 → `unit_total == round(5155000*220/200)` = 5670500.
  - `test_size_quote_no_prorata_rejects`: `{90: 1, 120: 2}`, lebar 130, label "Springbed Twin", `prorata=False` → pesan `"Springbed Twin maksimal 120 cm."`.
  - `test_size_quote_extras`: `{120: 2714000}`, lebar 120, extras `(("Kolam", 636000), ("Laci × 2", 1904000))` → total 5254000, 3 baris.
  - `test_aksesori_quote_label`: `aksesori_quote(306000, "Kasur")` → baris label "Kasur", total 306000.
- [ ] **Step 2: Jalankan, pastikan gagal.** `PYTHONUTF8=1 python -m unittest tests.test_custom_order_rules -v` → FAIL (`size_quote` tidak ada).
- [ ] **Step 3: Implementasi** di `rules.py` memakai `size_base` dan `_rp`. Lebar label pakai format `{width:g}` seperti `dipan_quote`. Baris dasar: `f"{label} lebar {w} cm (acuan {base})"`.
- [ ] **Step 4: Jalankan, pastikan lulus**, lalu seluruh suite `PYTHONUTF8=1 python -m unittest discover -s tests` → OK.
- [ ] **Step 5: Commit** `feat(custom): rumus harga ukuran untuk springbed`.

### Task 2: Settings dan grup item

**Files:**
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_custom_springbed_ukuran/` (`__init__.py`, `.json`, `.py`), `.../inkasakti_custom_springbed_kain/`, `.../inkasakti_custom_kasur/` (pola sama dengan `inkasakti_custom_tingkat_bahan`)
- Modify: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_custom_settings/inkasakti_custom_settings.json`, `inkasakti_theme/custom_order/settings.py`, `inkasakti_theme/custom_order/install.py`
- Test: `tests/test_custom_order_settings.py`, `tests/test_custom_order_install.py`

**Interfaces:**
- Produces (field `Settings` baru, nama persis):
  - `springbed_ukuran: tuple` — tuple `(item: str, lebar: int, twin: bool)` urut tabel.
  - `springbed_kain: dict` — {nama: price_list}, urut tabel (dict mempertahankan urutan).
  - `price_list_dipan_springbed: str`, `item_sandaran_kayu: str`, `item_kancing: str`, `item_single_bed_knitting: str`, `model_single_bed: str`.
  - `kasur: tuple` — tuple `(item: str, kelas: str, ukuran: str)` urut tabel.
  - `price_list_kasur: str`.
- Child DocType: `Inkasakti Custom Springbed Ukuran` (item Link Item reqd, lebar Int reqd, twin Check); `Inkasakti Custom Springbed Kain` (nama Data reqd, price_list Link Price List reqd); `Inkasakti Custom Kasur` (item Link Item reqd, kelas Select `Biasa\nSuper\nHQ` reqd, ukuran Data reqd). Field settings tabel: `springbed_ukuran`, `springbed_kain`, `kasur`; dalam section baru "Springbed" dan "Kasur".
- `install.SUB_GROUPS` bertambah `"Dipan Springbed"`.

- [ ] **Step 1: Tulis tes gagal:** di `test_custom_order_settings.py` tambah kasus `load()` dengan baris contoh tiap tabel baru → nilai field baru sesuai (termasuk urutan `springbed_kain` dan `twin` jadi `bool`), dan kasus dokumen kosong → tuple/dict kosong dan string `None`. Di `test_custom_order_install.py`: `Custom | Dipan Springbed` dibuat di bawah `Custom`.
- [ ] **Step 2: Jalankan, pastikan gagal.**
- [ ] **Step 3: Implementasi** JSON DocType + `settings.load()` + `SUB_GROUPS`.
- [ ] **Step 4: Jalankan seluruh suite** → OK.
- [ ] **Step 5: Commit** `feat(custom): settings springbed dan kasur`.

### Task 3: Katalog dan hitung harga server

**Files:**
- Create: `inkasakti_theme/custom_order/bed.py`
- Modify: `inkasakti_theme/custom_order/api.py`, `inkasakti_theme/custom_order/orders.py` (`build_lines`)
- Test: `tests/test_custom_order_bed.py` (baru, pola fixture seperti `tests/test_custom_order_api.py`), `tests/test_custom_order_api.py`, `tests/test_custom_order_orders.py`

**Interfaces:**
- Consumes: `rules.size_quote`, `rules.aksesori_quote(price, label)` (Task 1); field `Settings` baru (Task 2).
- Produces:
  - `api.KATEGORI_GRUP` tetap untuk Sofa/Dipan; `KATEGORI_NONAKTIF` dihapus; kategori sah = `Sofa`, `Dipan`, `Springbed`, `Dipan Springbed`, `Kasur`. `get_catalog` hanya menerima `Sofa`, `Dipan`, `Springbed`, `Kasur` (katalog Springbed sudah memuat dipan springbed).
  - `bed.catalog_springbed(cfg) -> dict`:
    `{"kategori": "Springbed", "aktif": True, "ukuran": [int], "ukuran_twin": [int], "kain": [{"nama": str, "ukuran": [int berharga non-twin], "ukuran_twin": [int berharga twin]}], "dipan": [{"item_code", "item_name", "ukuran": [int berharga], "single_bed_knitting": bool}], "tambahan": {"laci": bool, "kolam": bool, "sandaran_kayu": bool, "kancing": bool, "single_bed_knitting": bool}}` (bool tambahan = punya harga).
  - `bed.catalog_kasur(cfg) -> dict`: `{"kategori": "Kasur", "aktif": True, "kelas": [{"kelas": "Biasa"|"Super"|"HQ", "aktif": bool, "items": [{"item_code", "item_name", "ukuran", "harga": float|None}]}]}`; urutan kelas Biasa, Super, HQ; kelas tanpa satu pun harga → `aktif: False`.
  - `bed.compute(spec: dict, cfg) -> dict` untuk tiga kategori baru, mengembalikan bentuk yang sama dengan `api.compute` (`item_code`, `qty`, `unit_total`, `lines`, `base_size`, `spesifikasi`, `modal`) plus `nama`.
  - Bentuk spec masuk:
    - Springbed: `{"kategori": "Springbed", "kain": str, "lebar": number, "twin": bool, "qty": int}`
    - Dipan Springbed: `{"kategori": "Dipan Springbed", "model": str, "lebar": number, "qty": int, "laci": int, "kolam": bool, "sandaran_kayu": bool, "kancing": bool, "single_bed_knitting": bool, "springbed": str|""}`
    - Kasur: `{"kategori": "Kasur", "item": str, "qty": int}`
  - `spesifikasi` hasil = spec ternormalisasi + `konfigurasi`, `tambahan`, `ukuran` (teks untuk produksi). Nilai: Springbed `ukuran` "120 cm" / "120 cm Twin", `konfigurasi` "Kain Latex 1.5"; Dipan Springbed `ukuran` "{lebar} cm", `konfigurasi` nama model, `tambahan` daftar tambahan; Kasur `ukuran` dari tabel (mis. "190×90×10"), `konfigurasi` kelas.
  - `api.compute` menambah `nama` untuk Sofa/Dipan: `f"{model.item_name} / {bahan.item_name}{' ' + warna if warna}"`. Springbed: `f"Springbed {kain} {ukuran}"`; Dipan Springbed: `f"{model.item_name} {lebar} cm"`; Kasur: `f"{item_name} {ukuran}"`.
  - `orders.build_lines`: `custom_ik_kain` diisi hanya untuk Sofa/Dipan (selain itu ""); `custom_ik_ukuran` = `spec.get("ukuran")` bila ada, selain itu perilaku lama (Dipan: "{lebar} cm").

- [ ] **Step 1: Tulis tes gagal** di `tests/test_custom_order_bed.py` dengan fixture: JS 1 (90), JS 2 (100), JS 3 (120), JS 9 (200), JS 6 (90 twin), JS 8 (120 twin); kain Motif (semua berharga) dan Latex 1.5 (hanya 120, 200); dipan `CS-DIPAN-SB-STANDAR` (90…200 berharga) dan `CS-DIPAN-SB-CONFY` (varian 90, 100, 120; hanya 120 berharga); tambahan laci/kolam/sandaran/kancing/single bed knitting berharga; kasur JD 03 (Biasa, 306000), JD 43 (Super, 347000), JD 73 (HQ, tanpa harga). Tes:
  - `test_springbed_motif_round_up`: Motif lebar 95 → item `JS 2`, total 2400000 (harga fixture JS 2), `spesifikasi["ukuran"] == "100 cm"`.
  - `test_springbed_latex_unpriced_rejected`: Latex 1.5 lebar 95 → throw berisi "Latex 1.5 tidak tersedia untuk ukuran 100".
  - `test_springbed_prorata_above_200`: Motif lebar 220 → total = harga JS 9 × 220/200 dibulatkan.
  - `test_springbed_twin_max`: twin lebar 130 → throw "Springbed Twin maksimal 120 cm."; twin lebar 100 → item `JS 8`, `ukuran == "120 cm Twin"`.
  - `test_dipan_springbed_confy_small_rejected`: Confy lebar 90 → throw "tidak tersedia untuk ukuran 90".
  - `test_dipan_springbed_extras`: Standar lebar 120, laci 2, kolam, sandaran, kancing → total = harga + 2×laci + kolam + sandaran + kancing; `tambahan` memuat "Laci × 2".
  - `test_single_bed_knitting_only_for_model`: Standar + `single_bed_knitting` → throw; `CS-DIPAN-SB-SINGLE-BED-MOTIF` + knitting → baris "Single Bed Knitting".
  - `test_dipan_springbed_twin_partner_rejected`: `springbed: "JS 8"` → throw "Dipan springbed tidak tersedia untuk Twin."
  - `test_kasur_priced_and_hq_rejected`: JD 03 → total 306000, `konfigurasi == "Biasa"`; JD 73 → throw.
  - `test_catalog_kasur_hq_inactive` dan `test_catalog_springbed_latex_sizes`: Latex `ukuran == [120, 200]`, Confy `ukuran == [120]`.
  - `test_recompute_from_spesifikasi`: untuk tiap kategori, `compute(r["spesifikasi"])["unit_total"] == r["unit_total"]`.
  - `test_modal_hidden_without_role`: `api.quote` Springbed mengosongkan `modal` untuk Kasir POS.
  Di `test_custom_order_orders.py`: `test_build_lines_springbed_no_kain_link`: spesifikasi Springbed `kain "Latex 1.5"` → `custom_ik_kain == ""`, `custom_ik_ukuran == "120 cm"`. Di `test_custom_order_api.py`: tes lama yang memakai `KATEGORI_NONAKTIF`/Springbed nonaktif diganti dengan `get_catalog("Kasur")["aktif"] is True`.
- [ ] **Step 2: Jalankan, pastikan gagal.** `PYTHONUTF8=1 python -m unittest tests.test_custom_order_bed -v`.
- [ ] **Step 3: Implementasi `bed.py`**, dispatch di `api.get_catalog`/`api.compute` (`api._spec` tetap untuk Sofa/Dipan; validasi spec kategori baru di `bed.py` dengan pesan sama gaya `_int`/`_width`, kunci tak dikenal diabaikan), `nama` di hasil, dan `build_lines`. Ukuran baku dipan springbed = semua varian `Size` template; harga hilang = `None` ke `size_quote`. Harga tambahan kosong = throw "Harga {kode} belum diisi di Item Price." seperti `_dipan`.
- [ ] **Step 4: Jalankan seluruh suite** → OK.
- [ ] **Step 5: Commit** `feat(custom): katalog dan harga springbed, dipan springbed, kasur`.

### Task 4: Halaman POS

**Files:**
- Create: `terminal/posapp/src/components/CustomOrder/SpringbedForm.jsx`, `terminal/posapp/src/components/CustomOrder/KasurForm.jsx`
- Modify: `terminal/posapp/src/components/CustomOrder/SpecForm.jsx`, `terminal/posapp/src/pages/CustomOrderPage.jsx`, `terminal/posapp/src/utils/customOrder.js`, `terminal/posapp/src/components/CustomOrder/style.css` (bila perlu), `terminal/easy_pos/locale/main.pot`, `terminal/easy_pos/locale/id.po`
- Test: `tests/js/pos_custom_order.test.mjs`

**Interfaces:**
- Consumes: bentuk katalog dan spec dari Task 3; `quote.nama`.
- Produces: `specsFromForm(form, catalog) -> { specs: object[], setsError?: string }` di `utils/customOrder.js`. Sofa/Dipan: perilaku `useMemo` halaman saat ini dipindah apa adanya (0 atau 1 spec). Springbed: spec Springbed saat `kain` dipilih dan lebar > 0; plus spec Dipan Springbed bila `form.dipan` terisi dan bukan twin, dengan `lebar` dan `qty` sama dan `springbed: ""`. Kasur: spec saat `form.item` terisi.
- Field form baru di `EMPTY_FORM`: `kain: ""`, `twin: false`, `dipan: ""`, `sandaran_kayu: false`, `kancing: false`, `single_bed_knitting: false`, `item: ""`, `kelas: ""`.

- [ ] **Step 1: Tulis tes gagal** di `tests/js/pos_custom_order.test.mjs`:
  - `specsFromForm springbed + dipan`: form Springbed kain "Motif", lebar "120", dipan "CS-DIPAN-SB-STANDAR", laci 1, qty 2 → 2 spec; spec kedua `kategori "Dipan Springbed"`, `lebar 120`, `qty 2`, `laci 1`.
  - `specsFromForm twin drops dipan`: twin true + dipan terisi → hanya 1 spec.
  - `specsFromForm kasur`: `{kategori:"Kasur", item:"JD 03", qty:1}` → `[{kategori:"Kasur", item:"JD 03", qty:1}]`.
  - `specsFromForm sofa unchanged`: kasus sofa dengan `sets "221"` sama dengan perilaku lama (1 spec dengan `sets [[2,2,1]]`); sets tidak valid → `setsError` terisi, `specs` kosong.
- [ ] **Step 2: Jalankan, pastikan gagal.** `node --test tests/js/pos_custom_order.test.mjs`.
- [ ] **Step 3: Implementasi:**
  - `specsFromForm` di utils.
  - `SpecForm` menghapus `SOON` dan merender `SpringbedForm`/`KasurForm` untuk kategorinya.
  - `SpringbedForm`: lebar + checkbox Twin; tab kain dengan pola nonaktif `co-chip`/`aria-disabled`/`tabIndex=-1` seperti `BahanPicker`, nonaktif bila lebar terisi dan acuan lebar itu tidak ada di `kain.ukuran`/`ukuran_twin`; pilihan dipan (radio "Tanpa dipan" + `catalog.dipan`, disembunyikan saat twin); tambahan hanya yang `catalog.tambahan[x]` true, Single Bed Knitting hanya untuk model `single_bed_knitting`.
  - `KasurForm`: tab kelas (nonaktif bila `aktif` false, label "Soon"), kartu item `ukuran · item_code · harga`, item tanpa harga nonaktif.
  - Halaman: state `quotes` array sejajar `specs`; satu request per spec (debounce sama, buang hasil basi); `QuoteSummary` per quote; "Add to order details" menambah satu baris per quote; nama baris = `quote.nama`; muat draft memakai `result.nama`.
  - String baru di `main.pot` dan terjemahan di `id.po`.
- [ ] **Step 4: Verifikasi:** `node --test tests/js/*.test.mjs` → pass; di `terminal/posapp`: `npx --yes yarn@1 install --frozen-lockfile`, `npx --yes yarn@1 lint` (≤ baseline), `npx --yes yarn@1 build` → sukses.
- [ ] **Step 5: Commit** `feat(posapp): form custom springbed dan kasur`.

### Task 5: Data impor

**Files:**
- Create: `docs/custom_order/import/07_price_list_bed.csv`, `08_item_bed.csv`, `09_item_price_bed.csv`, `10_settings_bed.md`
- Test: `tests/test_custom_order_seed.py`

**Interfaces:**
- Consumes: nama Price List dan item dari Global Constraints; tabel harga di spec bagian 3; field settings Task 2.
- Produces: CSV dengan header sama dengan `04_price_list.csv`, `03_item_model.csv`, `05_item_price.csv`.

- [ ] **Step 1: Tulis tes gagal** di `test_custom_order_seed.py`:
  - `07` berisi tepat 6 Price List dari Global Constraints, selling=1.
  - `08` berisi 4 template + varian (Confy tanpa 90/100, lainnya 6 ukuran) dan 3 item tambahan; grup dan UOM sesuai.
  - `09`: JS × 4 kain sesuai tabel spec (Latex hanya JS 3, 4, 5, 9; twin tidak punya Latex), contoh pasti: `JS 3, Custom Springbed | Latex 1.5, 4384000`, `JS 8, Custom Springbed | Knitting, 8030000`; dipan springbed 22 baris (contoh `CS-DIPAN-SB-CONFY-200, 8683000`); tambahan 636000/636000/560000 di `Harga Jual Standar`; JS 26 baris (Motif 9, Knitting 9, Latex 1.5 4, Latex 2.5 4); kasur = 29 harga di tabel spec (12 Biasa + 17 Super) dikurangi kode yang tidak ada di ERP (konstanta `KASUR_TIDAK_DI_ERP` di tes, sama dengan daftar di md), contoh `JD 03, 306000`, `JD 50, 1295000`; tidak ada kode HQ.
  - Setiap `item_code` di `09` ada di `08` atau di daftar kode JS/JD yang diketahui ada di ERP (konstanta di tes).
- [ ] **Step 2: Jalankan, pastikan gagal.**
- [ ] **Step 3: Tulis CSV.** Kode JD memakai nama item di ERP; cek lewat MCP Frappe `list_documents` Item grup `RS | Kasur` (sudah ada: JD 00–07, JD 40–54, JD 71–86, JD 1000/1005/9020 SPR/HQ, JD 1250/1255 (+SPR/HQ), JD 1175, JD 1575 BS). Pemetaan foto→ERP ditulis di `10_settings_bed.md`; kode foto yang tidak ada di ERP (mis. `JD 1150 BS`, `JD 57`) tidak diimpor dan dicatat di bagian "Pertanyaan untuk pengguna". `10_settings_bed.md` juga berisi urutan impor dan isian settings: `springbed_ukuran` (JS 1 90, JS 2 100, JS 3 120, JS 4 160, JS 5 180, JS 9 200, JS 6 90 twin, JS 7 100 twin, JS 8 120 twin), `springbed_kain` (Motif, Knitting, Latex 1.5, Latex 2.5), `kasur` (setiap kode Biasa/Super/HQ dengan ukuran), Price List dan item tambahan. CSV LF (sudah diatur `.gitattributes`).
- [ ] **Step 4: Jalankan seluruh suite** → OK.
- [ ] **Step 5: Commit** `docs(custom): data impor springbed dan kasur`.
