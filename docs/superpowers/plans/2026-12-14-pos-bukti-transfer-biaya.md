# Foto Bukti Transfer & Biaya Metode Bayar POS — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Terminal kasir `/posapp` mewajibkan foto bukti untuk metode transfer, menambah biaya per metode bayar (QRIS 1%, debit beda bank 0,1% bila total > Rp5 juta), dengan semua aturan diatur di DocType Frappe `Inkasakti POS Settings`.

**Architecture:** Logika aturan dan biaya ada di paket baru `inkasakti_theme/pos_payment/`. Paket ini dipasang ke Sales Invoice lewat `doc_events` (`before_validate` untuk menghitung biaya dan menyimpan foto, `before_submit` untuk mewajibkan foto). Server selalu menghitung ulang, sehingga angka akhir ditentukan server. Terminal React (`terminal/posapp`) memakai modul JS murni dengan rumus yang sama untuk tampilan dan payload. Foto dikirim sebagai data URL di baris pembayaran, sehingga jalur online, offline, dan draft tidak perlu jalur khusus.

**Tech Stack:** Frappe/ERPNext v16 (Python, tab indent), React 19 + Zustand (terminal), `node --test` dan `pytest` + `tests/frappe_stub.py` (tanpa Frappe sungguhan).

**Spec:** `docs/superpowers/specs/2026-12-14-pos-bukti-transfer-biaya-design.md`

## Global Constraints

- Nama DocType: `Inkasakti POS Settings` (Single, modul `Inkasakti Theme`); tabel anak `Inkasakti POS Metode Bayar`.
- Field Settings: `aktifkan_foto_bukti` (Check, default 1), `aktifkan_biaya` (Check, default 1), `akun_biaya` (Link Account), `metode_bayar` (Table).
- Field anak: `mode_of_payment` (Link Mode of Payment, reqd), `wajib_foto_bukti` (Check), `biaya_persen` (Percent), `minimal_total` (Currency), `keterangan` (Data).
- Custom field Sales Invoice Payment: `custom_ik_porsi` (Currency), `custom_ik_biaya` (Currency), `custom_ik_bukti_transfer` (Attach Image), semuanya read_only. Custom field Sales Taxes and Charges: `custom_ik_biaya_metode` (Link Mode of Payment, read_only) sebagai penanda baris biaya.
- Biaya berlaku bila `biaya_persen > 0` dan (`minimal_total == 0` atau `total_belanja > minimal_total`). Lebih besar **tegas**: total tepat 5.000.000 tidak dikenai biaya.
- `biaya = round_half_even(porsi × biaya_persen / 100, presisi mata uang)`, di Python dan JS.
- Faktur terminal = `is_pos` dan `custom_ep_opening_entry` terisi. Selain itu hook tidak berbuat apa-apa. Retur (`is_return`) tidak dicek wajib foto.
- Retur tidak mengembalikan biaya: baris pajak/biaya dengan `custom_ik_biaya_metode` tidak disalin ke credit note.
- Kamera: `getUserMedia` dengan `facingMode: "environment"`, tanpa `<input type=file>`. Foto disimpan sebagai JPEG dengan sisi terpanjang ≤ 1600 px dan kualitas 0.8.
- Pesan untuk pengguna dalam bahasa Indonesia:
  - "Foto bukti transfer untuk {metode} wajib diambil sebelum menyelesaikan transaksi."
  - "Isi Akun Biaya di Inkasakti POS Settings."
  - "Kamera tidak tersedia. Izinkan kamera atau pilih metode bayar lain."
- Deskripsi baris biaya default: `Biaya layanan {metode} {persen}%`, dengan persen ditulis tanpa nol di belakang (`1`, `0.1`). Kalau `keterangan` diisi, pakai `keterangan`.
- Isi awal tabel (hanya bila tabel kosong): QRIS 1%/0; Debit BCA 0%; Debit 0,1%/5.000.000; Transfer BCA, Transfer BRI, Transfer Mandiri, FIF Transfer wajib foto 0%. Baris dengan Mode of Payment yang tidak ada di site dilewati.

