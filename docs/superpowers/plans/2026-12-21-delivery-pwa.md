# PWA Pengiriman & Dispatch Inkasakti (`/delivery`) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended, with Codex & Claude Code via `delegate_task` `isolation: "worktree"`) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Membangun PWA mandiri pengiriman & dispatch di `/delivery` (React 19 + Vite + Workbox + Dexie) dengan design system `inkasakti-theme`, pengelolaan `Driver` & `Vehicle` (+ Barcode BBM Subsidi offline), dua sumber nota (`Sales Invoice` POS & `Sales Order` custom), serta verifikasi pelunasan 2-tahap di tab baru **"Setoran Delivery"** pada `/posapp/receivables`.

**Architecture:** Backend kustomisasi hidup di `inkasakti_theme/delivery/` (4 DocType baru + custom fields pada `Vehicle`, `Sales Order`, `Payment Entry`) tanpa mengubah inti Frappe/ERPNext. Frontend PWA mandiri di `delivery_app/` dibangun ke `inkasakti_theme/public/delivery/` + `inkasakti_theme/www/delivery.html`, memakai `/assets/inkasakti_theme/css/tokens.css`, Service Worker via `inkasakti_theme.delivery.pwa.service_worker` (`Service-Worker-Allowed: /delivery/`), dan Dexie IndexedDB untuk antrean offline idempoten serta cache gambar Barcode BBM. Kasir memverifikasi setoran tunai/bukti transfer di `terminal/posapp/` lewat jembatan `inkasakti_theme/delivery/settlement.py` ke `pos_payment/settle.py` dan `custom_order/orders.py`.

**Tech Stack:** Frappe/ERPNext v16 (Python 3.10+, `unittest` + `tests/frappe_stub.py`), React 19 + Vite 7 + `vite-plugin-pwa` (Workbox) + Dexie 4 + Axios + Zustand, tes JS `node --test`.

**Spec:** `docs/superpowers/specs/2026-12-21-delivery-pwa-design.md` (baca bersama rencana ini).

## Global Constraints

- Basis branch: `feat/custom-springbed-kasur` (memuat `ReceivablesPage.jsx` & `custom_order` terbaru). Branch kerja integrasi: `feat/delivery-pwa`.
- Jangan ubah inti Frappe/ERPNext/HRMS. Tidak ada penulisan ke server ERP produksi (`erp.inkasakti.co.id`).
- Hak akses seluruhnya berbasis **Role** di `Inkasakti Delivery Settings` (`Kepala Pengiriman`, `Tim Pengiriman`, `Kasir POS`, `Sales Manager`, `System Manager`) — dilarang hardcode user ID atau nama orang.
- `Driver` dan `Vehicle` wajib memakai DocType standar ERPNext (nol duplikasi master); tidak memakai `Delivery Trip` bawaan.
- Dua sumber nota tetap terpisah di hulu: ready stock = `Sales Invoice` (`is_pos=1`, `custom_ik_pos_fulfillment="Dikirim"`); custom belum difaktur = `Sales Order` (`custom_ik_jenis_pesanan="Custom"`, `per_billed == 0`, `custom_ik_siap_kirim=1`); custom sudah difaktur (`per_billed > 0`) keluar dari antrean SO dan mengikuti `Sales Invoice`-nya.
- Biaya metode bayar dihitung dari `Inkasakti POS Settings` (`pos_payment.fees.compute_fees`) **hanya menurut `mode_of_payment` pelunasan pengiriman itu sendiri** atas porsi `nominal_lapangan` (DP QRIS lalu pelunasan Cash/Transfer → `biaya_metode = 0`).
- Semua CSS di `delivery_app/src/` wajib memakai `var(--ik-*)` dari `tokens.css` (nol hex/rgb mentah); teks di atas `--ik-yellow` wajib `--ik-black`; font Archivo; *sentence case*; angka `tabular-nums`.
- Semua string `__()` / `_t()` baru di `terminal/posapp/src/` wajib didaftarkan ke `terminal/easy_pos/locale/main.pot` dan diterjemahkan ke `id.po` (dicek `tests/test_pos_translations.py`).
- Naikkan `inkasakti_theme/__init__.py` `__version__` dari `3.5.0` ke `3.6.0` pada tahap integrasi.
- Verifikasi wajib lulus sebelum selesai: `python3 -m unittest discover -s tests -v`, `node --test tests/js/*.test.mjs`, serta `yarn build` pada `delivery_app/` dan `terminal/posapp/`.

## Review Focus

1. **DP memakai QRIS di kasir lalu pelunasan lapangan memakai Cash atau Transfer:** `biaya_metode` wajib `0` (tidak mewarisi biaya QRIS dari DP sebelumnya), sedangkan pelunasan QRIS di lapangan menghitung 1% hanya atas `nominal_lapangan`. Dipin di Task 2 & Task 5 (`test_dp_qris_then_delivery_cash_or_transfer_zero_fee`).
2. **Konflik replay offline (nota sudah lunas di POS, trip dibatalkan, atau sopir & helper mengedit stop sama):** foto verifikasi dan catatan uang tunai tidak pernah dibuang diam-diam; server tetap menyimpan file/catatan dan menandai stop `Perlu Tinjau` dengan alasan di `catatan_verifikasi`. Dipin di Task 3 (`test_offline_replay_conflict_preserves_evidence_as_perlu_tinjau`).
3. **Pembatalan/refund `Sales Order` custom saat sedang dikirim atau sudah `Terkirim`:** `cancel_custom_order` wajib menolak walau `per_delivered == 0` (karena custom tidak membuat `Delivery Note`). Dipin di Task 5 (`test_cancel_custom_order_blocked_when_in_active_or_delivered_ekspedisi`).
4. **Anti self-verification, anti verifikasi ganda, dan `Payment Entry.on_cancel`:** verifikator tidak boleh sama dengan `driver_user`/`helper_user` (kecuali `System Manager`); klik kedua pada stop sama ditolak; pembatalan `Payment Entry` mengembalikan status stop ke `Tunai di Sopir` / `Menunggu Verifikasi` dan menghapus `payment_entry`. Dipin di Task 5 (`test_verify_idempotency_self_check_and_cancel_revert`).
5. **Logout & sesi kedaluwarsa saat antrean offline Dexie berisi foto/setoran + Barcode BBM offline:** logout diblokir saat `outboxQueue` non-kosong; cookie habis tidak menghapus `outboxQueue` dan melanjutkan sync setelah re-login akun sama; blob Barcode BBM tetap terbaca offline. Dipin di Task 7 (`test_logout_blocked_when_outbox_nonempty_and_bbm_cached_offline`).

