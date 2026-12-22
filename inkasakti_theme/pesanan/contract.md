# Kontrak API Pesanan

Semua endpoint ada di `/api/method/inkasakti_theme.pesanan.api.<fungsi>`. Respons sukses berada di `message`. Pakai sesi Frappe. Untuk POST, kirim JSON dan header `X-Frappe-CSRF-Token`.

## Aturan umum

- **`client_key` wajib pada setiap POST.** Isi 8–140 karakter `[A-Za-z0-9_-]`, misalnya `crypto.randomUUID()`. Buat satu kunci per niat pengguna. Pakai kunci yang sama saat mengulang setelah timeout: server mengembalikan keadaan terkini tanpa mencatat dua kali. Buat kunci baru setelah server menolak permintaan dan pengguna mengubah isian.
- Kunci yang sudah dipakai untuk aksi atau pengguna lain ditolak.
- 403 berarti tidak berhak. 417 berarti isian ditolak; tampilkan pesan di `_server_messages`.
- Jumlah hasil selalu bilangan bulat. Uang dalam Rupiah. Tarif `0` berarti **tarif kosong** dan perlu dilengkapi.
- Waktu berupa string zona waktu situs. Tanggal `YYYY-MM-DD`. Hari pembayaran dan jam tutup rekap dihitung dalam WIT.
- Mata uang, status, dan pilihan di bawah adalah nilai persis (huruf besar/kecil berpengaruh).

## Hak akses

| Kemampuan di `get_boot().roles` | Siapa | Boleh |
| --- | --- | --- |
| `manajer` | Role `Manajer Pesanan` | Melihat papan, tukang, laporan, dan rekap. Mengubah pengaturan operasional. Membuat kartu, mendelegasikan PIC, membuat rekap, mengajukan dana, membayar tukang |
| PIC kartu | Manajer yang tercatat di `pic` kartu itu | Cek bahan, menugaskan, menarik tugas, mengatur tarif, membatalkan kartu |
| `penerima_hasil` | Pengguna pada Inkasakti Pesanan Settings yang juga memegang role `Manajer Pesanan` | ACC, mengembalikan laporan, membatalkan penerimaan |
| `tukang` | Role `Tukang Borongan` dengan profil Inkasakti Tukang aktif | Tugas dan penghasilan sendiri |
| `accounting` | Role `Accounting Pesanan` atau `Accounts Manager` | Melihat rekap, mencatat penyerahan dana |
| `istimewa` | Akun `Administrator`, role `Tester Pesanan`, atau nama pada `pengguna_tester_aplikasi` | Semua di atas, hanya di `/pesanan` |

Role pada tabel ini adalah bawaan. System Manager dapat menggantinya di Inkasakti Pesanan Settings (`peran_manajer_pesanan`, `peran_tukang`, `peran_accounting`). Tabel yang kosong kembali ke bawaan.

## Nilai pilihan (juga ada di `get_boot().pilihan`)

- `jenis`: `Ready Stock`, `Custom`
- `kategori`: `Sofa`, `Dipan`
- `satuan`: `Set`, `Dudukan`, `Unit`, `Buah`
- `tahap`: sesuai pengaturan, bawaan `Belum Mulai`, `Potong`, `Jahit`, `Perakitan`. Butir pertama adalah keadaan sebelum mulai dan tidak dapat dipilih tukang. Kartu lama menyimpan nama tahap saat dicatat
- `metode_bayar`: sesuai pengaturan, bawaan `Tunai`, `Transfer`
- `bahan_status`: `Belum Dicek`, `Siap`, `Kurang`
- `kendala_jenis`: `Bahan`, `Alat`, `Spesifikasi`, `Lainnya`
- Status kartu (kolom papan): `Antrean`, `Ditugaskan`, `Dikerjakan`, `Dilaporkan Selesai`, `Hasil Diverifikasi`, `Dibatalkan`

## Bentuk data

**Pengaturan** (`get_boot().pengaturan` dan hasil `update_settings`)

```json
{"penerima_hasil": "…", "hari_pembayaran": "Sabtu", "jam_tutup_rekap": "17:00", "perlakuan_laporan_terlambat": "Masuk Periode Berikutnya",
 "daftar_tahap_kerja": ["Belum Mulai", "Potong", "Jahit", "Perakitan"], "daftar_metode_bayar": ["Tunai", "Transfer"],
 "satu_tukang_per_sofa": true, "wajib_foto_referensi": false, "wajib_foto_hasil": false,
 "satuan_default_sofa_promo": "Set", "satuan_default_sofa_custom": "Dudukan", "satuan_default_dipan": "Unit",
 "gudang_bahan": "", "gudang_barang_jadi": "", "tanggal_mulai_antrean": null, "desk_settings_url": "/app/inkasakti-pesanan-settings"}
```

