# Tab Custom POS Inkasakti — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ikon "Custom" di `/posapp` membuka penghitung harga sofa/dipan custom (springbed/kasur placeholder) yang hasilnya bisa jadi draft Quotation, baris keranjang, atau Sales Order + DP.

**Architecture:** Harga disimpan di ERPNext bawaan (Item, varian `Size`/`Colour`, Price List per tingkat bahan, Item Price). Rumus murni di `inkasakti_theme/custom_order/rules.py` (tanpa frappe), dibungkus API whitelisted di `custom_order/api.py`; dokumen ERP dirakit di `custom_order/orders.py`. Frontend React memanggil API (server satu-satunya penghitung) dan menambah baris custom ke keranjang yang sama; saat bayar, baris custom dipisah menjadi Sales Order.

**Tech Stack:** Frappe/ERPNext v16 (Python 3.10+, `unittest` + `tests/frappe_stub.py`), React 19 + zustand + axios (Vite), tes JS `node --test`.

**Spec:** `docs/superpowers/specs/2026-12-17-produk-custom-design.md` (baca bersama rencana ini).

## Global Constraints

- Basis branch: `main` (sudah memuat seluruh `feat/kasir-bertugas-main` yang terpasang di server). Branch kerja: `feat/produk-custom`.
- Jangan ubah inti Frappe/ERPNext/HRMS. Kode server di `inkasakti_theme/custom_order/`; DocType di modul `Inkasakti Theme`.
- Tidak ada penulisan ke ERP produksi (`erp.inkasakti.co.id`) sebelum pengguna menyetujui, termasuk impor data dan perubahan akun.
- Harga hanya dihitung di server; frontend tidak menyalin rumus.
- Nominal rupiah dibulatkan ke 0 desimal dengan `round_half_even` dari `inkasakti_theme/pos_payment/fees.py`.
- Nilai dari spec: tambahan dudukan tunggal Rp112.000; laci Rp952.000 per laci; kolam Rp636.000; DP 50%; refund kesalahan pelanggan 80%, kesalahan perusahaan 100%; batas perjanjian tertulis Rp5.000.000; ukuran baku dipan 90/100/120/160/180/200; estimasi selesai 14 hari. Semua nominal ini disimpan sebagai Item Price atau field settings, bukan konstanta kode.
- Kaki sofa tidak termasuk versi ini. Springbed/kasur: kategori tampil tetapi nonaktif.
- Akun: DP `2121.002 - Uang Muka Pelanggan - IKS`, cancellation fee `4480.000 - Pendapatan Lain lain - IKS`. Company `PT. Inkasakti`.
- Teks UI berbahasa Indonesia; setiap `__()`/`_t()` baru wajib terdaftar di `terminal/easy_pos/locale/main.pot` (dicek `tests/test_pos_translations.py`).
- Nama Price List tetap: `Custom Sofa | Kimmy-Clio`, `Custom Sofa | Hummer-Brentwood-Hylos`, `Custom Sofa | Legacy`, `Custom Sofa | Rivoli`, `Custom Sofa | Austin`, `Custom Sofa | Navaro-Retro`, `Custom Sofa | Capella`, `Custom Dipan | Kimmy`, `Custom Dipan | Upgrade`.
- Kode item: bahan `KAIN-<NAMA>` / `KULIT-<NAMA>` (template, varian atribut `Colour`); model sofa `CS-SOFA-<NAMA>`; aksesori sofa `CS-AKS-<NAMA>`; dipan `CS-DIPAN-<NAMA>` (template, varian atribut `Size`, kode varian `CS-DIPAN-<NAMA>-<ukuran>`); tambahan `CS-TAMBAH-DUDUKAN-TUNGGAL`, `CS-TAMBAH-LACI`, `CS-TAMBAH-KOLAM`, `CS-BONGKAR-PASANG-<ukuran>`.
- Grup item: `Kulit` (di bawah `Raw Material`); grup induk `Custom` berisi `Custom | Sofa`, `Custom | Sofa Aksesori`, `Custom | Dipan`, `Custom | Springbed`, `Custom | Kasur`, `Custom | Tambahan`.
- Jalankan tes: `python3 -m unittest discover -s tests -v` dan `node --test tests/js/*.test.mjs` dari root repo.

## Review Focus

1. Dua baris custom dengan model sama tetapi spesifikasi berbeda tidak boleh tergabung di keranjang. Diuji di Task 7 (`addCustomLine` selalu baris baru).
2. Klien mengirim harga yang dimanipulasi: server menghitung ulang setiap baris dan mengabaikan `rate` dari klien. Diuji di Task 5 (`test_create_order_ignores_client_rate`).
3. Lebar dipan 0, negatif, atau bukan angka, serta set sofa kosong atau berisi 0: ditolak dengan pesan jelas, bukan harga 0. Diuji di Task 1.
4. DP kurang dari 50% oleh peran yang tidak berwenang, atau DP melebihi grand total: ditolak. Diuji di Task 5.
5. Pembatalan dua kali pada Sales Order yang sama tidak boleh mengembalikan DP dua kali. Diuji di Task 5 (`test_cancel_twice_rejected`).

---

### Task 1: Rumus harga murni