## Review Focus

1. Total belanja tepat Rp5.000.000 dengan debit beda bank → tidak ada biaya; Rp5.000.001 → ada biaya (Task 1, Task 6).
2. Biaya dengan setengah rupiah (porsi 6.000.500 × 0,1% = 6.000,5) → 6.000 di server dan di layar (Task 1, Task 6).
3. Faktur offline yang dibuat sebelum terminal sempat memuat aturan (tidak ada `custom_ik_porsi`) → server memakai `amount` sebagai porsi, menambahkan biaya ke `amount`, dan faktur tetap bisa disubmit (Task 4).
4. Draft yang dilanjutkan dengan foto yang sudah tersimpan (nilainya URL file, bukan data URL) → dianggap sudah ada bukti dan tidak diunggah ulang (Task 3, Task 4).
5. Aturan berubah antara transaksi offline dan saat sinkron → server memakai aturan terbaru dan nominal pembayaran disesuaikan (Task 4).

---

### Task 1: Rumus biaya (Python) + kasus uji bersama

**Files:**
- Create: `inkasakti_theme/pos_payment/__init__.py` (kosong), `inkasakti_theme/pos_payment/fees.py`
- Create: `tests/fixtures/pos_fee_cases.json`
- Test: `tests/test_pos_payment_fees.py`

**Interfaces:**
- Produces: `Rule` (frozen dataclass: `mode_of_payment: str, wajib_foto: bool, biaya_persen: float, minimal_total: float, keterangan: str = ""`), `FeeLine` (frozen dataclass: `mode_of_payment: str, porsi: float, biaya: float, description: str`), `compute_fees(total_belanja: float, payments: list[dict], rules: dict[str, Rule], precision: int) -> list[FeeLine]`. Hanya baris dengan `biaya > 0` yang dikembalikan. `porsi` = `custom_ik_porsi` bila ada, jika tidak `amount`. Baris dengan porsi ≤ 0 dilewati. `describe(rule: Rule) -> str`.
- Fixture JSON: `[{"name", "total_belanja", "precision", "rules": [{mode_of_payment, biaya_persen, minimal_total}], "payments": [{mode_of_payment, amount}], "expected": [{mode_of_payment, biaya}]}]`.

- [ ] **Step 1: Tulis fixture dengan minimal kasus berikut:** `qris_1pct` (100000 QRIS → 1000), `debit_tepat_5jt` (total 5000000, Debit 5000000 → []), `debit_di_atas_5jt` (total 5000001, Debit 5000001 → 5000), `setengah_rupiah` (total 6000500, Debit 6000500 → 6000), `split_tunai_qris` (total 150000: Cash 50000 + QRIS 100000 → QRIS 1000 saja), `debit_bca_nol` (Debit BCA 0% → []), `metode_tanpa_aturan` (Cash → []).
- [ ] **Step 2: Tulis test yang gagal**: `test_cases_from_fixture` memuat JSON dan untuk setiap kasus membandingkan `[(l.mode_of_payment, l.biaya) for l in compute_fees(...)]` dengan `expected`; `test_porsi_prefers_custom_field` (`{"amount": 101000, "custom_ik_porsi": 100000}` → biaya 1000); `test_describe_default_and_override` (`"Biaya layanan QRIS 1%"`, `"Biaya layanan Debit 0.1%"`, dan `keterangan` menang).
- [ ] **Step 3: Jalankan** `python -m pytest tests/test_pos_payment_fees.py -q`. Hasil yang diharapkan: FAIL (modul belum ada).
- [ ] **Step 4: Implementasikan `fees.py`** tanpa import frappe agar mudah diuji. Pembulatan memakai `decimal.Decimal(str(x)).quantize(Decimal(1).scaleb(-precision), rounding=ROUND_HALF_EVEN)`.
- [ ] **Step 5: Jalankan test.** Hasil yang diharapkan: PASS.
- [ ] **Step 6: Commit** `feat(pos): rumus biaya metode bayar`.

### Task 2: DocType pengaturan, pembaca aturan, field kustom, isi awal, link workspace