- `jam_tutup_rekap` kosong berarti akhir hari pembayaran. Bila terisi, hasil yang di-ACC pada jam itu atau sesudahnya mengikuti `perlakuan_laporan_terlambat`: `Masuk Periode Berikutnya` atau `Tetap Masuk Rekap Berjalan` (sampai akhir hari). Yang dihitung adalah waktu ACC, bukan waktu tukang melapor.
- `satuan_default_*` hanya isian awal untuk UI. Nilainya `Set`, `Dudukan`, atau `Unit`.

**Kartu**

```json
{
  "name": "PSN-2026-00001", "jenis": "Custom", "kategori": "Dipan", "status": "Dikerjakan",
  "pic": "pic@x", "pic_nama": "…", "item_code": "…", "model": "…", "kain": "…", "warna": "…", "spesifikasi": "…",
  "customer": "…", "sales_order": "SO-…", "sales_order_item": "…",
  "satuan": "Unit", "qty": 3, "qty_ditugaskan": 3, "qty_dilaporkan": 0, "qty_diterima": 2, "qty_sisa": 1, "qty_belum_ditugaskan": 0,
  "tanggal_target": "2027-01-10", "bahan_status": "Siap", "bahan_catatan": "", "foto_url": "",
  "ada_kendala": false, "status_upah": "Belum Dibayar",
  "penugasan": [{
    "penugasan": "a1b2c3d4e5", "tukang": "TKG-0001", "tukang_nama": "…", "status": "Aktif", "tahap": "Jahit",
    "ditugaskan_pada": "…", "mulai_pada": "…",
    "kendala": "", "kendala_jenis": "", "kendala_pada": null,
    "baris": [{"baris": "f6a7b8c9d0", "jenis": "Pokok", "uraian": "…", "satuan": "Unit",
               "qty": 3, "qty_dilaporkan": 0, "qty_diterima": 2, "qty_sisa": 1, "tarif": 250000}]
  }]
}
```

- `qty_dilaporkan` = dilaporkan tukang dan masih menunggu ACC. `qty_sisa` = belum dilaporkan maupun diterima.
- `status` penugasan: `Aktif`, `Selesai`, `Ditarik`.
- `jenis` baris: `Pokok` (satu per penugasan) atau `Ekstra` (meja, bantal, dan lainnya; nol atau lebih).
- `status_upah`: `Belum Ada`, `Belum Dibayar`, `Sebagian`, `Dibayar`.
- `customer`, `sales_order`, dan `sales_order_item` kosong untuk Ready Stock. Kartu yang dikirim ke tukang tidak memuat `customer`, `pic`, `status_upah`, atau penugasan tukang lain.

**Laporan**

```json
{
  "name": "LPR-2026-00001", "pesanan": "PSN-…", "penugasan": "a1b2c3d4e5", "tukang": "TKG-0001", "tukang_nama": "…",
  "status": "Menunggu", "catatan": "", "alasan": "", "foto_url": "", "dilaporkan_pada": "…",
  "hasil": [{"baris": "f6a7b8c9d0", "jenis": "Pokok", "uraian": "…", "satuan": "Unit", "qty": 2, "qty_diterima": 0, "qty_dikembalikan": 0}]
}
```

`status`: `Menunggu` (masih ada jumlah yang belum diputuskan), `Diterima`, `Diterima Sebagian`, `Dikembalikan`.

**Penerimaan**

```json
{"name": "TRM-2026-00001", "laporan": "LPR-…", "pesanan": "PSN-…", "tukang": "TKG-0001", "tukang_nama": "…",
 "model": "…", "sales_order": null, "status": "Diterima", "total": 500000, "tarif_kosong": 0, "slip": null, "catatan": "",
 "diterima_oleh": "…", "diterima_pada": "…",
 "hasil": [{"baris": "…", "jenis": "Pokok", "uraian": "…", "satuan": "Unit", "qty": 2, "tarif": 250000, "jumlah": 500000}]}
```

`status`: `Diterima` (belum masuk rekap), `Masuk Rekap`, `Dibayar`, `Dibatalkan`.

**Rekap**