**Files:**
- Create: `inkasakti_theme/custom_order/__init__.py` (kosong), `inkasakti_theme/custom_order/rules.py`
- Create: `tests/fixtures/custom_price_cases.json`
- Test: `tests/test_custom_order_rules.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) Line(label: str, amount: float)`
  - `@dataclass(frozen=True) Quote(unit_total: float, lines: tuple[Line, ...], base_size: int | None = None)`
  - `class RuleError(ValueError)` (pesan berbahasa Indonesia)
  - `sofa_quote(per_seat: float, sets: list[list[int]], tunggal: int, tunggal_fee: float) -> Quote`
  - `aksesori_quote(price: float) -> Quote`
  - `size_base(width: float, sizes: list[int]) -> tuple[int, float]`: `(ukuran_acuan, faktor)`
  - `dipan_quote(prices_by_size: dict[int, float], width: float, laci: int = 0, laci_price: float = 0, kolam_price: float | None = None, bongkar_pasang_by_size: dict[int, float] | None = None) -> Quote`; `kolam_price=None` = tanpa kolam, `bongkar_pasang_by_size=None` = tanpa bongkar pasang
  - `check_laci_kulit(laci: int, bahan_grup: str, bahan_code: str) -> None`; `LACI_KULIT_BAHAN = frozenset({"KULIT-AUSTIN", "KULIT-HUMMER"})`
  - `cancellation_split(dp: float, penyebab: str, refund_pelanggan_persen: float, refund_perusahaan_persen: float) -> tuple[float, float]`: `(refund, fee)`; `penyebab` ∈ `{"Pelanggan", "Perusahaan"}`

- [ ] **Step 1: Write the failing tests** (fixture-driven, mengikuti pola `tests/test_pos_payment_fees.py`)

`tests/fixtures/custom_price_cases.json` berisi daftar `{name, fn, args, expected}`; tes memanggil `getattr(rules, fn)(**args)` dan membandingkan `unit_total` (atau tuple). Kasus wajib:

```json
[
 {"name":"premium kimmy set 221 + 2 tunggal","fn":"sofa_quote","args":{"per_seat":1357000,"sets":[[2,2,1]],"tunggal":2,"tunggal_fee":112000},"expected":9723000},
 {"name":"premium kimmy 221+211 tanpa tunggal","fn":"sofa_quote","args":{"per_seat":1357000,"sets":[[2,2,1],[2,1,1]],"tunggal":0,"tunggal_fee":112000},"expected":12213000},
 {"name":"hanya 1 tunggal","fn":"sofa_quote","args":{"per_seat":1357000,"sets":[],"tunggal":1,"tunggal_fee":112000},"expected":1469000},
 {"name":"queen crown 160","fn":"dipan_quote","args":{"prices_by_size":{"90":3980000,"100":4470000,"120":5365000,"160":7150000,"180":8020000,"200":8935000},"width":160},"expected":7150000},
 {"name":"queen crown 195 -> 200","fn":"dipan_quote","args":{"prices_by_size":{"90":3980000,"100":4470000,"120":5365000,"160":7150000,"180":8020000,"200":8935000},"width":195},"expected":8935000},
 {"name":"queen crown 210 prorata","fn":"dipan_quote","args":{"prices_by_size":{"90":3980000,"100":4470000,"120":5365000,"160":7150000,"180":8020000,"200":8935000},"width":210},"expected":9381750},
 {"name":"queen crown 160 + 2 laci + kolam","fn":"dipan_quote","args":{"prices_by_size":{"160":7150000,"200":8935000},"width":160,"laci":2,"laci_price":952000,"kolam_price":636000},"expected":9690000},
 {"name":"lebar 85 -> 90","fn":"size_base","args":{"width":85,"sizes":[90,100,120,160,180,200]},"expected":[90,1.0]},
 {"name":"batal salah pelanggan","fn":"cancellation_split","args":{"dp":5000000,"penyebab":"Pelanggan","refund_pelanggan_persen":80,"refund_perusahaan_persen":100},"expected":[4000000,1000000]},
 {"name":"batal salah perusahaan","fn":"cancellation_split","args":{"dp":5000000,"penyebab":"Perusahaan","refund_pelanggan_persen":80,"refund_perusahaan_persen":100},"expected":[5000000,0]}
]
```

Kunci `prices_by_size` di JSON berupa string; `dipan_quote` harus menerima kunci string atau int. Tes tambahan (`assertRaises(rules.RuleError)`):
- `sofa_quote` dengan `sets=[]` dan `tunggal=0`; `sets=[[2,0,1]]`; `tunggal=-1`.
- `size_base` dengan `width` 0, -5, `"abc"`.
- `dipan_quote` dengan `laci=-1`.
- `check_laci_kulit(1, "Kulit", "KULIT-CLIO")` gagal; `check_laci_kulit(1, "Kulit", "KULIT-AUSTIN")` dan `check_laci_kulit(1, "Kain", "KAIN-KIMMY")` lolos; `check_laci_kulit(0, "Kulit", "KULIT-CLIO")` lolos.
- `cancellation_split(..., penyebab="Lain")` gagal.
- `sofa_quote` set `[[2,2,1]]` + 2 tunggal: `lines` berisi tepat dua `Line`, yaitu `Line("Sofa 7 dudukan", 9499000)` dan `Line("Dudukan tunggal × 2", 224000)`.
- `dipan_quote` lebar 210: `base_size == 200`.