## Peta Eksekusi Multi-Agen (Codex & Claude Code)

Seluruh tugas paralel dipisah berdasarkan batas file **100% saling lepas (zero overlap)** agar worktree tidak bentrok saat digabungkan:

- **Wave 0 — Fondasi & Kontrak (Serial — Codex):** Task 1 & Task 2 (DocTypes, `install.py`, `settings.py`, `wa.py`, `rules.py`).
- **Wave 1 — Eksekusi Paralel (3 worktree terpisah via `delegate_task`):**
  - **Codex — Agen A (Backend Ekspedisi & Armada):** Task 3 & Task 4 (`delivery/api.py`, `delivery/fleet.py`, `delivery/pwa.py`, `www/delivery.py`, `tests/test_delivery_api.py`, `tests/test_delivery_fleet.py`).
  - **Codex — Agen B (Integrasi Settlement & `/posapp`):** Task 5 & Task 6 (`delivery/settlement.py`, refactor terbatas `pos_payment/settle.py`, `custom_order/orders.py`, `pos_payment/receivables.py`, tab "Setoran Delivery" di `terminal/posapp/`, `locale/main.pot` & `id.po`, `tests/test_delivery_settlement.py`, `tests/js/delivery_settlement.test.mjs`).
  - **Claude Code — Agen C (Frontend PWA `/delivery`):** Task 7 & Task 8 (seluruh `delivery_app/**`, `tests/js/delivery_offline.test.mjs`).
- **Wave 2 — Integrasi, Build & Cross-Provider Review:**
  - **Task 9 (Integrasi):** Gabung cabang worktree, `hooks.py`, `workspace/inkasakti`, `integrations/delivery/install.py`, `tests/test_tokens.py`, `__version__ = "3.6.0"`, build `delivery_app` & `terminal/posapp`, seluruh tes hijau.
  - **Task 10 (Cross-Review):** Claude Code mereview backend/security/akuntansi; Codex mereview PWA offline/idempotency/design system.

---

### Task 1: DocTypes, Custom Fields, Roles, dan `delivery/settings.py` (Wave 0 — Codex)

**Files:**
- Create: `inkasakti_theme/delivery/__init__.py` (kosong)
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_delivery_role/{__init__.py,inkasakti_delivery_role.json,inkasakti_delivery_role.py}`
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_delivery_settings/{__init__.py,inkasakti_delivery_settings.json,inkasakti_delivery_settings.py}`
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_ekspedisi/{__init__.py,inkasakti_ekspedisi.json,inkasakti_ekspedisi.py}`
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_ekspedisi_stop/{__init__.py,inkasakti_ekspedisi_stop.json,inkasakti_ekspedisi_stop.py}`
- Create: `inkasakti_theme/delivery/settings.py`
- Create: `inkasakti_theme/delivery/install.py`
- Test: `tests/test_delivery_settings.py`, `tests/test_delivery_install.py`

**Interfaces:**
- Produces in `inkasakti_theme/delivery/settings.py`:
  - `DOCTYPE = "Inkasakti Delivery Settings"`
  - `DEFAULT_KEPALA_ROLES = ("Kepala Pengiriman", "System Manager")`
  - `DEFAULT_TIM_ROLES = ("Tim Pengiriman", "Kepala Pengiriman", "System Manager")`
  - `DEFAULT_VERIFIKATOR_ROLES = ("Kasir POS", "Sales Manager", "System Manager")`
  - `DEFAULT_WA_TEMPLATE = "Halo {customer}, pesanan nota {nota} sedang kami kirim ke {alamat}.{sisa_info} Mohon konfirmasi ya."`
  - `@dataclass(frozen=True) DeliverySettings(kepala_roles: tuple[str, ...], tim_roles: tuple[str, ...], verifikator_roles: tuple[str, ...], wajib_mengetahui: bool, wajib_foto_kirim: bool, default_fuel_uom: str, tanggal_mulai_antrean: str | None, template_pesan_wa: str)`
  - `load() -> DeliverySettings`
  - `is_kepala(user=None) -> bool`, `is_tim(user=None) -> bool`, `is_verifikator(user=None) -> bool`
- Produces in `inkasakti_theme/delivery/install.py`:
  - `run() -> None` (idempoten: `ensure_roles()`, `install_fields()`, `seed_settings()`, `add_workspace_shortcuts()`)
  - Custom fields:
    - `Vehicle`: `custom_ik_bbm_barcode` (`Attach Image`), `custom_ik_bbm_catatan` (`Data`)
    - `Sales Order`: `custom_ik_siap_kirim` (`Check`, default `0`, `no_copy=1`)
    - `Payment Entry`: `custom_ik_ekspedisi_stop` (`Data`, `read_only=1`, `no_copy=1`)