```json
{"name": "RKP-2026-00001", "tanggal": "2027-01-09", "total": 500000, "dana_diterima": 0, "dibayar": 0,
 "status_dana": "Draf", "status_bayar": "Belum Dibayar", "diajukan_oleh": null, "diajukan_pada": null,
 "sisa_dana": 500000, "dana_dipegang": 0, "sisa_bayar": 500000,
 "slip": [{"name": "SLP-2026-00001", "tukang": "TKG-0001", "tukang_nama": "…", "total": 500000, "dibayar": 0, "sisa": 500000,
           "status_bayar": "Belum Dibayar",
           "baris": [{"penerimaan": "TRM-…", "pesanan": "PSN-…", "sales_order": null, "model": "…", "jenis": "Pokok", "uraian": "…",
                      "satuan": "Unit", "qty": 2, "tarif": 250000, "jumlah": 500000}],
           "pembayaran": [{"name": "MUT-…", "jumlah": 0, "pada": "…", "oleh": "…", "penerima": "…", "metode": "…", "referensi": "", "catatan": ""}]}],
 "dana": [{"name": "MUT-…", "jumlah": 0, "pada": "…", "oleh": "…", "penerima": "…", "metode": "…", "referensi": "", "catatan": ""}]}
```

- `status_dana`: `Draf`, `Diajukan`, `Diterima Sebagian`, `Diterima`, `Dibatalkan`.
- `status_bayar`: `Belum Dibayar`, `Sebagian`, `Lunas`, `Dibatalkan`.
- `sisa_dana` = belum diserahkan Accounting. `dana_dipegang` = dana diterima dikurangi pembayaran aktual.

## GET

| Fungsi | Parameter | Hasil |
| --- | --- | --- |
| `get_csrf_token` | – | Token CSRF sesi. Terbuka untuk tamu |
| `get_boot` | – | `{user, full_name, company, roles, tukang, pilihan, pengaturan, hari_pembayaran, hari_ini, tanggal_rekap, tanggal_rekap_terakhir, sabtu, csrf_token}`. `tukang` = nama profil sendiri atau `null`. `tanggal_rekap` = hari pembayaran terdekat, mulai hari ini. `tanggal_rekap_terakhir` = hari pembayaran terakhir yang sudah tiba, termasuk hari ini, sehingga tidak pernah di masa depan. `sabtu` = nama lama untuk nilai yang sama |
| `list_manajer` | – | `[{user, full_name}]`, hanya pengguna aktif pemegang role |
| `list_tukang` | `include_inactive=0` | `[{name, nama, user, aktif, bisa_sofa, bisa_dipan, catatan, tugas_aktif, beban: [{satuan, sisa, kapasitas}]}]`. `kapasitas: null` = belum diatur. Jangan jumlahkan antar-satuan |
| `list_board` | `search, jenis, kategori, tukang, pic, selesai_limit=50` | `[Kartu]` tanpa `Dibatalkan`; kartu selesai dibatasi `selesai_limit` terbaru |
| `get_order` | `pesanan` | Kartu + `laporan: [Laporan]`, `penerimaan: [Penerimaan]`, `riwayat: [{aksi, detail, oleh, pada}]` |
| `my_tasks` | `include_done=0` | `[Kartu]` versi tukang, masing-masing ditambah `laporan` milik sendiri |
| `my_earnings` | – | `{belum_direkap: [Penerimaan], total_belum_direkap, slip: [Slip + tanggal]}` |
| `list_reports` | `status="Menunggu"` (`""` = semua, 100 terbaru) | `[Laporan + model, kategori]` |
| `preview_recap` | `tanggal` (harus hari pembayaran; default `tanggal_rekap`) | `{tanggal, total, tukang: [{tukang, tukang_nama, total, baris}], tarif_kosong: [Penerimaan]}` |
| `list_recaps` | `limit_start=0, limit_page_length=20` | `[Rekap]` tanpa `slip` dan `dana` |
| `get_recap` | `rekap` | Rekap lengkap |
| `get_photo` | `doctype` (`laporan`/`pesanan`), `name` | Gambar. Pakai `foto_url` langsung sebagai `src` |

### Sumber data ERPNext

Ketiga GET ini ada di `/api/method/inkasakti_theme.pesanan.sources.<fungsi>` dan hanya untuk manajer. `search` mencocokkan sebagian teks, tanpa membedakan huruf besar dan kecil.