**Files:**
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_pos_settings/{__init__.py, inkasakti_pos_settings.json, inkasakti_pos_settings.py}`
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_pos_metode_bayar/{__init__.py, inkasakti_pos_metode_bayar.json, inkasakti_pos_metode_bayar.py}` (`istable: 1`)
- Create: `inkasakti_theme/pos_payment/settings.py`, `inkasakti_theme/pos_payment/install.py`
- Modify: `inkasakti_theme/hooks.py` (`after_install` dan `after_migrate` menjadi list yang tetap memuat `pos_delivery.install_fields` dan menambah `inkasakti_theme.pos_payment.install.run`)
- Test: `tests/test_pos_payment_settings.py`, `tests/test_hooks.py` (perluas)

**Interfaces:**
- Consumes: `Rule` (Task 1).
- Produces: `settings.load() -> PaymentSettings` (frozen dataclass: `foto_aktif: bool, biaya_aktif: bool, akun_biaya: str | None, rules: dict[str, Rule]`). Settings yang belum pernah disimpan → kedua saklar True dan rules kosong. Bila `biaya_aktif` False, `biaya_persen` semua rule dianggap 0. Bila `foto_aktif` False, `wajib_foto` semua rule False. Juga `settings.as_client(ps) -> dict` (`{"rules": [{mode_of_payment, wajib_foto, biaya_persen, minimal_total, keterangan}]}`, siap JSON untuk terminal). `install.run() -> None` memanggil `install_fields()`, `seed_rules()`, dan `add_workspace_link()`.
- `inkasakti_pos_settings.py` `validate`: mode_of_payment tidak boleh dobel. Bila ada `biaya_persen > 0` dan `akun_biaya` kosong → throw "Isi Akun Biaya di Inkasakti POS Settings."

- [ ] **Step 1: Tulis test yang gagal** dengan stub `frappe.get_single`/`frappe.db.exists`:
  - `test_defaults_when_never_saved`
  - `test_switch_off_zeroes_fees_and_photos`
  - `test_seed_only_when_empty`: tabel berisi 1 baris → tidak diubah; tabel kosong → 7 baris (minus mode yang tidak ada)
  - `test_seed_skips_missing_modes`
  - `test_workspace_link_idempotent`: dipanggil dua kali → tepat satu link `Inkasakti POS Settings` di Workspace `Inkasakti`; bila workspace tidak ada → tidak error
  - `test_validate_requires_account_when_fee`
  - `test_hooks.py`: hook baru terdaftar dan `pos_delivery.install_fields` masih ada
- [ ] **Step 2: Jalankan.** Hasil yang diharapkan: FAIL.
- [ ] **Step 3: Buat JSON DocType** sesuai Global Constraints (permission System Manager dan Accounts Manager read/write). Implementasikan `settings.py` (pola `selfie/settings.py`) dan `install.py`:
  - `install_fields()`: `create_custom_fields` untuk 3 field Sales Invoice Payment (setelah `amount`) dan `custom_ik_biaya_metode` di Sales Taxes and Charges, semuanya read_only dan no_copy.
  - `add_workspace_link()`: tambah baris di `shortcuts` (`type: "DocType"`, `link_to`/`label: "Inkasakti POS Settings"`) dan blok `{"type": "shortcut", "data": {"shortcut_name": "Inkasakti POS Settings", "col": 3}}` di `content` hanya bila belum ada, lalu `save(ignore_permissions=True)`.
- [ ] **Step 4: Jalankan test.** Hasil yang diharapkan: PASS.
- [ ] **Step 5: Commit** `feat(pos): pengaturan Inkasakti POS Settings`.

### Task 3: Foto bukti → File terlampir

**Files:**
- Modify: `inkasakti_theme/selfie/images.py` (`decode(data: str, label: str = "swafoto")`; pesan memakai label, contoh "Foto {label} kosong."; perilaku swafoto tetap sama)
- Create: `inkasakti_theme/pos_payment/proof.py`
- Test: `tests/test_pos_payment_proof.py`, `tests/test_selfie_images.py` (tetap hijau)