- [ ] **Step 1: Write failing tests** (`tests/test_delivery_settings.py`, `tests/test_delivery_install.py`)
  - `test_doctype_schemas_match_spec`: baca ke-4 file JSON DocType; pastikan `Inkasakti Delivery Settings` `issingle=1`, `Inkasakti Ekspedisi` `is_submittable=0` dan punya `naming_series="EKS-.YYYY.-.####"`, semua status `Select` termasuk `Perlu Tinjau`, serta field `biaya_metode` dan `synced_client_keys` ada di `Inkasakti Ekspedisi Stop`.
  - `test_load_falls_back_to_default_roles_when_empty`: tabel peran kosong → fallback ke `DEFAULT_*_ROLES`; `is_kepala`, `is_tim`, `is_verifikator` mengecek `frappe.get_roles()`.
  - `test_install_creates_roles_fields_and_does_not_overwrite_settings`: verifikasi `run()` membuat Role `Kepala Pengiriman` & `Tim Pengiriman` bila belum ada, mendaftarkan 4 custom field tepat, dan tidak menimpa `Inkasakti Delivery Settings` yang sudah diisi admin.
- [ ] **Step 2: Run tests, verify fail**
  - Run: `python3 -m unittest tests.test_delivery_settings tests.test_delivery_install -v`
  - Expected: FAIL (`ModuleNotFoundError`)
- [ ] **Step 3: Implement the 4 DocTypes, `settings.py`, and `install.py`**
  - Salin struktur JSON `inkasakti_hr_settings` & `inkasakti_hr_role`; `install.py` memakai `add_workspace_link` dari `inkasakti_theme.pos_payment.install` untuk pintasan `Inkasakti Delivery Settings` & `Inkasakti Ekspedisi`, plus pintasan URL `/delivery` ("Pengiriman / Delivery") di workspace `Inkasakti`.
- [ ] **Step 4: Run tests, verify pass**
  - Run: `python3 -m unittest tests.test_delivery_settings tests.test_delivery_install -v`
  - Expected: PASS
- [ ] **Step 5: Commit**
  - `git add inkasakti_theme/delivery/__init__.py inkasakti_theme/delivery/settings.py inkasakti_theme/delivery/install.py inkasakti_theme/inkasakti_theme/doctype/inkasakti_delivery_* inkasakti_theme/inkasakti_theme/doctype/inkasakti_ekspedisi* tests/test_delivery_settings.py tests/test_delivery_install.py`
  - `git commit -m "feat(delivery): DocType ekspedisi, pengaturan peran, dan instalasi field"`

---

### Task 2: Domain Murni — WA, Transisi Status, Fee Per-Pelunasan, & Idempotency (Wave 0 — Codex)

**Files:**
- Create: `inkasakti_theme/delivery/wa.py`
- Create: `inkasakti_theme/delivery/rules.py`
- Test: `tests/test_delivery_wa.py`, `tests/test_delivery_rules.py`

**Interfaces:**
- Consumes: `inkasakti_theme.pos_payment.fees` (`compute_fees`, `round_half_even`, `Rule`)
- Produces in `inkasakti_theme/delivery/wa.py`:
  - `normalize_id_phone(raw: str | None) -> str` (`"0812-3456-7890"` → `"6281234567890"`, `"+62 812..."` → `"62812..."`, kosong/invalid → `""`)
  - `build_wa_url(phone: str | None, template: str, *, customer: str, nota: str, alamat: str, sisa: float) -> str` (`https://wa.me/62...?text=...`, atau `""` bila nomor kosong)
- Produces in `inkasakti_theme/delivery/rules.py`:
  - `ACTIVE_TRIP_STATUSES = ("Draft", "Siap Berangkat", "Dalam Perjalanan")`
  - `PENDING_VERIFY_STATUSES = ("Tunai di Sopir", "Menunggu Verifikasi", "Perlu Tinjau")`
  - `class DeliveryRuleError(ValueError)`
  - `can_transition_trip(current: str, target: str) -> bool`
  - `validate_depart(trip_status: str, stops: list[dict], *, wajib_mengetahui: bool, mengetahui_user: str | None) -> None` (tolak jika ada stop `barang_cocok != 1`, alamat kosong, atau `wajib_mengetahui` tanpa `mengetahui_user`)
  - `validate_complete(trip_status: str, stops: list[dict]) -> None` (semua stop wajib `Terkirim` atau `Gagal Kirim`)
  - `has_client_key(synced_json: str | None, key: str) -> bool`
  - `append_client_key(synced_json: str | None, key: str) -> str` (simpan list JSON unik, batas 50 key terakhir)
  - `compute_delivery_fee(total_belanja: float, nominal_lapangan: float, mode_of_payment: str | None, rules: dict, precision: int = 0) -> tuple[float, str]` — **hanya** menghitung biaya atas `mode_of_payment` pelunasan pengiriman itu sendiri dan porsi `nominal_lapangan`; mengembalikan `(0.0, "")` untuk Cash/Transfer tanpa biaya meski DP sebelumnya memakai QRIS.
  - `initial_payment_status(total: float, paid: float, remaining: float) -> str` (`Lunas` / `DP` / `Belum Lunas`)

- [ ] **Step 1: Write failing tests** (`tests/test_delivery_wa.py`, `tests/test_delivery_rules.py`)
  - `test_normalize_id_phone_variants`: `0812-3456-7890`, `+62 812 3456 7890`, `6281234567890`, `""`, `"abc"`.
  - `test_build_wa_url_encodes_nota_alamat_and_sisa`: sisa `1986000` menyertakan nominal rupiah; sisa `0` tidak menyebut tagihan.
  - `test_dp_qris_then_delivery_cash_or_transfer_zero_fee`: rules memuat `QRIS` 1% dan `Transfer BCA` 0% + `Cash` tanpa rule; panggil `compute_delivery_fee(5000000, 2500000, "Transfer BCA", rules, 0)` → `(0.0, "")`; `compute_delivery_fee(5000000, 2500000, "Cash", rules, 0)` → `(0.0, "")`; `compute_delivery_fee(5000000, 2500000, "QRIS", rules, 0)` → `(25000.0, ...)`.
  - `test_validate_depart_blocks_unchecked_missing_address_or_unapproved`.
  - `test_synced_client_keys_handles_multiple_distinct_actions_on_same_stop`.