| Fungsi | Parameter | Hasil |
| --- | --- | --- |
| `custom_lines` | `search="", include_linked=0` | Baris sofa/dipan dari Sales Order Custom yang masih berjalan: `[{sales_order, sales_order_item, item_code, model, category, fabric, color, specification, qty, due_date, customer, customer_name, perjanjian_tertulis, has_card, card_name, total, dp_paid, customer_balance, status_bayar, dp_entries: [{name, amount}], siap_kirim, delivery_status, delivery_url, linked_invoices, fabric_item_code, fabric_stock: {actual_qty, stock_uom, warehouse}}]`. `include_linked=1` menyertakan baris yang sudah punya kartu |
| `materials` | `search=""` | Stok kain dan kulit: `[{item_code, item_name, bahan_code, bahan_name, color, warehouse, actual_qty, stock_uom, by_warehouse: {gudang: qty}}]` |
| `ready_stock_models` | `search=""` | Model sofa/dipan ready stock: `[{item_code, item_name, category, item_group, stock_uom, image, warehouse, actual_qty, by_warehouse: {gudang: qty}}]` |

`actual_qty` mengikuti `gudang_bahan` atau `gudang_barang_jadi`. Bila gudang belum diatur, isinya jumlah semua gudang.

## POST (semua ditambah `client_key`)

| Fungsi | Parameter | Hasil |
| --- | --- | --- |
| `create_order` | lihat di bawah | Detail kartu |
| `delegate_order` | `pesanan, pic, alasan=""` | Detail kartu |
| `set_material` | `pesanan, bahan_status, catatan=""` | Detail kartu |
| `assign_order` | `pesanan, tukang, qty, tarif=0, ekstra=[{uraian, satuan, qty, tarif}], izinkan_lebih=0` | Detail kartu |
| `withdraw_assignment` | `pesanan, penugasan, alasan` | Detail kartu |
| `set_rates` | `pesanan, tarif=[{baris, tarif}]` | Detail kartu |
| `cancel_order` | `pesanan, alasan` | Detail kartu |
| `save_tukang` | `nama, user, aktif=1, bisa_sofa=0, bisa_dipan=0, kapasitas=[{satuan, kapasitas}], catatan="", name=null` | Baris `list_tukang` |
| `set_stage` | `pesanan, penugasan, tahap` | Kartu tukang |
| `report_issue` | `pesanan, penugasan, kendala_jenis, kendala` | Kartu tukang |
| `resolve_issue` | `pesanan, penugasan, catatan=""` | Detail kartu, atau kartu tukang bila dipanggil tukang |
| `report_result` | `pesanan, penugasan, hasil=[{baris, qty}], catatan="", foto_data_url=null` | Kartu tukang |
| `accept_result` | `laporan, hasil=null, catatan=""` | Detail kartu. `hasil=null` = terima semua sisa laporan |
| `return_report` | `laporan, alasan` | Detail kartu. Mengembalikan sisa yang belum diterima |
| `cancel_receipt` | `penerimaan, alasan` | Detail kartu. Hanya sebelum masuk rekap; jumlah kembali menunggu ACC |
| `create_recap` | `tanggal` (harus hari pembayaran, tidak di masa depan) | Rekap lengkap + `tarif_kosong: [Penerimaan]` yang tertinggal |
| `cancel_recap` | `rekap, alasan` | Rekap. Hanya sebelum ada dana; hasil kembali belum direkap |
| `request_funds` | `rekap` | Rekap |
| `record_funds` | `rekap, jumlah, penerima=null, metode="", referensi="", catatan=""` | Rekap. Oleh Accounting; boleh bertahap. `metode` boleh kosong; bila diisi harus ada di `metode_bayar` |
| `pay_tukang` | `slip, jumlah, metode="", penerima="", referensi="", catatan=""` | Rekap. Oleh manajer; boleh bertahap. `metode` harus ada di `metode_bayar`; kosong = metode pertama |
| `update_settings` | field Pengaturan yang ingin diubah | Pengaturan terbaru |

### `create_order`

- **Custom:** `{jenis: "Custom", sales_order, sales_order_item, satuan, qty, pic?, foto_data_url?}`. Model, kain, spesifikasi, tenggat, dan pelanggan dibaca dari Sales Order oleh `sources.production_line`. Satu baris pesanan hanya dapat menjadi satu kartu aktif. Untuk satuan selain `Dudukan`, `qty` harus sama dengan jumlah di pesanan.
- **Ready Stock:** `{jenis: "Ready Stock", kategori, model, satuan, qty, tanggal_target?, item_code?, kain?, warna?, spesifikasi?, pic?, foto_data_url?}`. Jangan kirim pelanggan atau Sales Order.
- `pic` kosong berarti pembuat kartu. Administrator dan tester tanpa role `Manajer Pesanan` harus memilih `pic`.