**Interfaces:**
- Produces: `is_data_url(value) -> bool`; `store_proofs(invoice) -> None`. Untuk setiap baris `invoice.payments` yang `custom_ik_bukti_transfer`-nya data URL: `decode(..., label="bukti transfer")`, buat File privat `bukti-{mode_of_payment slug}-{sha256[:12]}.{ext}` dengan `attached_to_doctype="Sales Invoice"`, `attached_to_name=invoice.name` (saat `before_validate` berjalan, `insert()` Frappe sudah memberi nama dokumen). Lalu ganti nilai field dengan `file_url`. Nilai yang sudah berupa URL dibiarkan.

- [ ] **Step 1: Tulis test yang gagal:**
  - `test_data_url_replaced_by_file_url`
  - `test_existing_url_untouched`
  - `test_invalid_image_throws` (pesan mengandung "bukti transfer")
  - `test_selfie_messages_unchanged` (decode tanpa label → "swafoto")
- [ ] **Step 2: Jalankan.** Hasil yang diharapkan: FAIL.
- [ ] **Step 3: Implementasikan** sesuai Interfaces.
- [ ] **Step 4: Jalankan** `python -m pytest tests -q`. Hasil yang diharapkan: semua PASS.
- [ ] **Step 5: Commit** `feat(pos): simpan foto bukti transfer sebagai file`.

### Task 4: Hook Sales Invoice (biaya + wajib foto)

**Files:**
- Create: `inkasakti_theme/pos_payment/invoice.py`
- Modify: `inkasakti_theme/hooks.py`: `"Sales Invoice": {"before_validate": "inkasakti_theme.pos_payment.invoice.before_validate", "before_submit": ["inkasakti_theme.pos_delivery.validate_before_submit", "inkasakti_theme.pos_payment.invoice.before_submit"]}`
- Test: `tests/test_pos_payment_invoice.py`

**Interfaces:**
- Consumes: `settings.load` (Task 2), `compute_fees`/`describe` (Task 1), `store_proofs` (Task 3).
- Produces: `is_terminal_invoice(invoice) -> bool`; `before_validate(invoice, method=None)`; `before_submit(invoice, method=None)`.
- `before_validate` (bukan retur, faktur terminal):
  1. `store_proofs`
  2. Buang baris `taxes` yang memiliki `custom_ik_biaya_metode`
  3. Kembalikan `amount` setiap pembayaran ke porsinya (`custom_ik_porsi` bila ada)
  4. `invoice.calculate_taxes_and_totals()`
  5. `compute_fees(invoice.grand_total, payments, rules, precision)`
  6. Bila ada biaya dan `akun_biaya` kosong → throw
  7. Tambahkan satu baris `taxes` per FeeLine: `charge_type="Actual"`, `account_head=akun_biaya`, `description`, `tax_amount=biaya`, `cost_center` = cost center POS Profile atau default company, `custom_ik_biaya_metode`
  8. Set baris pembayaran: `custom_ik_porsi=porsi`, `custom_ik_biaya=biaya`, `amount=porsi+biaya` (porsi tanpa biaya: `custom_ik_biaya=0`, `amount=porsi`)
- `before_submit` (bukan retur, faktur terminal, `foto_aktif`): setiap baris dengan `amount > 0` yang rule-nya `wajib_foto` dan `custom_ik_bukti_transfer` kosong → throw pesan wajib foto (Global Constraints).

- [ ] **Step 1: Tulis test yang gagal** (invoice palsu dengan `calculate_taxes_and_totals` yang mengisi `grand_total` = Σ item + Σ taxes):
  - `test_non_terminal_invoice_untouched`
  - `test_return_untouched`
  - `test_qris_fee_row_added_and_payment_amount_includes_fee`
  - `test_revalidate_does_not_double_fee`: dipanggil dua kali → satu baris biaya, amount tetap
  - `test_offline_without_porsi_uses_amount` (Review Focus 3)
  - `test_rules_changed_since_sale_uses_current` (Review Focus 5)
  - `test_missing_account_throws`
  - `test_submit_requires_proof_for_transfer`
  - `test_submit_accepts_file_url` (Review Focus 4)
  - `test_submit_ignores_zero_amount_transfer_row`
  - `test_submit_skips_when_photo_switch_off`