- [ ] **Step 2: Run tests, verify they fail**

Run: `python3 -m unittest tests.test_custom_order_rules -v`
Expected: FAIL / `ModuleNotFoundError: inkasakti_theme.custom_order`

- [ ] **Step 3: Implement `rules.py`**

Pembulatan memakai `round_half_even(x, 0)` dari `pos_payment.fees`. Aturan yang tidak ditentukan oleh tanda tangan:
- `size_base`: ukuran acuan = ukuran baku terkecil ≥ lebar, faktor 1.0. Bila lebar > ukuran terbesar, acuan = terbesar dan faktor = lebar / terbesar.
- `dipan_quote`: baris "Dipan lebar {w} cm (acuan {s})" = harga[s] × faktor. Laci = `laci × laci_price`. Kolam bila `kolam_price` tidak None. Bongkar pasang memakai `size_base` atas kunci tabelnya tanpa prorata (lebar 100 memakai harga 120 bila 100 tidak ada).
- Label `Line` memakai teks Indonesia seperti contoh di Step 1.

- [ ] **Step 4: Run tests, verify they pass**

Run: `python3 -m unittest tests.test_custom_order_rules -v` → PASS

- [ ] **Step 5: Commit** `feat(custom-order): rumus harga sofa, dipan, dan pembatalan`

---

### Task 2: DocType `Inkasakti Custom Settings` dan pemuatnya

**Files:**
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_custom_settings/{__init__.py,inkasakti_custom_settings.json,inkasakti_custom_settings.py}` (Single, modul `Inkasakti Theme`)
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_custom_tingkat_bahan/…` (istable)
- Create: `inkasakti_theme/inkasakti_theme/doctype/inkasakti_custom_bongkar_pasang/…` (istable)
- Create: `inkasakti_theme/custom_order/settings.py`
- Test: `tests/test_custom_order_settings.py`

**Interfaces:**
- Produces: `DOCTYPE = "Inkasakti Custom Settings"`; `load() -> Settings` (dataclass frozen) dengan atribut di bawah; `user_has_any_role(roles: tuple[str, ...]) -> bool`.

Field settings (nama field = atribut `Settings`):

| field | tipe | default |
| --- | --- | --- |
| `tingkat_bahan` | Table → `Inkasakti Custom Tingkat Bahan` (`bahan` Link Item, `price_list_sofa` Link Price List, `price_list_dipan` Link Price List) | – |
| `item_dudukan_tunggal`, `item_laci`, `item_kolam` | Link Item | `CS-TAMBAH-…` |
| `bongkar_pasang` | Table → `Inkasakti Custom Bongkar Pasang` (`ukuran` Int, `item` Link Item) | – |
| `dipan_tanpa_kolam` | Small Text (satu kode template dipan per baris) | `CS-DIPAN-MOLISS` |
| `price_list_tambahan` | Link Price List | `Harga Jual Standar` |
| `price_list_modal` | Link Price List | `Harga Beli Standar` |
| `peran_lihat_modal`, `peran_dp_kurang` | Table → `Inkasakti HR Role` (pakai ulang child yang ada) | – |
| `dp_persen` | Percent | 50 |
| `refund_pelanggan_persen` / `refund_perusahaan_persen` | Percent | 80 / 100 |
| `batas_perjanjian` | Currency | 5000000 |
| `masa_berlaku_draft_hari` / `estimasi_selesai_hari` | Int | 30 / 14 |
| `akun_dp` / `akun_cancellation_fee` | Link Account | `2121.002 - Uang Muka Pelanggan - IKS` / `4480.000 - Pendapatan Lain lain - IKS` |

`Settings.tingkat` = `dict[str, tuple[str, str]]` (kode template bahan → (price list sofa, price list dipan)); `Settings.bongkar_pasang` = `dict[int, str]`; `Settings.dipan_tanpa_kolam` = `frozenset[str]`; peran = `tuple[str, ...]`.

- [ ] **Step 1: Write the failing tests** — dengan `frappe_stub.install()` dan `frappe.get_cached_doc` mengembalikan `_dict` settings (pola `tests/test_pos_payment_api.py`):
  - `test_load_maps_tables`: dua baris tingkat → `load().tingkat["KULIT-AUSTIN"] == ("Custom Sofa | Austin", "Custom Dipan | Upgrade")`; `bongkar_pasang[160] == "CS-BONGKAR-PASANG-160"`; `dipan_tanpa_kolam == {"CS-DIPAN-MOLISS"}` dari teks `"CS-DIPAN-MOLISS\n"`.
  - `test_doctype_json_defaults`: baca JSON DocType, pastikan default `dp_persen` "50", `refund_pelanggan_persen` "80", `batas_perjanjian` "5000000", `issingle` 1, `module` "Inkasakti Theme".
  - `test_user_has_any_role`: `frappe.get_roles` stub → `("Kasir POS",)`; `user_has_any_role(("System Manager",))` False.
- [ ] **Step 2: Run, verify fail** — `python3 -m unittest tests.test_custom_order_settings -v`
- [ ] **Step 3: Implement** DocType JSON (salin bentuk dari `inkasakti_pos_settings`), controller kosong, `settings.py` (`frappe.get_cached_doc(DOCTYPE)`).
- [ ] **Step 4: Run, verify pass**
- [ ] **Step 5: Commit** `feat(custom-order): pengaturan custom (Inkasakti Custom Settings)`