- [ ] **Step 2: Run tests, verify fail**
  - Run: `python3 -m unittest tests.test_delivery_wa tests.test_delivery_rules -v`
- [ ] **Step 3: Implement `wa.py` and `rules.py`** (murni tanpa ketergantungan DB Frappe agar cepat diuji)
- [ ] **Step 4: Run tests, verify pass**
  - Run: `python3 -m unittest tests.test_delivery_wa tests.test_delivery_rules -v`
- [ ] **Step 5: Commit**
  - `git commit -m "feat(delivery): helper WA, aturan state machine, idempotency, dan biaya per pelunasan"`

---

### Task 3: Backend Ekspedisi, Antrean Nota, & Offline Replay Konflik (Wave 1 — Codex Agen A)

**Files:**
- Create: `inkasakti_theme/delivery/api.py`
- Create: `inkasakti_theme/delivery/pwa.py`
- Create: `inkasakti_theme/www/delivery.py`
- Test: `tests/test_delivery_api.py`

**Interfaces:**
- Consumes: `delivery.settings`, `delivery.rules`, `delivery.wa`, `pos_payment.proof.store_proof`, `pos_payment.settings`, `custom_order.orders.dp_balance`
- Produces whitelisted endpoints in `inkasakti_theme/delivery/api.py`:
  - `get_boot() -> dict`: `{user, full_name, roles: {kepala, tim, verifikator}, settings: {wajib_mengetahui, wajib_foto_kirim, template_pesan_wa}, payment_rules: [...], modes_of_payment: [...]}`
  - `list_queue(search: str = "", include_unready_custom: int = 0) -> dict`: `{ready_invoices: [...], ready_custom: [...], unready_custom: [...]}` (mematuhi `tanggal_mulai_antrean`, `per_billed == 0` untuk SO custom, dan memasukkan SI hasil konversi SO custom; mengecualikan nota di trip aktif atau sudah `Terkirim`; melampirkan kandidat `addresses` & `mobile_no` untuk SO custom)
  - `set_custom_ready(sales_order: str, ready: int = 1) -> dict` (hanya `is_kepala()`)
  - `create_trip(payload: dict | str) -> dict` (hanya `is_kepala()`: validasi tidak ada nota duplikat di trip aktif/sudah terkirim, ambil/terima alamat & HP per stop, fetch `driver_user`/`helper_user`, snapshot `ringkasan_barang` & keuangan)
  - `list_trips(status: str = "active", mine_only: int = 0) -> list[dict]` (jika bukan `is_kepala()`, wajib hanya trip milik `driver_user == user` atau `helper_user == user`)
  - `get_trip(name: str) -> dict` (termasuk `stops` dengan `wa_url`, `vehicle` dengan `bbm_barcode_url`, refresh `sisa_tagihan` live saat online)
  - `update_checklist(trip: str, stop_name: str, barang_cocok: int, barang_dimuat: int, client_key: str | None = None) -> dict`
  - `approve_trip(trip: str) -> dict` (hanya `is_kepala()`: set `mengetahui_user`, `mengetahui_nama`, `mengetahui_pada`, status → `Siap Berangkat`)
  - `depart_trip(trip: str) -> dict` (wajib online; validasi `validate_depart`, status → `Dalam Perjalanan`, `waktu_berangkat`)
  - `deliver_stop(trip: str, stop_name: str, status_kirim: str, nama_penerima: str = "", catatan_kirim: str = "", foto_data_url: str | None = None, client_key: str = "") -> dict` (idempoten via `synced_client_keys`; jika terjadi konflik state—mis. trip dibatalkan atau stop sudah diubah pihak lain—tetap simpan foto ke `File` privat dan tandai `status_verifikasi_bayar = "Perlu Tinjau"` + `catatan_verifikasi` konflik)
  - `record_field_payment(trip: str, stop_name: str, metode: str, nominal: float, mode_of_payment: str | None = None, foto_data_url: str | None = None, catatan: str = "", client_key: str = "") -> dict` (idempoten; hitung `biaya_metode` lewat `compute_delivery_fee`; izinkan kirim ulang bila `status_verifikasi_bayar in ("Ditolak", "Belum Ditagih")` walau trip sudah `Selesai`; jika saat replay offline nota sudah dilunasi di POS atau `nominal > sisa_terkini`, tetap simpan bukti foto + `nominal_lapangan` dan set `status_verifikasi_bayar = "Perlu Tinjau"` + catatan konflik!)
  - `complete_trip(trip: str, client_key: str = "") -> dict` (validasi `validate_complete`, status → `Selesai`, `waktu_pulang`)
  - `cancel_trip(trip: str, alasan: str = "") -> dict` (hanya `is_kepala()`, hanya saat `Draft`/`Siap Berangkat`)
- Produces in `inkasakti_theme/delivery/pwa.py`:
  - `service_worker()` (`@frappe.whitelist(allow_guest=True)`, serve `public/delivery/sw.js` dengan `Service-Worker-Allowed: /delivery/`, `Cache-Control: no-cache`, pola `easy_pos/api/pwa.py`)
  - `get_private_image(file_url: str)` (atau validasi akses file privat Barcode BBM / bukti foto bagi user dengan Role pengiriman/verifikator agar blob bisa diambil ke Dexie)