- [ ] **Step 2: Jalankan.** Hasil yang diharapkan: FAIL.
- [ ] **Step 3: Implementasikan `invoice.py`** dan daftarkan hook.
- [ ] **Step 4: Jalankan** `python -m pytest tests -q`. Hasil yang diharapkan: semua PASS, termasuk `test_pos_delivery.py` dan `test_hooks.py`.
- [ ] **Step 5: Commit** `feat(pos): biaya metode bayar dan wajib foto di faktur`.

### Task 5: API aturan untuk terminal + retur tanpa biaya

**Files:**
- Create: `inkasakti_theme/pos_payment/api.py`
- Modify: `terminal/easy_pos/api/pos.py` (`create_credit_note`: lewati baris `taxes` yang `(account_head, description)`-nya sama dengan baris di `original.taxes` yang memiliki `custom_ik_biaya_metode`)
- Test: `tests/test_pos_payment_api.py`, `tests/test_pos_credit_note_fee.py` (pola loader seperti `tests/test_pos_price_lock.py`)

**Interfaces:**
- Produces: `@frappe.whitelist() get_payment_rules() -> dict` = `settings.as_client(settings.load())`. Pengguna yang login wajib punya akses baca POS Profile; Guest ditolak.

- [ ] **Step 1: Tulis test yang gagal:**
  - `test_rules_shape`
  - `test_guest_rejected`
  - `test_credit_note_drops_fee_rows_keeps_ppn`: original punya baris PPN dan "Biaya layanan QRIS 1%" → credit note hanya membawa PPN
- [ ] **Step 2: Jalankan.** Hasil yang diharapkan: FAIL.
- [ ] **Step 3: Implementasikan.**
- [ ] **Step 4: Jalankan** `python -m pytest tests -q`. Hasil yang diharapkan: PASS.
- [ ] **Step 5: Commit** `feat(pos): endpoint aturan bayar, retur tanpa biaya`.

### Task 6: Rumus biaya di terminal (JS murni)

**Files:**
- Create: `terminal/posapp/src/utils/paymentRules.js` (tanpa import, ESM)
- Test: `tests/js/pos_payment_rules.test.mjs` (impor langsung file di atas dan memakai `tests/fixtures/pos_fee_cases.json`)

**Interfaces:**
- Produces:
  - `computeFees(totalBelanja: number, payments: {mode_of_payment, amount}[], rules: Rule[], precision: number) -> {mode_of_payment, porsi, biaya, description}[]`, di mana `amount` di cart = porsi
  - `totalFees(lines) -> number`
  - `requiresProof(modeOfPayment, rules) -> boolean`
  - `missingProofs(payments, rules) -> string[]`: mode yang porsinya > 0, wajib foto, dan `custom_ik_bukti_transfer` kosong
  - `buildPaymentPayload(payments, lines) -> object[]`: baris dengan `amount = porsi + biaya`, `custom_ik_porsi`, `custom_ik_biaya`, dan `custom_ik_bukti_transfer` dibawa dari baris cart
  - Pembulatan half-even, sama seperti Task 1

- [ ] **Step 1: Tulis test yang gagal:**
  - `fixture cases match server`
  - `missingProofs lists only transfer rows with amount`
  - `buildPaymentPayload adds fee to amount`
- [ ] **Step 2: Jalankan** `node --test tests/js/pos_payment_rules.test.mjs`. Hasil yang diharapkan: FAIL.
- [ ] **Step 3: Implementasikan.**
- [ ] **Step 4: Jalankan** `node --test tests/js`. Hasil yang diharapkan: semua PASS.
- [ ] **Step 5: Commit** `feat(posapp): rumus biaya dan bukti di terminal`.

### Task 7: Layar bayar, kamera, struk offline, draft