---

### Task 3: Instalasi field, grup item, validasi perjanjian

**Files:**
- Create: `inkasakti_theme/custom_order/install.py`
- Modify: `inkasakti_theme/pos_payment/install.py` (`add_workspace_link(doctype=DOCTYPE, block_id="ik-pos-settings")` diberi parameter agar bisa dipakai ulang)
- Modify: `inkasakti_theme/hooks.py` (`after_install`, `after_migrate` + `inkasakti_theme.custom_order.install.run`; `doc_events["Sales Order"]["before_submit"] = "inkasakti_theme.custom_order.orders.validate_perjanjian"`)
- Create: `inkasakti_theme/custom_order/orders.py` (fungsi `validate_perjanjian` saja dulu)
- Test: `tests/test_custom_order_install.py`, tambah kasus di `tests/test_hooks.py`

**Interfaces:**
- Produces custom field (semua `custom_ik_…`, `no_copy` 0 agar ikut saat Quotation → Sales Order):
  - Quotation & Sales Order: `custom_ik_jenis_pesanan` (Select `\nCustom\nReady Stock`), `custom_ik_perjanjian_tertulis` (Check).
  - Sales Order saja: `custom_ik_alasan_batal` (Select `\nPelanggan\nPerusahaan`, read_only), `custom_ik_batal_diproses` (Check, read_only).
  - Quotation Item & Sales Order Item: `custom_ik_kain` (Link Item), `custom_ik_warna` (Data), `custom_ik_ukuran` (Data), `custom_ik_konfigurasi` (Data), `custom_ik_tambahan` (Small Text), `custom_ik_catatan_produksi` (Small Text), `custom_ik_spesifikasi` (JSON, hidden).
- Produces: `install.run()`; `orders.validate_perjanjian(doc, method=None)`.

- [ ] **Step 1: Failing tests**
  - `test_fields_declared`: rekam argumen `create_custom_fields` stub; semua fieldname di atas ada pada doctype yang benar.
  - `test_item_groups_created_once`: `frappe.db.exists` stub; `run()` dua kali membuat `Kulit` dengan parent `Raw Material` dan 6 grup `Custom | …` di bawah `Custom` (is_group 1) sekali saja.
  - `test_validate_perjanjian`: doc `_dict(custom_ik_jenis_pesanan="Custom", grand_total=5000001, custom_ik_perjanjian_tertulis=0)` → `ValidationError`; `grand_total=5000000` lolos; jenis `Ready Stock` lolos; perjanjian 1 lolos.
  - `test_hooks.py`: hook Sales Order `before_submit` dan `custom_order.install.run` terdaftar di `after_migrate`.
- [ ] **Step 2: Run, verify fail**
- [ ] **Step 3: Implement** (batas dibaca dari `settings.load().batas_perjanjian`; pesan: `"Pesanan custom di atas Rp{batas} wajib memiliki perjanjian tertulis."`).
- [ ] **Step 4: Run all python tests, verify pass** — `python3 -m unittest discover -s tests -v` (tes `pos_payment` tetap hijau setelah refactor `add_workspace_link`).
- [ ] **Step 5: Commit** `feat(custom-order): field pesanan custom, grup item, wajib perjanjian`

---

### Task 4: API katalog dan hitung harga

**Files:**
- Create: `inkasakti_theme/custom_order/api.py`
- Test: `tests/test_custom_order_api.py`

**Interfaces:**
- Consumes: `rules.*` (Task 1), `settings.load`, `settings.user_has_any_role` (Task 2).
- Produces (semua `@frappe.whitelist()`):
  - `get_catalog(kategori: str) -> dict` dengan `kategori` ∈ `Sofa|Dipan|Springbed|Kasur`. Hasil: `{"kategori", "aktif": bool, "models": [{"item_code","item_name","image","jenis": "dudukan"|"aksesori"|"dipan","ukuran": [int],"bahan_tersedia": [kode template bahan],"kolam": bool}], "bahan": [{"item_code","item_name","grup": "Kain"|"Kulit","warna": [{"item_code","colour"}]}], "laci_kulit_bahan": [..]}`. Springbed/Kasur → `aktif: False`, `models: []`.
  - `quote(spec: dict | str) -> dict` dengan spec `{kategori, model, bahan, warna, sets, tunggal, lebar, laci, kolam, bongkar_pasang, qty}` → `{"item_code", "unit_total", "lines": [{"label","amount"}], "base_size", "spesifikasi": {...spec, "konfigurasi": str, "tambahan": str}, "modal": float | None}`.
  - Fungsi internal yang dipakai Task 5: `compute(spec: dict) -> dict` (isi sama dengan `quote`, tanpa pengecekan peran untuk `modal`).