- Produces in `inkasakti_theme/www/delivery.py`:
  - `no_cache = 1`, `get_context(context)` menyuntikkan `csrf_token`, `app_name="Inkasakti Delivery"`, `boot={site_name, system_timezone, version}` (pola `easy_pos/www/posapp.py`).

- [ ] **Step 1: Write failing tests** (`tests/test_delivery_api.py`)
  - `test_queue_excludes_old_invoices_billed_custom_so_and_active_or_delivered_stops`
  - `test_create_trip_rejects_duplicate_active_nota_and_populates_custom_address`
  - `test_trip_access_restricted_to_driver_helper_or_kepala_and_handles_no_user_driver`
  - `test_approve_mengetahui_role_based_not_hardcoded_user_and_gates_depart`
  - `test_deliver_stop_and_field_payment_idempotent_with_distinct_client_keys`
  - `test_offline_replay_conflict_preserves_evidence_as_perlu_tinjau`: simulasi invoice sudah lunas di POS (`outstanding=0`) saat `record_field_payment` offline tiba → file foto bukti tetap tersimpan, `nominal_lapangan` tersimpan, `status_verifikasi_bayar == "Perlu Tinjau"`, tidak melempar error yang membuang bukti.
  - `test_resubmit_payment_allowed_after_trip_selesai_when_ditolak`
  - `test_pwa_service_worker_sets_allowed_header_and_handles_missing_build`
- [ ] **Step 2: Run tests, verify fail**
  - Run: `python3 -m unittest tests.test_delivery_api -v`
- [ ] **Step 3: Implement `api.py`, `pwa.py`, and `www/delivery.py`**
- [ ] **Step 4: Run tests, verify pass**
  - Run: `python3 -m unittest tests.test_delivery_api -v`
- [ ] **Step 5: Commit**
  - `git commit -m "feat(delivery): API ekspedisi, antrean nota, offline replay, dan PWA shell"`

---

### Task 4: Backend Manajemen `Driver`, `Vehicle`, & Barcode BBM (Wave 1 — Codex Agen A)

**Files:**
- Create: `inkasakti_theme/delivery/fleet.py`
- Modify: `inkasakti_theme/delivery/api.py` (re-export atau daftarkan endpoint fleet)
- Test: `tests/test_delivery_fleet.py`

**Interfaces:**
- Consumes: `delivery.settings`, `pos_payment.proof.store_proof`
- Produces whitelisted endpoints in `inkasakti_theme/delivery/fleet.py`:
  - `list_fleet() -> dict`: `{vehicles: [{name, license_plate, make, model, fuel_type, bbm_barcode, bbm_catatan}], drivers: [{name, full_name, employee, user, cell_number, status}], employees: [{name, employee_name, department, designation, user_id, cell_number}]}` (boleh diakses `is_tim()`, daftar `employees` penuh hanya untuk `is_kepala()`)
  - `save_vehicle(payload: dict | str) -> dict` (hanya `is_kepala()`: buat/edit DocType standar `Vehicle`, otomatis isi `company`, `last_odometer=0` saat baru, `uom=settings.load().default_fuel_uom`, simpan `bbm_barcode_data_url` ke `File` privat dan isi `custom_ik_bbm_barcode`)
  - `save_driver(payload: dict | str) -> dict` (hanya `is_kepala()`: buat/edit DocType standar `Driver` dari `Employee` aktif atau input manual, otomatis tautkan `employee`, `user=Employee.user_id`, `cell_number=Employee.cell_number`)

- [ ] **Step 1: Write failing tests** (`tests/test_delivery_fleet.py`)
  - `test_save_vehicle_fills_erp_required_defaults_and_stores_private_bbm_barcode`
  - `test_save_driver_links_employee_and_user_from_any_department` (contoh: Lorens dari Divisi Produksi)
  - `test_non_kepala_can_read_bbm_barcode_but_cannot_edit_fleet`
- [ ] **Step 2: Run tests, verify fail**
  - Run: `python3 -m unittest tests.test_delivery_fleet -v`
- [ ] **Step 3: Implement `fleet.py`**
- [ ] **Step 4: Run tests, verify pass**
  - Run: `python3 -m unittest tests.test_delivery_fleet -v`
- [ ] **Step 5: Commit**
  - `git commit -m "feat(delivery): manajemen Driver, Vehicle, dan Barcode BBM dari PWA"`

---

### Task 5: Backend Verifikasi Pelunasan 2-Tahap & Guardrails ERP (Wave 1 — Codex Agen B)

**Files:**
- Create: `inkasakti_theme/delivery/settlement.py`
- Modify: `inkasakti_theme/pos_payment/settle.py` (refactor kecil: `_receive` menerima URL `File` privat yang sudah tersimpan selain data-URL + parameter opsional `ekspedisi_stop: str | None = None`)
- Modify: `inkasakti_theme/custom_order/orders.py` (1: `cancel_custom_order` tolak bila SO aktif/sudah `Terkirim` di `Inkasakti Ekspedisi Stop`; 2: `_submit_dp` menerima argumen opsional `proof_url`, `fee`, `akun_biaya`, `ekspedisi_stop`)
- Modify: `inkasakti_theme/pos_payment/receivables.py` (tambahkan flag `delivery_pending_status` & `can_settle`/`can_pay_dp = False` ketika nota punya stop berstatus `Tunai di Sopir`/`Menunggu Verifikasi`/`Perlu Tinjau`)
- Test: `tests/test_delivery_settlement.py` (dan jalankan ulang `tests/test_pos_payment_settle.py`, `tests/test_custom_order_orders.py`, `tests/test_pos_receivables.py`)