**Files:**
- Create: `terminal/posapp/src/api/PaymentRules.js`: `fetchPaymentRules()` memanggil `/api/method/inkasakti_theme.pos_payment.api.get_payment_rules`. Bila berhasil, simpan ke `localStorage["ik-pos-payment-rules"]`; bila gagal atau offline, kembalikan cache, atau `{rules: []}` bila tidak ada cache. Bungkus dengan try/catch.
- Create: `terminal/posapp/src/components/InvoicePay/ProofCamera.jsx` (modal kamera: video, Ambil, Ulangi, Pakai, Batal; hentikan track saat tutup; kecilkan lewat canvas sesuai Global Constraints; pesan kamera tidak tersedia)
- Modify: `terminal/posapp/src/store/cartStore.js` (`setPaymentProof(mode_of_payment, value)`; `updatePayment` ke 0/"" menghapus `custom_ik_bukti_transfer` baris itu)
- Modify: `terminal/posapp/src/components/InvoicePay/index.jsx` dan `style.css`:
  - muat aturan saat modal dibuka
  - per baris: "+ biaya Rp…" dan tombol **📷 Foto Bukti** / thumbnail + "Ganti foto" bila `requiresProof` dan porsi > 0
  - ringkasan: baris "Biaya layanan" dan "Total tagihan" = grandTotal + totalFees
  - `balanceDue` tetap dari porsi (biaya netral terhadap sisa)
  - tombol selesai disabled + teks "Ambil foto bukti: {metode}" bila `missingProofs` tidak kosong
  - `buildInvoicePayload().payments = buildPaymentPayload(...)`
  - `buildOfflineReceiptHtml` menambah baris biaya
- Modify: `terminal/posapp/src/components/Cart/index.jsx` (saat memuat draft, map payments ikut membawa `custom_ik_bukti_transfer`, dan amount = `custom_ik_porsi || amount`)

**Interfaces:**
- Consumes: Task 6 (semua fungsi), Task 5 (`get_payment_rules`).

- [ ] **Step 1: Implementasikan** sesuai daftar di atas, dengan gaya komponen mengikuti `pos-btn` dan token tema yang sudah ada.
- [ ] **Step 2: Lint & build:** `cd terminal/posapp && yarn install --frozen-lockfile && npx eslint src && yarn build`. Hasil yang diharapkan: tanpa error.
- [ ] **Step 3: Jalankan ulang** `node --test tests/js` dan `python -m pytest tests -q`. Hasil yang diharapkan: semua PASS.
- [ ] **Step 4: Commit** `feat(posapp): foto bukti transfer dan biaya di layar bayar`.

### Task 8: Dokumentasi + uji di server

**Files:**
- Modify: `README.md` (bagian "POS kasir": penjelasan Inkasakti POS Settings, cara mengubah biaya/wajib foto, akun biaya), `terminal/README.md` (satu paragraf)

- [ ] **Step 1: Tulis dokumentasi.**
- [ ] **Step 2: Commit dan push branch** `feat/pos-bukti-transfer-biaya`, lalu buka PR ke branch default.
- [ ] **Step 3: Pasang di server** (pengguna atau sesi dengan akses server): `git pull` → `bench --site site1.local migrate` → `python apps/inkasakti_theme/integrations/easypos/install.py site1.local` → `bench build --app inkasakti_theme` → `bench restart`.
- [ ] **Step 4: Isi Akun Biaya** di Inkasakti POS Settings. Cek link muncul di workspace Inkasakti.
- [ ] **Step 5: Uji manual di `/posapp`:**
  1. QRIS Rp100.000 → tagihan Rp101.000, struk ada baris biaya
  2. Debit Rp5.000.000 → tanpa biaya; Rp5.000.001 → biaya 0,1%
  3. Transfer BCA tanpa foto → tombol terkunci; dengan foto → faktur jadi, foto terlampir di baris pembayaran
  4. Tunai + Transfer → hanya baris transfer minta foto
  5. Offline transfer + foto → sinkron → faktur dan foto ada
  6. Retur faktur QRIS → nilai retur tanpa biaya