Aturan yang tidak tersirat dari tanda tangan:
- "Tersedia" = ada `Item Price` untuk model (dipan: salah satu variannya) di price list tingkat bahan itu. Ambil dengan satu `frappe.get_all("Item Price", filters={"price_list": ["in", lists], "item_code": ["in", codes]}, fields=["item_code","price_list","price_list_rate"])`.
- `jenis` dari `item_group`: `Custom | Sofa` → dudukan, `Custom | Sofa Aksesori` → aksesori, `Custom | Dipan` → dipan.
- Dipan: `item_code` hasil = varian ukuran acuan; `prices_by_size` dari varian (`Item Variant Attribute` `Size`). Kolam ditolak bila template ada di `dipan_tanpa_kolam`. `check_laci_kulit` dipanggil dengan grup item bahan.
- `modal` = Item Price `price_list_modal` untuk `item_code` × pengali yang sama (jumlah dudukan atau faktor prorata); `None` bila tidak ada harga atau pengguna tidak memiliki peran `peran_lihat_modal`.
- `konfigurasi`: sofa `"2-2-1 + 2-1-1 + 2 tunggal"`; dipan `"Lebar 210 cm (acuan 200)"`. `tambahan`: `"Laci × 2, Kolam, Bongkar pasang"`.
- `RuleError` dan input tidak valid diubah jadi `frappe.throw(msg)`.

- [ ] **Step 1: Failing tests** (stub `frappe.get_all`/`get_cached_doc`/`get_roles`, data dua model sofa, satu template dipan dengan varian 160 & 200, dua bahan):
  - `test_catalog_availability`: model `CS-SOFA-PRINCESS` hanya punya harga di `Custom Sofa | Kimmy-Clio` dan `Custom Sofa | Legacy` → `bahan_tersedia == ["KAIN-KIMMY","KULIT-CLIO","KAIN-LEGACY"]` (urut sesuai tabel tingkat); `KULIT-HUMMER` tidak termasuk.
  - `test_catalog_inactive_categories`: `get_catalog("Kasur")["aktif"] is False`.
  - `test_quote_sofa`: Sofa Premium, `KAIN-KIMMY`, sets `[[2,2,1]]`, tunggal 2 → `unit_total == 9723000`, `spesifikasi["konfigurasi"] == "2-2-1 + 2 tunggal"`.
  - `test_quote_unavailable_combo_rejected`: Princess + `KULIT-HUMMER` → `ValidationError`.
  - `test_quote_dipan_prorata_variant`: lebar 210 → `item_code == "CS-DIPAN-QUEEN-CROWN-200"`, `unit_total == 9381750`.
  - `test_quote_kolam_moliss_rejected`.
  - `test_modal_hidden_without_role` dan `test_modal_shown_with_role` (modal 900000/dudukan × 7 = 6300000).
- [ ] **Step 2: Run, verify fail**
- [ ] **Step 3: Implement `api.py`**
- [ ] **Step 4: Run, verify pass**
- [ ] **Step 5: Commit** `feat(custom-order): API katalog dan hitung harga`

---

### Task 5: Draft Quotation, Sales Order + DP, pembatalan

**Files:**
- Modify: `inkasakti_theme/custom_order/orders.py`
- Modify: `inkasakti_theme/custom_order/api.py` (endpoint di bawah)
- Create: `inkasakti_theme/public/js/sales_order_custom.js` (tombol "Batalkan Pesanan Custom" di form Sales Order bila `custom_ik_jenis_pesanan == "Custom"`, docstatus 1, dan belum `custom_ik_batal_diproses`; dialog `penyebab` (Pelanggan/Perusahaan) + `mode_of_payment`, memanggil `cancel_custom_order`, lalu reload)
- Modify: `inkasakti_theme/hooks.py` (`doctype_js["Sales Order"] = "public/js/sales_order_custom.js"`)
- Test: `tests/test_custom_order_orders.py`, kasus `doctype_js` di `tests/test_hooks.py`

**Interfaces:**
- Consumes: `api.compute(spec)` (Task 4), `settings.load()`, `rules.cancellation_split`.
- Produces (pembangun dokumen murni, mengembalikan `dict` untuk `frappe.get_doc`):
  - `build_lines(computed: list[dict], qtys: list[int]) -> list[dict]`: field item `item_code`, `qty`, `price_list_rate`, `rate` (= `unit_total`), dan seluruh `custom_ik_*`.
  - `build_quotation(customer: str, lines: list[dict], company: str, transaction_date: str, valid_till: str) -> dict`
  - `build_sales_order(customer: str, lines: list[dict], company: str, transaction_date: str, delivery_date: str, perjanjian: bool, coupon_code: str | None) -> dict`
  - `build_dp_payment_entry(sales_order: dict, amount: float, mode_of_payment: str, paid_to: str, akun_dp: str, kasir_bertugas: str, opening_entry: str | None) -> dict`: Payment Entry `Receive`, `paid_from = akun_dp`, referensi Sales Order `allocated_amount = amount`, isi `custom_kasir_bertugas` dan `custom_ep_opening_entry` (field sudah ada dari `pos_payment`).
  - `build_refund_payment_entry(sales_order: dict, amount: float, mode_of_payment: str, paid_from: str, akun_dp: str) -> dict` (`Pay`, `paid_to = akun_dp`)
  - `build_fee_journal_entry(sales_order: dict, fee: float, akun_dp: str, akun_fee: str, company: str, posting_date: str) -> dict`: debit `akun_dp` (party Customer), kredit `akun_fee`.