### `update_settings`

- Oleh manajer. Field yang tidak dikirim tidak berubah. Daftar boleh berupa array, teks JSON, atau teks yang dipisah baris atau koma. Daftar kosong kembali ke bawaan. `daftar_tahap_kerja` minimal dua butir.
- `jam_tutup_rekap` menerima `17:00`, `17.00`, atau `17:00 WIT`. `""` mengosongkan.
- `penerima_hasil`, `peran_*`, dan `pengguna_tester_aplikasi` ditolak (403), di sini maupun untuk manajer di Desk. Hanya System Manager yang dapat mengubahnya, supaya manajer tidak dapat memberi dirinya hak ACC.
- Perubahan berlaku untuk tindakan berikutnya. Rekap, tarif, dan metode yang sudah tercatat tidak berubah.

### Aturan yang perlu ditampilkan UI

- Kartu baru dapat ditugaskan setelah `bahan_status` = `Siap`. Kartu Custom juga ditolak bila Sales Order-nya sudah dibatalkan atau ditutup.
- Sales Order Custom tidak dapat dibatalkan selama masih punya kartu yang belum `Dibatalkan`.
- Bila `wajib_foto_referensi` atau `wajib_foto_hasil` aktif, `create_order` atau `report_result` tanpa `foto_data_url` ditolak.
- Sofa, selama `satu_tukang_per_sofa` aktif: satu tukang memegang seluruh `qty`. Semua kartu sofa dari Sales Order yang sama memakai tukang yang sama. Tugas sofa hanya dapat ditarik sebelum mulai. Bila aturan ini dimatikan, sofa mengikuti aturan dipan. Dipan dapat dibagi; menarik tugas dipan melepas sisa yang belum diterima.
- Bila kapasitas tukang terlampaui, server menolak. Minta konfirmasi, lalu kirim `izinkan_lebih=1` dengan `client_key` baru.
- Penerimaan dengan tarif kosong tidak masuk rekap. Lengkapi lewat `set_rates`. Tarif baru hanya mengisi penerimaan yang masih kosong; penerimaan lain menyimpan tarif saat diterima.
- Modul ini tidak membuat Payment Entry, Journal Entry, atau mutasi stok. Accounting mengisi nomor bukti di `referensi`.

## Untuk modul Python lain (bukan endpoint)

```python
from inkasakti_theme.pesanan.settings import is_manajer, require_manajer
from inkasakti_theme.pesanan.kesiapan import delivery_ready
```

- `is_manajer(user=None) -> bool` dan `require_manajer() -> None` (melempar `frappe.PermissionError`). Berlaku untuk role manajer di pengaturan, tester, dan `Administrator`. `sources.py` memakai ini.
- `delivery_ready(sales_order, for_update=False) -> bool | None`:
  - `None`: tidak ada kartu produksi aktif untuk pesanan ini (alur lama/manual). Jangan dihalangi.
  - `False`: ada kartu, dan masih ada baris sofa/dipan yang belum punya kartu atau belum diterima penuh. Jumlah pesanan yang dinaikkan melebihi `qty` kartu juga menghasilkan `False`, kecuali kartu bersatuan `Dudukan`.
  - `True`: semua baris sofa/dipan diterima penuh.
  - Kirim `for_update=True` bila pemanggil sudah mengunci baris Sales Order. Urutan kunci: **Sales Order dahulu, lalu kartu**.
- Modul Pesanan memperbarui `Sales Order.custom_ik_siap_kirim` sendiri, di bawah kunci Sales Order, saat kartu dibuat/dibatalkan dan saat hasil diterima/dibatalkan. `False` menulis `0`. `True` menulis `1` hanya bila seluruh baris pesanan adalah sofa/dipan. Pesanan campuran (misalnya sofa + kasur atau Tambahan) tetap ditandai manual lewat `set_custom_ready`, karena baris lain tidak diperiksa di sini.
- Gerbang pengiriman (`delivery/api.py`) memakai pemeriksaan ini. Selama hasilnya `False`, Sales Order dan setiap Sales Invoice yang menautnya tidak dapat masuk ekspedisi, dan `set_custom_ready` menolak `ready=1`. Bila `None`, alur manual tidak berubah. Ekspedisi yang sudah dibuat tidak diperiksa ulang saat penerimaan dibatalkan sesudahnya.