**Interfaces:**
- Consumes: `delivery.settings`, `delivery.rules`, `pos_payment.settle`, `pos_payment.settings`, `custom_order.orders`
- Produces whitelisted endpoints in `inkasakti_theme/delivery/settlement.py`:
  - `list_pending_settlements(status: str = "pending", search: str = "") -> dict`: `{rows: [{stop_name, ekspedisi, tanggal, driver_nama, reference_doctype, reference_name, customer_name, total_nota, sisa_tagihan, metode_bayar_lapangan, mode_of_payment, nominal_lapangan, biaya_metode, foto_bukti_bayar, status_verifikasi_bayar, catatan_verifikasi, payment_entry}], summary: {cash_count, cash_total, transfer_count, transfer_total, review_count}, modes: [...], cashiers: [...], payment_rules: [...]}`
  - `verify_settlement(stop_name: str, mode_of_payment: str, amount: float, kasir_bertugas: str | None = None, catatan: str = "") -> dict`: `{payment_entry, stop_name, biaya, change}`
    - Validasi: `is_verifikator()`, shift terbuka (`settle._open_shift()`), anti self-verification (`user not in (driver_user, helper_user)` kecuali `System Manager`), kunci baris (`for_update=True`), `payment_entry` kosong, status dalam `PENDING_VERIFY_STATUSES`.
    - Hitung biaya via `compute_delivery_fee` hanya berdasarkan `mode_of_payment` verifikasi ini (DP QRIS → pelunasan Cash/Transfer = `biaya 0`).
    - Buat & submit `Payment Entry` dengan `custom_ik_ekspedisi_stop = stop_name`, lalu update stop → `Terverifikasi`.
  - `reject_settlement(stop_name: str, alasan: str) -> dict` (wajib `alasan` non-kosong; ubah status ke `Ditolak` tanpa `Payment Entry`)
  - `on_payment_entry_cancel(doc, method=None) -> None` (hook `Payment Entry.on_cancel`: kembalikan status stop ke `Tunai di Sopir`/`Menunggu Verifikasi`, kosongkan `payment_entry`, tulis catatan pembatalan)

- [ ] **Step 1: Write failing tests** (`tests/test_delivery_settlement.py`)
  - `test_dp_qris_then_delivery_cash_or_transfer_zero_fee`: buat SO custom dengan DP sebelumnya via QRIS → verifikasi pelunasan delivery memakai `Transfer BCA` dan `Cash` → `Payment Entry` punya `custom_ik_biaya == 0` dan `deductions == []`; verifikasi memakai `QRIS` menghitung 1% atas `nominal_lapangan` dan mengisi `deductions`.
  - `test_verify_idempotency_self_check_and_cancel_revert`: klik kedua ditolak; driver/helper memverifikasi trip sendiri ditolak kecuali `System Manager`; `on_payment_entry_cancel` mengembalikan status stop & menghapus link `payment_entry`.
  - `test_reject_requires_reason_and_creates_no_payment_entry`.
  - `test_cancel_custom_order_blocked_when_in_active_or_delivered_ekspedisi`.
  - `test_receivables_locks_regular_settle_when_delivery_pending`.
- [ ] **Step 2: Run tests, verify fail**
  - Run: `python3 -m unittest tests.test_delivery_settlement -v`
- [ ] **Step 3: Implement `settlement.py` and backwards-compatible updates to `settle.py`, `orders.py`, `receivables.py`**
- [ ] **Step 4: Run new & existing regression tests**
  - Run: `python3 -m unittest tests.test_delivery_settlement tests.test_pos_payment_settle tests.test_custom_order_orders tests.test_pos_receivables -v`
  - Expected: ALL PASS
- [ ] **Step 5: Commit**
  - `git commit -m "feat(delivery): verifikasi setoran 2-tahap, pengaman cancel SO/PE, dan lock piutang"`

---

### Task 6: Tab "Setoran Delivery" di `/posapp` Piutang (Wave 1 — Codex Agen B)

**Files:**
- Modify: `terminal/posapp/src/api/Receivables.js`
- Create: `terminal/posapp/src/components/Receivables/DeliveryVerifyModal.jsx`
- Modify: `terminal/posapp/src/pages/ReceivablesPage.jsx`
- Modify: `terminal/posapp/src/components/Receivables/style.css` (hanya `var(--ik-*)` / kelas existing)
- Modify: `terminal/easy_pos/locale/main.pot`, `terminal/easy_pos/locale/id.po`
- Test: `tests/js/delivery_settlement.test.mjs`, `tests/test_pos_translations.py`

**Interfaces:**
- Consumes: `inkasakti_theme.delivery.settlement.{list_pending_settlements,verify_settlement,reject_settlement}`
- Produces in `terminal/posapp/src/api/Receivables.js`:
  - `fetchDeliverySettlements(params)`
  - `verifyDeliverySettlement(data)`
  - `rejectDeliverySettlement(data)`
- UI behavior:
  - Tab ketiga **"Delivery collections"** (`Setoran Delivery`) pada `ReceivablesPage.jsx` dengan badge jumlah pending + `Perlu Tinjau`.
  - Baris menampilkan nomor ekspedisi, sopir, nota, pelanggan, badge status (`Tunai di Sopir` / `Menunggu Verifikasi` / `Perlu Tinjau`), pratinjau thumbnail bukti transfer, tombol **Verify & settle** dan **Reject**.
  - Pada tab Invoice & Custom DP reguler: baris dengan `row.delivery_pending_status` menampilkan badge peringatan dan menonaktifkan tombol pelunasan langsung.
  - `DeliveryVerifyModal.jsx` menampilkan rincian `pokok` + `biaya metode` (berdasarkan mode terpilih, 0 untuk Cash/Transfer) + zoom foto bukti transfer + pilih `Mode of Payment` & `Kasir Bertugas` + tombol Tolak dengan alasan wajib.