- Produces endpoint (`api.py`, whitelisted): `save_draft(lines: list, customer: str, quotation: str | None = None) -> str`; `list_drafts() -> list[dict]` (Quotation `docstatus=0`, `custom_ik_jenis_pesanan="Custom"`, milik owner bila bukan manajer); `load_draft(quotation: str) -> dict` (`{"customer", "lines": [spesifikasi+qty]}`); `create_order(payload: dict) -> dict` (`{"sales_order","payment_entry"}`); `cancel_custom_order(sales_order: str, penyebab: str, mode_of_payment: str) -> dict`.
- `payload` untuk `create_order`: `{customer, lines: [{spec, qty}], dp: {mode_of_payment, amount}, perjanjian, coupon_code, kasir_bertugas, opening_entry, quotation}`.

Aturan:
- `create_order`: setiap baris dihitung ulang dengan `compute(spec)`. `rate` dari klien diabaikan. Sales Order disubmit dengan `delivery_date = hari ini + estimasi_selesai_hari`, lalu Payment Entry DP disubmit. Bila ada `quotation`, set `prevdoc_docname`/`quotation_item` agar terhubung, lalu Quotation disubmit agar statusnya Ordered. Dijalankan dalam satu request; error di Payment Entry → `frappe.db.rollback()`.
- DP minimal `dp_persen`% dari `grand_total` kecuali pengguna punya peran `peran_dp_kurang`. DP > grand_total ditolak. Akun kas/bank pembayaran dari `get_bank_cash_account(mode_of_payment, company)`.
- `cancel_custom_order`: butuh `frappe.has_permission("Sales Order", "cancel")`. Ditolak bila `custom_ik_batal_diproses`. DP = jumlah `allocated_amount` Payment Entry submitted yang mereferensikan SO. `(refund, fee) = cancellation_split(...)`. Buat refund PE (bila refund > 0) dan JE fee (bila fee > 0), lalu set `custom_ik_alasan_batal`, `custom_ik_batal_diproses = 1`, dan status SO `Closed` (`update_status("Closed")`).

- [ ] **Step 1: Failing tests**
  - `test_build_sales_order_fields`: dua baris → `items[0]["custom_ik_konfigurasi"]`, `rate == unit_total`, `custom_ik_jenis_pesanan == "Custom"`, `delivery_date` = tanggal + 14 hari.
  - `test_dp_payment_entry_uses_dp_account`: `paid_from == "2121.002 - Uang Muka Pelanggan - IKS"`, `references[0]["reference_doctype"] == "Sales Order"`.
  - `test_create_order_ignores_client_rate`: payload `rate: 1` → SO yang dibuat stub memiliki `rate == 9723000`.
  - `test_dp_below_minimum_rejected` (DP 40% tanpa peran → ValidationError) dan `test_dp_below_minimum_allowed_for_role`.
  - `test_dp_above_total_rejected`.
  - `test_cancel_customer_fault`: DP 5.000.000 → refund PE 4.000.000 dan JE 1.000.000 dengan kredit `4480.000 - Pendapatan Lain lain - IKS`.
  - `test_cancel_company_fault_no_journal`: refund 5.000.000, tidak ada JE.
  - `test_cancel_twice_rejected`.
  - `test_load_draft_roundtrip`: `build_quotation` → baris `custom_ik_spesifikasi` → `load_draft` mengembalikan spec yang sama.
- [ ] **Step 2: Run, verify fail**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run all python tests, verify pass**
- [ ] **Step 5: Commit** `feat(custom-order): draft quotation, sales order dengan DP, pembatalan`

---

### Task 6: Halaman Custom di posapp

**Files:**
- Create: `terminal/posapp/src/api/CustomOrder.js` (axios ke `/api/method/inkasakti_theme.custom_order.api.<fn>`, pola `src/api/PaymentRules.js`): `getCatalog(kategori)`, `quote(spec)`, `saveDraft(lines, customer, quotation)`, `listDrafts()`, `loadDraft(name)`, `createOrder(payload)`, `cancelOrder(salesOrder, penyebab, modeOfPayment)`.
- Create: `terminal/posapp/src/utils/customOrder.js` (murni, tanpa import React/zustand)
- Create: `terminal/posapp/src/pages/CustomOrderPage.jsx`, `terminal/posapp/src/components/CustomOrder/{BahanPicker.jsx,SpecForm.jsx,QuoteSummary.jsx,style.css}`
- Modify: `terminal/posapp/src/routes.jsx` (`/posapp/custom`), `terminal/posapp/src/components/Sidebar/index.jsx` (item kedua setelah Terminal: `{ icon: "bi-rulers", label: _t("Custom"), to: "/posapp/custom", primary: true }`)
- Modify: `terminal/easy_pos/locale/main.pot` (+ terjemahan id bila ada file `.po`)
- Test: `tests/js/pos_custom_order.test.mjs`

**Interfaces:**
- Consumes: endpoint Task 4–5.
- Produces (`utils/customOrder.js`):
  - `parseSets(text: string) -> number[][]`: `"221 211"` → `[[2,2,1],[2,1,1]]`; `""` → `[]`; karakter selain digit 1–9 dan spasi → `throw Error`.
  - `bahanTabs(bahan: object[], tersedia: string[]) -> [{grup: "Kain"|"Kulit", disabled: boolean, items: [{...bahan, disabled: boolean}]}]`: tab `disabled` bila tidak ada satu pun bahan tersedia.
  - `cartLineFromQuote(quote: object, qty: number) -> {item_code, rate, qty, meta: {custom: spesifikasi, item_name}}`