- [ ] **Step 1: Write failing JS test** (`tests/js/delivery_settlement.test.mjs`)
  - Uji helper murni penentuan biaya verifikasi (QRIS 1% vs Transfer/Cash 0%), validasi alasan tolak wajib non-kosong, dan status lock tombol pada tab piutang reguler.
- [ ] **Step 2: Run test, verify fail**
  - Run: `node --test tests/js/delivery_settlement.test.mjs`
- [ ] **Step 3: Implement `Receivables.js`, `DeliveryVerifyModal.jsx`, `ReceivablesPage.jsx`, dan daftarkan semua string ke `main.pot` & `id.po`**
- [ ] **Step 4: Run tests**
  - Run: `node --test tests/js/delivery_settlement.test.mjs && python3 -m unittest tests.test_pos_translations -v`
  - Expected: ALL PASS
- [ ] **Step 5: Commit**
  - `git commit -m "feat(posapp): tab Setoran Delivery dan modal verifikasi bukti/tunai"`

---

### Task 7: Scaffold PWA `/delivery` + Dexie Offline Queue + Cache Barcode BBM (Wave 1 — Claude Code Agen C)

**Files:**
- Create: `delivery_app/package.json`, `delivery_app/vite.config.js`, `delivery_app/index.html`, `delivery_app/public/manifest.webmanifest` (+ ikon PWA dari `inkasakti_theme/public/brand/mark.svg`)
- Create: `delivery_app/src/api/client.js`, `delivery_app/src/api/delivery.js`
- Create: `delivery_app/src/db/index.js` (Dexie schema: `trips`, `vehicles`, `bbmBlobs`, `outboxQueue`)
- Create: `delivery_app/src/engine/offlineQueue.js` (enqueue UUID `client_key`, replay terurut — aksi stop dulu baru `complete_trip`, tangani 401 session expired tanpa menghapus outbox, blokir logout saat outbox non-kosong)
- Create: `delivery_app/src/engine/imageCompress.js` (kompres foto JPEG maks. 1280px sisi terpanjang ke data-URL)
- Create: `delivery_app/src/store/authStore.js`, `delivery_app/src/store/syncStore.js`
- Test: `tests/js/delivery_offline.test.mjs`

**Interfaces:**
- Consumes: endpoint `/api/method/inkasakti_theme.delivery.{api,fleet,pwa}.*` dan `/assets/inkasakti_theme/css/tokens.css`
- Produces:
  - `vite.config.js` (pola `terminal/posapp/vite.config.js`: `base: "/assets/inkasakti_theme/delivery/"`, `outDir: "../inkasakti_theme/public/delivery"`, Workbox `inlineWorkboxRuntime: true`, `modifyURLPrefix: {"": "/assets/inkasakti_theme/delivery/"}`, `NetworkOnly` untuk `/api/`, `StaleWhileRevalidate` untuk `tokens.css` & font Archivo)
  - `package.json` script `build`: `vite build --base=/assets/inkasakti_theme/delivery/ && node scripts/copy-entry.mjs` (lintas-platform Windows/Linux, menyalin `index.html` ke `../inkasakti_theme/www/delivery.html`)
  - Pure testable functions di `delivery_app/src/engine/offlineQueue.js`: `sortOutboxActions(items)`, `canLogout(outboxCount)`, `shouldPreserveOutboxOnAuthError(statusCode)`, `computeFieldPaymentPreview(totalBelanja, nominal, mode, rules)`.

- [ ] **Step 1: Write failing tests** (`tests/js/delivery_offline.test.mjs`)
  - `test_sort_outbox_puts_stop_actions_before_complete_trip`
  - `test_logout_blocked_when_outbox_nonempty_and_bbm_cached_offline` (verifikasi `canLogout(1) === false`, `canLogout(0) === true`, `shouldPreserveOutboxOnAuthError(401) === true`, dan cache lookup blob Barcode BBM per `vehicle`)
  - `test_field_payment_preview_zero_fee_for_cash_and_transfer_one_pct_for_qris`
- [ ] **Step 2: Run test, verify fail**
  - Run: `node --test tests/js/delivery_offline.test.mjs`
- [ ] **Step 3: Implement scaffold, Dexie store, offline queue engine, & image compressor**
- [ ] **Step 4: Run test, verify pass**
  - Run: `node --test tests/js/delivery_offline.test.mjs`
- [ ] **Step 5: Commit**
  - `git commit -m "feat(delivery-pwa): scaffold React+Vite PWA, Dexie offline queue, dan cache BBM"`

---

### Task 8: Layar UI PWA `/delivery` (Design System Inkasakti) (Wave 1 — Claude Code Agen C)

**Files:**
- Create: `delivery_app/src/main.jsx`, `delivery_app/src/App.jsx`, `delivery_app/src/styles/app.css` (100% `var(--ik-*)`, nol warna mentah, mendukung dark mode & `@media print`)
- Create: `delivery_app/src/pages/{LoginPage,TripsPage,TripDetailPage,QueuePage,FleetPage,AccountPage}.jsx`
- Create: `delivery_app/src/components/{BottomNav,SyncBanner,StopCard,DeliveryPhotoModal,FieldPaymentModal,BbmBarcodeModal,PrintManifest}.jsx`