Perilaku halaman (spec 5.1):
- Kategori Sofa | Dipan | Springbed | Kasur. Springbed/Kasur tampil nonaktif dengan label "Segera".
- Pilih model, lalu bahan lewat tab Kain/Kulit. Tab atau bahan yang `disabled` memakai `aria-disabled`, `pointer-events: none`, dan opasitas rendah: tidak bisa di-hover atau diklik.
- Pilih warna, lalu isi konfigurasi: input set (`"221 211"`) dan jumlah tunggal untuk sofa, atau lebar cm untuk dipan, plus laci (angka), kolam, bongkar pasang.
- Setiap perubahan memanggil `quote` dengan debounce 300 ms. Rincian dan total tampil di `QuoteSummary`; baris modal hanya bila `modal != null`.
- Daftar "Rincian pesanan" (beberapa produk). Tombol: Simpan draft (butuh pelanggan; pakai picker pelanggan yang ada di `components/Customer`), Muat draft, Masuk keranjang (`addCustomLine` di Task 7, lalu navigasi ke `/posapp/terminal`).
- Halaman butuh koneksi. Saat offline, tampilkan pesan dan nonaktifkan tombol (pakai status dari `engine/connectivity.js`).

- [ ] **Step 1: Failing JS tests** — `parseSets` (3 kasus + error), `bahanTabs` (tab Kulit nonaktif bila tak ada kulit tersedia; Princess: Hummer nonaktif), `cartLineFromQuote` (rate = `unit_total`, `meta.custom.konfigurasi` terbawa).
- [ ] **Step 2: Run, verify fail** — `node --test tests/js/pos_custom_order.test.mjs`
- [ ] **Step 3: Implement utils, API client, halaman, rute, sidebar, entri `main.pot`**
- [ ] **Step 4: Verify** — `node --test tests/js/*.test.mjs` PASS; `python3 -m unittest tests.test_pos_translations -v` PASS; `cd terminal/posapp && yarn lint` tanpa error baru.
- [ ] **Step 5: Commit** `feat(posapp): halaman Custom dengan ikon di sidebar`

---

### Task 7: Keranjang: baris custom, pemisahan saat bayar

**Files:**
- Modify: `terminal/posapp/src/store/cartStore.js` (aksi `addCustomLine(line, precision)`: selalu baris baru dengan `custom` dan `custom_line_id` unik; `addItem` tidak menggabung ke baris ber-`custom`)
- Modify: `terminal/posapp/src/components/Cart/index.jsx`, `CartBar.jsx` (badge "Custom" + `custom.konfigurasi`/`warna` di bawah nama baris; qty boleh diubah, rate tidak)
- Create: `terminal/posapp/src/components/Cart/CustomCheckoutModal.jsx`
- Modify: `terminal/posapp/src/utils/customOrder.js`: `splitCart(items) -> {custom: [], ready: []}`, `dpMinimum(total: number, persen: number) -> number` (dibulatkan ke atas ke rupiah)
- Test: `tests/js/pos_custom_order.test.mjs` (tambah kasus)

**Interfaces:**
- Consumes: `createOrder` (Task 6 API), `cartLineFromQuote`.
- Produces: `useCartStore().addCustomLine(line, precision)`.

Perilaku:
- Tombol Bayar: bila `splitCart(items).custom` tidak kosong, buka `CustomCheckoutModal` lebih dulu. Isinya ringkasan baris custom, total, DP (default `dpMinimum`, editable), metode bayar dari profil, dan kotak "Perjanjian tertulis dibuat" (wajib bila total > batas).
- Setelah `createOrder` sukses, baris custom dihapus dari keranjang dan muncul toast nomor Sales Order. Bila masih ada baris ready stock, alur bayar invoice POS yang ada berlanjut. Bila tidak ada, keranjang dibersihkan.
- "Simpan draf" keranjang dengan baris custom ditolak dengan toast: "Simpan draft custom dari halaman Custom."
- Kasir bertugas dan `opening_entry` diambil dari store sesi yang ada (`posSessionStore`).

- [ ] **Step 1: Failing JS tests** — `splitCart` (campuran 2 custom + 1 ready), `dpMinimum(9723000, 50) == 4861500`, `dpMinimum(9723001, 50) == 4861501`.
- [ ] **Step 2: Run, verify fail**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Verify** — semua tes JS dan python PASS; `yarn build` sukses di `terminal/posapp`.
- [ ] **Step 5: Commit** `feat(posapp): baris custom di keranjang dan checkout sales order + DP`

---

### Task 8: Data awal untuk diimpor (ditinjau pengguna)

**Files:**
- Create: `docs/custom_order/import/01_colour.csv` (Item Attribute `Colour`: `attribute_value`, `abbr`)
- Create: `docs/custom_order/import/02_item_bahan.csv` (11 template + varian warna)
- Create: `docs/custom_order/import/03_item_model.csv` (41 baris sofa/aksesori, 9 template dipan + 54 varian `Size`, item tambahan)
- Create: `docs/custom_order/import/04_price_list.csv` (9 Price List di Global Constraints, selling 1, IDR)
- Create: `docs/custom_order/import/05_item_price.csv`
- Create: `docs/custom_order/import/06_settings.md` (isian `Inkasakti Custom Settings`: tabel tingkat bahan dan bongkar pasang)
- Test: `tests/test_custom_order_seed.py`