**Interfaces:**
- Consumes: `delivery_app/src/api/delivery.js`, `delivery_app/src/db/index.js`, `delivery_app/src/engine/offlineQueue.js`, `delivery_app/src/engine/imageCompress.js`
- Produces: antarmuka lengkap PWA `/delivery` sesuai sketsa Bagian 7 Spec:
  - Header `--ik-night` + indikator Online/Offline + tombol cepat **Barcode BBM**.
  - BottomNav 4 tab (`Trip`, `Antrean` [khusus Kepala Pengiriman], `Armada/BBM`, `Akun`) dengan **pilar** kuning pada tab aktif.
  - `TripDetailPage`: checklist `barang_cocok` & `barang_dimuat`, tombol **Setujui (Mengetahui)** (khusus Kepala Pengiriman), tombol **Berangkat** (disabled saat offline / belum disetujui / belum cocok), daftar `StopCard` dengan tombol **Chat WA** (`wa_url`), **Telepon** (`tel:`), **Foto & Konfirmasi Kirim** (`DeliveryPhotoModal`), **Catat Pelunasan** (`FieldPaymentModal` menampilkan rincian pokok + biaya metode = total), **Cetak Lembar Ekspedisi** (`PrintManifest` format tabel `Nomor Nota | DP | Sisa | Lunas` + blok `Mengetahui / Sopir / Helper`), dan tombol utama `--ik-yellow` **Pulang ke Pabrik**.
  - `QueuePage`: tab Ready Stock & Custom (termasuk toggle `Siap Kirim` untuk SO custom), pilih nota, lengkapi alamat/HP custom bila kosong, pilih `Driver`/`Helper`/`Vehicle`, buat ekspedisi.
  - `FleetPage` & `BbmBarcodeModal`: tambah/edit `Vehicle` (+ upload gambar Barcode BBM) & `Driver` dari `Employee` aktif (khusus Kepala Pengiriman); semua tim dapat membuka `BbmBarcodeModal` layar penuh latar `--ik-surface` (putih penuh, bahkan saat dark mode, agar mudah dipindai mesin SPBU) dari Dexie blob saat offline.
  - `AccountPage`: profil, info peran aktif, toggle mode gelap, status antrean offline, tombol Logout (terkunci jika outbox belum kosong).

- [ ] **Step 1: Verify CSS zero-raw-color rule check**
  - Tambahkan assertion di `tests/js/delivery_offline.test.mjs` (atau tes terpisah) yang memindai seluruh `delivery_app/src/**/*.{css,js,jsx}` agar tidak mengandung kode hex `#...` atau `rgb(` / `rgba(`.
- [ ] **Step 2: Implement pages, components, and `app.css`**
- [ ] **Step 3: Build & lint PWA**
  - Run: `yarn --cwd delivery_app install && yarn --cwd delivery_app build`
  - Expected: build sukses ke `inkasakti_theme/public/delivery/` dan `inkasakti_theme/www/delivery.html`, tanpa error ESLint/Vite, dan tes zero-raw-color PASS.
- [ ] **Step 4: Commit**
  - `git commit -m "feat(delivery-pwa): antarmuka lengkap PWA pengiriman, kamera, WA, dan Barcode BBM"`

---

### Task 9: Integrasi Repo, Hooks, Skrip Deploy, Tes Token, & Suite Penuh (Wave 2 — Integrasi)

**Files:**
- Modify: `inkasakti_theme/hooks.py`:
  - `website_route_rules = [{"from_route": "/delivery/<path:app_path>", "to_route": "delivery"}]`
  - `doc_events["Payment Entry"] = {"on_cancel": "inkasakti_theme.delivery.settlement.on_payment_entry_cancel"}`
  - tambah `"inkasakti_theme.delivery.install.run"` ke `after_install` dan `after_migrate`
- Modify: `inkasakti_theme/__init__.py` (`__version__ = "3.6.0"`)
- Modify: `tests/test_tokens.py` (kecualikan bundle terkompilasi `public/delivery/` seperti `public/vendor/`, dan tambahkan `test_delivery_app_src_no_raw_colors` yang memindai `delivery_app/src/`)
- Modify: `tests/test_hooks.py` (tambahkan `test_delivery_hooks` memverifikasi `website_route_rules`, `Payment Entry.on_cancel`, dan `after_install`/`after_migrate`)
- Create: `integrations/delivery/install.py` (skrip build & migrate Linux: `yarn install --frozen-lockfile && yarn build` di `delivery_app/`, `bench --site <site> migrate`, `bench build --app inkasakti_theme`, `bench --site <site> clear-cache`)

- [ ] **Step 1: Merge Wave 1 worktrees cleanly into `feat/delivery-pwa`**
- [ ] **Step 2: Update `hooks.py`, `__init__.py`, `tests/test_tokens.py`, `tests/test_hooks.py`, and add `integrations/delivery/install.py`**
- [ ] **Step 3: Rebuild both PWAs and run full verification suite**
  - Run: `yarn --cwd delivery_app build && yarn --cwd terminal/posapp build`
  - Run: `python3 -m unittest discover -s tests -v`
  - Run: `node --test tests/js/*.test.mjs`
  - Expected: 100% PASS, zero skipped regressions.
- [ ] **Step 4: Commit**
  - `git commit -m "feat(delivery): integrasi hooks, skrip deploy, tes token, dan versi 3.6.0"`

---

### Task 10: Cross-Provider Final Review (Wave 2 — Claude Code + Codex)

- [ ] **Step 1: Dispatch two fresh independent reviewers via `delegate_task`** (setelah Task 9 lulus seluruh tes):
  - **Claude Code (`claude-sonnet-5-5`, effort `high`):** review diff backend (`inkasakti_theme/delivery/`, `settle.py`, `orders.py`, `receivables.py`, `hooks.py`) terhadap spec, hak akses Role, isolasi akuntansi DP/biaya, dan race condition.
  - **Codex (`gpt-6.3-astra`, reasoningEffort `high`):** review diff frontend (`delivery_app/`, `terminal/posapp/` tab Setoran Delivery, `tests/test_tokens.py`) terhadap spec, offline sync/idempotency/logout guard, Barcode BBM offline, dan kepatuhan Design System Inkasakti.
- [ ] **Step 2: Fix any Critical/Important findings and re-run full test & build suite**
- [ ] **Step 3: Final verification & report to user**