Sumber:
- Harga sofa: foto "Daftar Harga Sofa Update 2026". "-" berarti tidak ada baris.
- Harga dipan: tabel PRD §1.2.
- Tambahan: laci 952000, kolam 636000, dudukan tunggal 112000, bongkar pasang 90: 385000, 120: 510000, 160: 636000, 180: 765000, 200: 890000. Item Price di `Harga Jual Standar`.
- Warna: Whimsical "Sitemap Inkasa" → mindmap "Kain Pilihan Inkasa" (Hummer 42, Austin 30, Clio ±27, Brentwood ±24, Rivoli 22, Hylos ±20, Retro 11, Navaro 9, Capella 8). Kimmy dan Legacy tanpa varian.
- Tingkat: Kimmy & Clio → `Custom Sofa | Kimmy-Clio` / `Custom Dipan | Kimmy`; Hummer, Brentwood, Hylos → `…Hummer-Brentwood-Hylos` / Upgrade; Legacy, Rivoli, Austin, Capella → masing-masing / Upgrade; Navaro & Retro → `…Navaro-Retro` / Upgrade.
- Bahan dan model custom: `is_stock_item` bahan = 1 (bahan baku), model/tambahan = 0.

- [ ] **Step 1: Failing test** `tests/test_custom_order_seed.py`:
  - Setiap `item_code` di `05_item_price.csv` ada di `02`/`03`; setiap `price_list` ada di `04`.
  - Cek titik: `CS-SOFA-PREMIUM` @ Kimmy-Clio 1357000 dan @ Capella 1857000; `CS-SOFA-PRINCESS` hanya di Kimmy-Clio (2935000) dan Legacy (3756000); `CS-SOFA-RECLINING-LAMA-BARU` 4558000 di 5 tingkat dan tidak ada di Navaro-Retro/Capella; `CS-DIPAN-QUEEN-CROWN-160` @ `Custom Dipan | Kimmy` 7150000; `CS-DIPAN-KING-CROWN-200` @ Upgrade 11289000.
  - 54 varian dipan (9 × 6); `abbr` Colour unik.
  - Baris sofa berjumlah 41 model/aksesori dengan nama sesuai foto.
- [ ] **Step 2: Run, verify fail**
- [ ] **Step 3: Isi CSV** dari sumber di atas. Tandai angka yang kurang terbaca dalam kolom `catatan` CSV item price (minimal Throne Upgrade 120 dan bongkar pasang 160).
- [ ] **Step 4: Run, verify pass**
- [ ] **Step 5: Commit** `docs(custom-order): data impor item, warna, dan harga`

---

### Task 9: Penerapan dan uji penerimaan di situs (gerbang pengguna)

Tidak ada kode. Setiap langkah tulis ke ERP **menunggu "ya" pengguna**, dan langkah yang sudah disetujui dicatat di PR.

- [ ] **Step 1: PR** dari `feat/produk-custom` ke `main`; minta pengguna meninjau CSV Task 8 (terutama angka bertanda).
- [ ] **Step 2: Deploy** (oleh pengguna/admin server, perintah README terminal: `git -C apps/inkasakti_theme pull --ff-only origin main`, `python3 apps/inkasakti_theme/integrations/easypos/install.py <site>`, `bench --site <site> migrate`, `bench restart`, build posapp).
- [ ] **Step 3: Akun DP** (disetujui pengguna 17-12-2026): ERPNext v16 mewajibkan `default_advance_received_account` ber-`root_type` Liability dan `account_type` Receivable (`erpnext/setup/doctype/company/company.py:339`); akun lama `2121.001 - Dp Penjualan - IKS` berjenis Bank sehingga tidak dipakai. Buat Account `2121.002 - Uang Muka Pelanggan - IKS` (account_number `2121.002`, account_name `Uang Muka Pelanggan`, parent `2121.000 - Pendapatan di Terima di Muka - IKS`, Liability, Receivable), lalu set Company `PT. Inkasakti`: `book_advance_payments_in_separate_party_account = 1`, `default_advance_received_account = 2121.002 - Uang Muka Pelanggan - IKS`.
- [ ] **Step 4: Impor** CSV 01→05 lewat Data Import (urut), lalu isi `Inkasakti Custom Settings` sesuai `06_settings.md`.
- [ ] **Step 5: Uji penerimaan spec §6** di `/posapp/custom` dengan pelanggan uji. Catat nomor dokumen:
  - Sofa Premium Kimmy set 221 + 2 tunggal = Rp9.723.000.
  - Princess: Hummer nonaktif.
  - Dipan Queen Crown 160 / 195 / 210 = 7.150.000 / 8.935.000 / 9.381.750; 2 laci +1.904.000; laci + kain kulit Clio ditolak.
  - Sales Order + DP 50%: laporan Profit and Loss periode berjalan tidak bertambah dari DP; saldo `2121.002` bertambah sebesar DP.
  - Pembatalan salah pelanggan: refund 80%, 20% masuk `4480.000`.
  - Pengguna Kasir POS tidak melihat modal. Keranjang campuran menghasilkan 1 Sales Order + 1 invoice POS.
- [ ] **Step 6:** Perbarui PRD (status fitur, commit terpasang, hasil uji) setelah pengguna menyatakan lulus.
