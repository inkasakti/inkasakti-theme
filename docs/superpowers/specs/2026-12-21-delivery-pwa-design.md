# Rancangan: PWA Pengiriman & Dispatch Inkasakti (`/delivery`)

Tanggal: 21 Desember 2026. Status: disetujui pengguna 21 Desember 2026. Sumber: dua lampiran proses lapangan (catatan alur pengiriman dan lembar cetak `EKSPEDISI`), PRD ERP Inkasakti, pemeriksaan ERP aktif lewat MCP (`erp.inkasakti.co.id`), review teknis Codex & Claude Code, serta kode repo `inkasakti-theme` dan `terminal/posapp`.

Tanda **[KEPUTUSAN]** = diputuskan pengguna. **[CALL SAYA]** = usulan pembangun yang belum dikonfirmasi; mohon diperiksa saat meninjau dokumen ini.

## 1. Maksud dan alasan

Tim pengiriman PT Inkasakti (Divisi Distribusi: Kepala Pengiriman, Sopir, dan Helper) saat ini menjalankan pengiriman memakai lembar kertas **EKSPEDISI** dan koordinasi WhatsApp/catatan manual.

Aplikasi ini mendigitalkan seluruh siklus pengiriman menjadi PWA mandiri di `/delivery` (pola `/posapp`) dengan design system `inkasakti-theme`, sekaligus menjembatani dua sumber nota ERP (ready stock dan pesanan custom), verifikasi foto pengiriman, pelunasan di tempat secara aman (2-tahap lewat kasir), kontak langsung WhatsApp pelanggan, serta pengelolaan armada (`Driver` & `Vehicle`) lengkap dengan **Barcode BBM Subsidi** per kendaraan.

Hasil akhir yang dianggap berhasil:
- Kepala Pengiriman menyusun surat ekspedisi harian, menugaskan Sopir, Helper, dan Kendaraan, lalu mengesahkan keberangkatan (**Mengetahui**) langsung dari PWA.
- Sopir/Helper menjalankan checklist barang vs nota, menghubungi pelanggan langsung ke WhatsApp, mengambil foto verifikasi pengiriman + nama penerima, mencatat pelunasan lapangan (Cash/Transfer), dan menampilkan **Barcode BBM** mobil kapan saja di SPBU—tetap bekerja meski sinyal di lokasi antar sedang putus.
- Kasir/Sales memverifikasi bukti transfer dan menerima setoran tunai sopir di halaman Piutang `/posapp`, lalu sistem membuat `Payment Entry` resmi tanpa memberi akses akuntansi/shift kasir ke sopir.

## 2. Tujuan, bukan-tujuan, dan anti-tujuan

### Tujuan
- Satu lembar ekspedisi digital menampung banyak nota dari dua sumber: `Sales Invoice` POS bertanda `Dikirim` (ready stock) dan `Sales Order` custom yang siap kirim.
- Alur kerja lapangan mengikuti SOP aktual: pra-berangkat (cek nota vs barang, angkat & ikat, pengesahan Mengetahui, keluar pabrik) → di lokasi (klik WA/telepon pelanggan, cocokkan alamat, turunkan barang, foto verifikasi pengiriman + catat penerima) → pelunasan lapangan (Cash / unggah foto bukti transfer) → pulang ke pabrik.
- Manajemen `Driver` dan `Vehicle` standar ERPNext langsung dari PWA, termasuk penyimpanan dan tampilan layar penuh **Barcode BBM** per `Vehicle` (tersedia meski sinyal lemah/offline).
- Verifikasi pelunasan 2-tahap di tab baru **"Setoran Delivery"** pada `/posapp/receivables`, memakai ulang mesin pembayaran `inkasakti_theme/pos_payment/settle.py` dan `inkasakti_theme/custom_order/orders.py`.
- Hak akses sepenuhnya berbasis **Role** lewat Single DocType pengaturan (bukan mengunci ID pengguna tertentu seperti `umar@inkasakti.co.id`).
- Antrean offline lokal (IndexedDB + Workbox) untuk checklist, foto pengiriman, dan catatan pelunasan lapangan agar tetap jalan saat sinyal hilang di lokasi antar.
- Tampilan 100% mengikuti design system `inkasakti-theme` (`tokens.css`, Archivo, kuning `#FFBA01` dengan teks hitam `#040001`, night `#16150F`, canvas `#F4F4F2`, dark mode).

### Bukan-tujuan (versi 1)
- Pelacakan GPS kendaraan real-time dan optimasi rute otomatis (Google Maps Directions API).
- Pembuatan `Delivery Note` otomatis (ready stock POS sudah `update_stock=1` di `Sales Invoice`; item custom non-stock sesuai spec `2026-12-17-produk-custom-design.md`).
- Perhitungan ongkos kirim, uang jalan/insentif sopir, atau pencatatan klaim biaya BBM ke Accounting/Payroll.
- Retur barang parsial di lokasi antar (jika pelanggan menolak barang, sopir menandai `Gagal Kirim` dengan alasan & foto; retur diproses di POS/ERP).
- Integrasi WhatsApp Business API / bot otomatis berbayar (cukup tautan langsung `https://wa.me/...`).

### Anti-tujuan (dianggap gagal walau jalan)
- Menyamakan dokumen transaksi hulu ready stock (`Sales Invoice`) dengan pesanan custom (`Sales Order`), atau mengakui DP custom sebagai omset sebelum waktunya.
- Sopir langsung men-submit `Payment Entry` ke Buku Besar tanpa verifikasi mutasi rekening / serah-terima tunai oleh kasir.
- Hardcode user ID/nama individu untuk wewenang `Mengetahui` atau verifikator.
- Menduplikasi master `Driver` atau `Vehicle` di luar DocType standar ERPNext.
- Menulis kode warna mentah (`#...` / `rgb(...)`) di luar `tokens.css` atau membuat `tests/test_tokens.py` / `tests/test_contrast.py` gagal.

## 3. Batasan yang ditemukan di repo dan ERP aktif

- **Inti Frappe/ERPNext tidak diubah:** seluruh kustomisasi berada di repo `inkasakti-theme` (backend `inkasakti_theme/delivery/`, frontend `delivery_app/`, dan tambahan tab di `terminal/posapp/`).
- **Dua sumber nota aktif:**
  - Ready stock: `Sales Invoice` (`docstatus=1`, `is_pos=1`, `is_return=0`, `custom_ik_pos_fulfillment="Dikirim"`, `update_stock=1`), sisa tagihan di `outstanding_amount`.
  - Custom: `Sales Order` (`docstatus=1`, `custom_ik_jenis_pesanan="Custom"`), sisa bayar dihitung lewat `orders.dp_balance(so)` (total minus `advance_paid`).
- **Pelunasan POS & Custom:** `pos_payment/settle.py` dan `custom_order/orders.py` mewajibkan shift kasir aktif (`EP Opening Entry`) dan `custom_kasir_bertugas`. Karena itu, sopir tidak memanggil `settle` langsung; kasir yang memanggilnya saat verifikasi di `/posapp`.
- **Skema `Delivery Trip` bawaan ERPNext v16:** `Delivery Stop` hanya menautkan `Delivery Note` (`read_only`), tidak punya `Helper`, foto verifikasi, checklist barang, pengesahan `Mengetahui`, maupun pencatatan pelunasan lapangan. Sementara `Driver` dan `Vehicle` standar ERPNext sudah tersedia dan masih kosong (`0` record); `Vehicle` mewajibkan `license_plate`, `make`, `model`, `last_odometer`, `fuel_type`, dan `uom`.
- **Master karyawan Distribusi:** di ERP aktif terdapat `Umar Sabon` (`umar@inkasakti.co.id`, Kepala Pengiriman), `Hendra Canggang` (`hendra@inkasakti.co.id`, Helper), `Ridlan Ilihelu` (`ridlan@inkasakti.co.id`, Helper), serta `Laurensius Paron Masan` (`laurensius@inkasakti.co.id`) — semuanya sudah memiliki akun User ERPNext aktif. Untuk fleksibilitas bila suatu saat ada sopir eksternal tanpa akun User, sistem tetap mendukung eksekusi oleh Helper ber-User atau Kepala Pengiriman.
- **Data historis POS:** transaksi operasional nyata baru dimulai Januari 2027 (saat ini hanya 4 invoice uji `TEST POS JANGAN DIPAKAI` Desember 2026); pengaturan menyediakan filter tanggal mulai antrean agar invoice lama/uji tidak memenuhi antrean kirim.
- **Tes token CSS (`tests/test_tokens.py`):** memindai semua `.css` dan `.js` di `inkasakti_theme/public/` kecuali `public/vendor/`. Bundle hasil kompilasi Vite di `inkasakti_theme/public/delivery/` harus dikecualikan dari scan bundle (seperti `public/vendor/`), sementara kode sumber di `delivery_app/src/` dipindai oleh tes token agar tetap bebas warna mentah.
- **Deploy & cache:** `inkasakti_theme/__init__.py` menyimpan `__version__` sebagai kunci cache aset; Service Worker untuk `/delivery/` disajikan via method Python whitelist dengan header `Service-Worker-Allowed: /delivery/` (pola sama dengan `terminal/easy_pos/api/pwa.py`).

## 4. Pendekatan yang dipertimbangkan

- **Pendekatan A — PWA Mandiri `/delivery` pola `/hrms` (Vue ESM tanpa build server):** ringan, tanpa `yarn build`, tetapi online-first dan butuh kerja manual untuk antrean offline penuh (foto + form saat sinyal putus). Tidak dipilih.
- **Pendekatan B — PWA React + Vite Mandiri `/delivery` pola `/posapp` (dipilih):** React 19 + Vite + `vite-plugin-pwa` (Workbox) + Dexie (IndexedDB), sumber di `delivery_app/`, hasil build di `inkasakti_theme/public/delivery/`, disajikan di `/delivery` lewat `inkasakti_theme/www/delivery.html` + `delivery.py`, memakai `tokens.css` yang sama. Siap untuk antrean offline penuh di lapangan (foto pengiriman, bukti bayar, checklist) dan cache lokal gambar Barcode BBM. Trade-off: butuh langkah `yarn build` saat deploy di server (disediakan skrip pemasang/build seperti `integrations/easypos/install.py`).
- **Pendekatan C — Halaman tambahan di dalam `/posapp` (`/posapp/delivery`):** gugur karena mencampur peran sopir/helper dengan terminal kasir (`easy_pos`, shift kasir) dan membebani HP sopir dengan seluruh bundle kasir.

**[KEPUTUSAN]** Pengguna memilih **Pendekatan B**, dengan manajemen `Driver` & `Vehicle` (+ Barcode BBM) langsung dari PWA, `Inkasakti Ekspedisi` sebagai dokumen trip, hak akses berbasis Role, verifikasi pelunasan 2-tahap di tab baru Piutang `/posapp`, penggunaan **Codex dan Claude Code sebagai sub-agen**, alur faktur custom setelah terkirim & lunas (Opsi 1), serta penerapan biaya metode bayar `Inkasakti POS Settings` pada pelunasan lapangan (Opsi 1).

## 5. Rancangan data (ERPNext & `inkasakti_theme`)

### 5.1 Custom Field pada DocType standar

| DocType | Fieldname | Tipe | Peran |
|---|---|---|---|
| `Vehicle` | `custom_ik_bbm_barcode` | `Attach Image` | Foto/gambar QR Barcode BBM Subsidi (MyPertamina), file privat |
| `Vehicle` | `custom_ik_bbm_catatan` | `Data` | Keterangan tambahan opsional (mis. jenis subsidi / catatan kartu) |
| `Sales Order` | `custom_ik_siap_kirim` | `Check` (`default=0`, `no_copy=1`) | **[CALL SAYA]** Penanda barang custom selesai produksi & siap masuk antrean ekspedisi |
| `Payment Entry` | `custom_ik_ekspedisi_stop` | `Data` (`read_only=1`, `no_copy=1`) | Tautan balik ke baris `Inkasakti Ekspedisi Stop` yang diverifikasi (anti verifikasi ganda) |

### 5.2 DocType baru di modul `Inkasakti Theme`

1. **`Inkasakti Delivery Role`** (child table `istable=1`, pola `Inkasakti HR Role`):
   - `role` (`Link Role`, reqd, `in_list_view=1`).

2. **`Inkasakti Delivery Settings`** (Single `issingle=1`, pola `Inkasakti HR Settings`):
   - `peran_kepala_pengiriman` (`Table MultiSelect` → `Inkasakti Delivery Role`): pembuat ekspedisi, pengelola armada/tim, dan pemberi persetujuan **Mengetahui**. Default: `Kepala Pengiriman`, `System Manager`.
   - `peran_tim_pengiriman` (`Table MultiSelect` → `Inkasakti Delivery Role`): sopir/helper di lapangan. Default: `Tim Pengiriman`, `Kepala Pengiriman`, `System Manager`.
   - `peran_verifikator_bayar` (`Table MultiSelect` → `Inkasakti Delivery Role`): verifikasi bukti transfer & terima setoran tunai di `/posapp`. Default: `Kasir POS`, `Sales Manager`, `System Manager`.
   - `wajib_mengetahui` (`Check`, default `1`): **[CALL SAYA]** ekspedisi harus disetujui Role Kepala Pengiriman sebelum status berpindah ke `Dalam Perjalanan`.
   - `wajib_foto_kirim` (`Check`, default `1`): wajib melampirkan foto verifikasi sebelum stop ditandai `Terkirim`.
   - `default_fuel_uom` (`Link UOM`, default `Litre` bila ada, fallback `Liter`/`Pcs`): dipakai otomatis saat membuat `Vehicle` dari PWA.
   - `tanggal_mulai_antrean` (`Date`, opsional, default tanggal instalasi/go-live): **[CALL SAYA]** invoice/SO sebelum tanggal ini tidak masuk antrean kirim agar data uji/historis tidak menumpuk di backlog awal.
   - `template_pesan_wa` (`Small Text`): **[CALL SAYA]** template pesan WhatsApp bawaan (placeholder `{customer}`, `{nota}`, `{alamat}`, `{sisa}`).

   *Install hook* membuat Role `Kepala Pengiriman` dan `Tim Pengiriman` secara idempoten (jika belum ada) dan mengisi default `Inkasakti Delivery Settings` tanpa menimpa perubahan admin.

3. **`Inkasakti Ekspedisi`** (non-submittable, state machine terkontrol di server; dipilih non-submittable karena data lapangan—checklist, foto, penerima, dan pelunasan—diisi bertahap per stop sepanjang perjalanan):
   - `naming_series` (`EKS-.YYYY.-.####`), `tanggal` (`Date`, reqd, default hari ini), `company` (`Link Company`, reqd).
   - `status` (`Select`): `Draft` → `Siap Berangkat` → `Dalam Perjalanan` → `Selesai` | `Dibatalkan`.
   - `driver` (`Link Driver`, reqd), `driver_nama` (`Data`, read_only), `driver_user` (`Link User`, read_only, di-fetch dari `Driver.user` atau `Employee.user_id` untuk filter "Trip Saya").
   - `helper` (`Link Employee`, opsional), `helper_nama` (`Data`, read_only), `helper_user` (`Link User`, read_only).
   - `vehicle` (`Link Vehicle`, reqd), `plat_nomor` (`Data`, read_only).
   - Pengesahan **Mengetahui**: `mengetahui_user` (`Link User`, read_only), `mengetahui_nama` (`Data`, read_only), `mengetahui_pada` (`Datetime`, read_only).
   - Waktu trip: `waktu_berangkat` (`Datetime`, read_only), `waktu_pulang` (`Datetime`, read_only).
   - `catatan` (`Small Text`), `stops` (`Table` → `Inkasakti Ekspedisi Stop`, reqd).
   - Aturan integritas: satu nota (`reference_doctype`, `reference_name`) tidak boleh masuk dua ekspedisi aktif (`Draft`/`Siap Berangkat`/`Dalam Perjalanan`) secara bersamaan, maupun dibuatkan ekspedisi baru jika sudah pernah `Terkirim`. Jika sebuah stop sebelumnya `Gagal Kirim`, nota tersebut kembali muncul di antrean untuk dijadwalkan ulang.
   - **[CALL SAYA]** Kepemilikan trip tanpa User lengkap: minimal salah satu dari `driver_user` atau `helper_user` harus terisi agar trip bisa diakses di lapangan; bila keduanya tanpa akun User (mis. armada luar), hanya Role `peran_kepala_pengiriman` yang dapat mengeksekusi/mencatat trip tersebut.
   - **[CALL SAYA]** Pengaman pembatalan custom order: `inkasakti_theme/custom_order/orders.py` (`cancel_custom_order`) diperluas agar menolak pembatalan/refund `Sales Order` custom yang sedang berada di ekspedisi aktif atau sudah pernah berstatus `Terkirim` (karena custom tidak membuat `Delivery Note` sehingga `per_delivered` tetap `0`).

4. **`Inkasakti Ekspedisi Stop`** (child table `istable=1`, satu baris = satu Nomor Nota di lembar **EKSPEDISI**):
   - Identitas & snapshot nota (disimpan agar tampil saat offline): `urutan` (`Int`), `reference_doctype` (`Select`: `Sales Invoice` / `Sales Order`), `reference_name` (`Dynamic Link`), `customer` (`Link Customer`), `customer_name` (`Data`), `no_hp` (`Data`), `alamat` (`Small Text`), `ringkasan_barang` (`Small Text`, JSON/ringkasan item & qty).
   - Ringkasan keuangan saat ekspedisi dibuat (di-refresh saat load online): `total_nota` (`Currency`), `dp_terbayar` (`Currency`), `sisa_tagihan` (`Currency`), `status_bayar_awal` (`Select`: `Lunas` / `DP` / `Belum Lunas`).
   - Checklist pra-berangkat: `barang_cocok` (`Check` — nota vs barang cocok), `barang_dimuat` (`Check` — diangkat & diikat).
   - Verifikasi kirim: `status_kirim` (`Select`: `Menunggu` / `Diantar` / `Terkirim` / `Gagal Kirim`), `waktu_terkirim` (`Datetime`), `nama_penerima` (`Data`), `catatan_kirim` (`Small Text`), `foto_pengiriman` (`Attach Image`).
   - Pelunasan lapangan (2-tahap):
     - `metode_bayar_lapangan` (`Select`: `` / `Cash` / `Transfer` / `Tidak Ada`)
     - `mode_of_payment` (`Link Mode of Payment`, opsional)
     - `nominal_lapangan` (`Currency` — pokok pelunasan yang dialokasikan ke utang/sisa, `<= sisa_tagihan`)
     - `biaya_metode` (`Currency`, read_only — biaya metode bayar sesuai `Inkasakti POS Settings`, mis. QRIS 1%, sehingga total yang dibayar pelanggan = `nominal_lapangan + biaya_metode`)
     - `foto_bukti_bayar` (`Attach Image`)
     - `status_verifikasi_bayar` (`Select`: `Tidak Perlu` / `Belum Ditagih` / `Tunai di Sopir` / `Menunggu Verifikasi` / `Perlu Tinjau` / `Terverifikasi` / `Ditolak`)
     - `catatan_verifikasi` (`Small Text`), `diverifikasi_oleh` (`Link User`, read_only), `diverifikasi_pada` (`Datetime`, read_only), `payment_entry` (`Link Payment Entry`, read_only)
     - `synced_client_keys` (`Small Text`, read_only): **[CALL SAYA]** daftar JSON berisi `client_key` per aksi yang sudah diproses pada stop ini (menggantikan satu field tunggal agar dua aksi berbeda—mis. `deliver_stop` lalu `record_field_payment`—sama-sama idempoten tanpa saling menimpa).

## 6. Alur kerja & aturan bisnis (server)

### 6.1 Antrean nota siap kirim
- **Ready Stock & Custom yang sudah difaktur:** `Sales Invoice` (`docstatus=1`, `is_return=0`, `posting_date >= tanggal_mulai_antrean` bila diisi) yang memenuhi salah satu kriteria: (a) invoice POS ready stock dengan `is_pos=1` dan `custom_ik_pos_fulfillment="Dikirim"`, atau (b) invoice hasil konversi dari `Sales Order` custom yang sudah terlanjur terbit sebelum pengiriman — selama belum pernah `Terkirim` dan tidak sedang berada di ekspedisi aktif.
- **Custom (belum difaktur — [KEPUTUSAN]):** `Sales Order` (`docstatus=1`, `custom_ik_jenis_pesanan="Custom"`, `per_billed == 0`, `status` bukan `Closed`/`Completed`/`Cancelled`, `custom_ik_siap_kirim=1`, `transaction_date >= tanggal_mulai_antrean` bila diisi) yang belum `Terkirim` dan tidak sedang berada di ekspedisi aktif. Pelunasan di lapangan masuk sebagai pelunasan DP di `Sales Order`, lalu `Sales Invoice` baru diterbitkan setelah barang terkirim dan lunas. Jika sebelum berangkat admin sudah menerbitkan `Sales Invoice` (`per_billed > 0`), `Sales Order` tersebut otomatis keluar dari antrean custom agar antrean dan pelunasan mengikuti `Sales Invoice`-nya tanpa duplikasi.
- **[CALL SAYA]** Kepala Pengiriman/Admin dapat mencentang `Siap Kirim` untuk `Sales Order` custom langsung dari tab Antrean di `/delivery` (atau dari form `Sales Order` di Desk).
- **[CALL SAYA]** Alamat & telepon custom order: karena pembuatan `Sales Order` custom tidak memvalidasi alamat kirim/HP seperti checkout POS (`pos_delivery.py`), saat menambahkan `Sales Order` ke ekspedisi, sistem mengambil alamat kirim/utama pelanggan dan `Customer.mobile_no` (atau Contact). Jika kosong atau pelanggan punya beberapa alamat, Kepala Pengiriman memilih/melengkapi alamat & nomor HP langsung di form buat ekspedisi sebelum berangkat; `Berangkat` ditolak bila masih ada stop tanpa alamat.

### 6.2 Siklus Ekspedisi (sesuai 2 lampiran)
1. **Buat Ekspedisi (`Draft`):** Kepala Pengiriman memilih satu atau beberapa nota dari antrean, memilih `Driver`, `Helper` (opsional), dan `Vehicle`, lalu mengatur urutan antar.
2. **Pra-berangkat:** Tim mencentang `barang_cocok` (nota vs fisik barang) dan `barang_dimuat` (angkat & ikat) per nota.
3. **Mengetahui (`Siap Berangkat`):** Pengguna ber-Role `peran_kepala_pengiriman` klik **Setujui (Mengetahui)** → server mencatat `mengetahui_user`, `mengetahui_nama`, `mengetahui_pada`.
4. **Keluar Pabrik (`Dalam Perjalanan`):** Sopir/Helper atau Kepala Pengiriman klik **Berangkat** → server memvalidasi seluruh stop sudah `barang_cocok=1` dan (bila `wajib_mengetahui=1`) sudah disetujui, lalu mencatat `waktu_berangkat`.
5. **Di lokasi pelanggan (per stop):**
   - **Kontak WhatsApp / Telepon:** tombol **Chat WA** membuka `https://wa.me/62...` (nomor dinormalisasi dari `08`/`+62`/`62`) dengan teks terisi otomatis; tombol **Telepon** membuka `tel:...`.
   - **Konfirmasi Terkirim:** sopir memilih `Terkirim` → isi `nama_penerima`, ambil **foto verifikasi pengiriman** (wajib jika `wajib_foto_kirim=1`; dikompres di klien maks. 1280px JPEG agar ringan), catatan opsional. Jika gagal (alamat kosong/pelanggan tidak ada), pilih `Gagal Kirim` + alasan wajib + foto opsional.
   - **Catat Pelunasan Lapangan (bila `sisa_tagihan > 0` — [KEPUTUSAN] mengikuti biaya `Inkasakti POS Settings` per metode pelunasan pengiriman saja):**
     - `nominal_lapangan` selalu berarti **pokok sisa tagihan** (`> 0`, `<= sisa_tagihan`). Biaya metode bayar dihitung **hanya berdasarkan `mode_of_payment` yang dipakai saat pelunasan pengiriman itu sendiri** dan **hanya atas porsi `nominal_lapangan`** (bukan mewarisi metode DP sebelumnya). Contoh: jika saat DP di kasir pembeli memakai **QRIS**, lalu saat pengiriman pembeli melunasi sisa memakai **Transfer** atau **Cash**, maka pelunasan pengiriman **tidak dikenakan biaya (`biaya_metode = 0`)**. Jika pelunasan pengiriman sendiri memakai metode berbiaya (mis. QRIS 1%, dengan total belanja nota melewati batas `minimal_total`), barulah aplikasi menampilkan rincian `pokok + biaya metode = total yang harus dibayar pelanggan`.
     - **Cash:** isi pokok nominal diterima → status menjadi `Tunai di Sopir`.
     - **Transfer / QRIS:** pilih `mode_of_payment` (mis. Transfer BCA/BRI/Mandiri/QRIS), isi pokok nominal, wajib unggah **foto bukti transfer/QRIS** (boleh kamera langsung atau pilih gambar dari galeri karena sering dikirim pelanggan lewat WA) → status menjadi `Menunggu Verifikasi`.
     - **Belum Bayar / Tempo:** bisa menandai terkirim dengan status `Belum Ditagih` + catatan, agar piutang tetap terlihat di `/posapp`.
6. **Pulang ke Pabrik (`Selesai`):** setelah semua stop berstatus `Terkirim` atau `Gagal Kirim`, sopir klik **Pulang / Selesai Trip** → mencatat `waktu_pulang`. Trip tetap menampilkan ringkasan uang tunai yang harus disetor ke kasir (`Tunai di Sopir`) hingga diverifikasi kasir. **[CALL SAYA]** Setelah `Selesai`, status kirim dan foto pengiriman terkunci, namun jika suatu stop berstatus `Ditolak` (atau `Belum Ditagih` pada stop terkirim), sopir atau Kepala Pengiriman tetap dapat mengunggah ulang bukti transfer / revisi catatan setoran tanpa membuka kembali seluruh trip.

### 6.3 Verifikasi pelunasan 2-tahap di `/posapp`
- Muncul sebagai tab ketiga **"Setoran Delivery"** di `terminal/posapp/src/pages/ReceivablesPage.jsx` (khusus pengguna ber-Role `peran_verifikator_bayar` dengan shift kasir terbuka saat mengeksekusi verifikasi).
- Menampilkan daftar stop berstatus `Tunai di Sopir` dan `Menunggu Verifikasi` lengkap dengan nama sopir, nomor ekspedisi, nomor nota, pelanggan, nominal lapangan, dan pratinjau foto bukti transfer.
- **Aksi Verifikasi & Lunaskan:** kasir memilih/mengonfirmasi `Mode of Payment`, nominal (default nominal lapangan; bisa disesuaikan bila ada kembalian tunai), dan `kasir_bertugas` → server mengunci baris stop (`for_update=True`), memeriksa `payment_entry` masih kosong, lalu:
  - **[CALL SAYA] Pemisahan wewenang (anti self-verification):** pengguna yang menekan **Verifikasi & Lunaskan** tidak boleh sama dengan `driver_user` maupun `helper_user` trip tersebut, kecuali pemegang Role `System Manager` (mengikuti prinsip persetujuan mandiri `Kasbon`).
  - **[CALL SAYA] Reuse & refactor terbatas:** mengekstrak helper bersama di `inkasakti_theme/pos_payment/settle.py` (menerima URL `File` privat yang sudah tersimpan selain data-URL) dan `inkasakti_theme/custom_order/orders.py` (melampirkan foto bukti transfer ke `Payment Entry` DP) tanpa mengubah kontrak publik atau memecahkan tes `tests/test_pos_payment_settle.py` dan `tests/test_custom_order_orders.py`.
  - Untuk `Sales Invoice`: membuat & submit `Payment Entry` memakai aturan biaya & bukti yang sama dengan `inkasakti_theme/pos_payment/settle.py` (memakai foto bukti yang sudah diunggah sopir bila transfer; biaya metode dihitung ulang di server dari `Inkasakti POS Settings` dan dicatat di baris `deductions` ke `akun_biaya` + `custom_ik_biaya`).
  - Untuk `Sales Order` custom (`per_billed == 0`): membuat & submit `Payment Entry` DP/pelunasan memakai logika `inkasakti_theme/custom_order/orders.py` (`_submit_dp` + melampirkan foto bukti transfer ke `Payment Entry`, serta menerapkan perhitungan biaya metode `Inkasakti POS Settings` lewat baris `deductions` ke `akun_biaya` + `custom_ik_biaya` yang sama bila metode berbiaya dipilih). `Sales Invoice` baru diterbitkan setelah barang terkirim dan lunas.
  - Menandai stop `Terverifikasi`, menyimpan `payment_entry`, `diverifikasi_oleh`, dan `diverifikasi_pada`.
- **[CALL SAYA] Pencegah pelunasan ganda antar-tab `/posapp`:** pada tab Piutang reguler (Invoice & Custom DP) di `ReceivablesPage.jsx`, nota yang memiliki stop berstatus `Tunai di Sopir`, `Menunggu Verifikasi`, atau `Perlu Tinjau` menampilkan badge peringatan dan tombol pelunasan reguler dikunci sementara sampai tab **Setoran Delivery** memverifikasi atau menolaknya.
- **[CALL SAYA] Pembatalan `Payment Entry` di ERP:** hook `Payment Entry` `on_cancel` memeriksa `custom_ik_ekspedisi_stop`; jika terisi, status verifikasi stop dikembalikan ke `Tunai di Sopir` (Cash) atau `Menunggu Verifikasi` (Transfer), menghapus tautan `payment_entry`, dan mencatat alasan pembatalan di `catatan_verifikasi`.
- **Aksi Tolak:** kasir wajib mengisi `catatan_verifikasi` (mis. "mutasi belum masuk" / "uang kurang Rp50.000") → status stop berubah ke `Ditolak` tanpa membuat `Payment Entry`, agar sopir/admin dapat mengirim ulang bukti/setoran.

### 6.4 Manajemen `Driver`, `Vehicle`, dan Barcode BBM dari PWA
- Hanya Role `peran_kepala_pengiriman` yang boleh menambah/mengedit `Driver` dan `Vehicle` dari PWA; seluruh Role `peran_tim_pengiriman` boleh melihat daftar kendaraan dan membuka **Barcode BBM**.
- **Tambah/Edit `Vehicle`:** input di PWA cukup `Plat Nomor` (`license_plate`), `Merk` (`make`), `Model` (`model`), `Jenis BBM` (`fuel_type`: Solar/Diesel, Pertalite/Petrol, dll.), foto/gambar **Barcode BBM** (`custom_ik_bbm_barcode`), dan `Catatan BBM` opsional. Server otomatis mengisi `company` aktif, `last_odometer=0` (bila baru), dan `uom=default_fuel_uom` agar valid di ERPNext tanpa form panjang.
- **Tambah/Edit `Driver`:** pilih dari `Employee` aktif (bisa dari divisi mana saja, mis. Lorens dari Produksi atau Hendra dari Distribusi) atau input nama + nomor HP; server membuat/memperbarui DocType `Driver` standar ERPNext lengkap dengan tautan `employee` dan `user` (diambil dari `Employee.user_id`).
- **Tampilan Barcode BBM:** tombol cepat di kartu Trip Aktif dan di tab Armada membuka modal **layar penuh berlatar putih** (`--ik-surface`), kontras maksimal, menampilkan gambar Barcode/QR BBM tanpa terpotong, plat nomor besar (`tabular-nums`), jenis BBM, dan catatan. Gambar disimpan di Cache Storage / Dexie saat trip dimuat agar tetap terbuka saat sinyal di SPBU hilang.

## 7. Antarmuka PWA `/delivery` (Design System Inkasakti)

Mengikuti [docs/design-system.md](../../design-system.md): latar `--ik-canvas` (`#F4F4F2`), kartu `--ik-surface` (`#FFFFFF`), navigasi/header aksen `--ik-night` (`#16150F`) dengan **pilar** kuning pada item aktif, aksi utama paling banyak satu per layar berlatar `--ik-yellow` (`#FFBA01`) dengan teks `--ik-black` (`#040001`), font **Archivo**, angka `tabular-nums`, *sentence case*, mendukung mode gelap (`data-theme="dark"`), dan layout mobile-first dengan navigasi bawah 4 tab.

```
┌─────────────────────────────────────────┐
│ Inkasakti Delivery    [Online] [BBM ▦]  │  ← header --ik-night + tombol cepat Barcode BBM
├─────────────────────────────────────────┤
│ Trip Aktif · EKS-2026-0014              │
│ Mobil: PA 1234 AB · Sopir: Lorens       │
│ Helper: Hendra · Mengetahui: Umar ✓     │
│ [Selesai 1/3]  [Tunai di Sopir: Rp1,9jt]│
├─────────────────────────────────────────┤
│ 1. Toko Jaya · SINV-0008        [Lunas] │
│    Jl. Raya Abepura · 2x Kasur JD 03    │
│    [✓ Cocok] [✓ Muat]                   │
│    [WA Pelanggan] [Telpon] [Foto Kirim] │
├─────────────────────────────────────────┤
│ 2. Ibu Maria · SO-0012   [Sisa 1.986rb] │
│    Jl. Hamadi · 1x Sofa Premium 221     │
│    [WA Pelanggan] [Konfirmasi & Bayar]  │
├─────────────────────────────────────────┤
│           [ Pulang ke Pabrik ]          │  ← aksi utama --ik-yellow / teks --ik-black
├─────────────────────────────────────────┤
│ [Trip]  [Antrean]  [Armada/BBM] [Akun]  │  ← bottom nav + pilar kuning aktif
└─────────────────────────────────────────┘
```

- Tab **Antrean** hanya tampil untuk Role `peran_kepala_pengiriman`.
- Di tab **Trip**, tersedia tombol **Cetak Lembar Ekspedisi** (format cetak bersih menyerupai formulir kertas `EKSPEDISI` dengan kolom Nomor Nota, DP, Sisa, Lunas, serta blok tanda tangan Mengetahui / Sopir / Helper).
- **Indikator Offline & Sync:** banner tipis di bawah header menampilkan jumlah aksi tertunda di IndexedDB (mis. `2 foto menunggu sinkron`) dan tombol **Sinkronkan Sekarang**; sinkronisasi otomatis jalan saat `online` event aktif.

## 8. Arsitektur kode, offline sync, dan deploy

### 8.1 Struktur folder
```
inkasakti-theme/
  delivery_app/                        ← PWA React 19 + Vite + Workbox + Dexie (pola terminal/posapp/)
    package.json
    vite.config.js                     ← build ke ../inkasakti_theme/public/delivery/, base /assets/inkasakti_theme/delivery/
    index.html                         ← memuat /assets/inkasakti_theme/css/tokens.css + manifest
    public/                            ← manifest.webmanifest, ikon PWA Inkasakti Delivery
    src/
      api/                             ← client Axios ke /api/method/inkasakti_theme.delivery.*
      db/                              ← Dexie IndexedDB: trips, vehicles (termasuk blob Barcode BBM), outboxQueue
      engine/                          ← offline sync runner dengan UUID client_key & kompresi foto JPEG
      pages/                           ← LoginPage, TripsPage, TripDetailPage, QueuePage, FleetPage, AccountPage
      components/                      ← BottomNav, StopCard, DeliveryPhotoModal, FieldPaymentModal, BbmBarcodeModal, PrintManifest
      styles/                          ← CSS berbasis var(--ik-*) saja, nol hex mentah
  inkasakti_theme/
    delivery/
      __init__.py
      install.py                       ← custom fields (Vehicle, SO, PE), Roles, default Settings
      settings.py                      ← baca Inkasakti Delivery Settings & cek Role (berbasis Role, bukan user ID)
      api.py                           ← endpoint whitelist: boot, queue, trips, checklist, approve, deliver, field_pay, fleet, driver
      settlement.py                    ← endpoint verifikasi & tolak setoran dari /posapp (jembatan ke settle.py & custom_order/orders.py)
      pwa.py                           ← serve sw.js dengan Service-Worker-Allowed: /delivery/
      wa.py                            ← normalisasi nomor HP Indonesia & format pesan WhatsApp
    www/
      delivery.html                    ← hasil copy dari public/delivery/index.html saat yarn build
      delivery.py                      ← context CSRF token + boot info (pola easy_pos/www/posapp.py)
    inkasakti_theme/doctype/
      inkasakti_delivery_role/
      inkasakti_delivery_settings/
      inkasakti_ekspedisi/
      inkasakti_ekspedisi_stop/
  terminal/posapp/src/
    pages/ReceivablesPage.jsx          ← tambah tab ketiga "Setoran Delivery"
    components/Receivables/DeliveryVerifyModal.jsx
    api/Receivables.js                 ← tambah endpoint list/verify/reject setoran delivery
  integrations/delivery/
    install.py                         ← skrip build & migrate di server Linux (pola integrations/easypos/install.py)
```

### 8.2 Offline queue, penanganan konflik & keamanan
- **API tidak di-cache oleh Service Worker** (`NetworkOnly` untuk `/api/`, sama seperti `terminal/posapp/vite.config.js`); data trip aktif dan blob gambar Barcode BBM disimpan eksplisit di **Dexie IndexedDB** per `user`.
- **[CALL SAYA] Batas aksi online vs offline:**
  - **Wajib online (dilakukan di pabrik/kantor):** buat ekspedisi, persetujuan **Mengetahui**, **Berangkat** (`depart_trip`), kelola `Driver`/`Vehicle`/Barcode BBM, dan verifikasi kasir. Ini mencegah truk berangkat sebelum disetujui atau sebelum checklist cocok di server.
  - **Boleh antre offline (di lapangan saat trip `Dalam Perjalanan`):** **Terkirim / Gagal Kirim + foto pengiriman**, **Catat Pelunasan Lapangan (Cash / Transfer + foto bukti)**, dan **Pulang (`complete_trip`)** yang diputar paling akhir setelah seluruh aksi stop tersinkron.
- **[CALL SAYA] Penanganan konflik replay (bukti foto & uang tunai tidak pernah dibuang diam-diam):**
  - Setiap mutasi lapangan membawa `client_key` (UUID) dan diperiksa terhadap `synced_client_keys` pada stop terkait.
  - Jika saat replay terjadi konflik bisnis (mis. nota sudah terlanjur dilunasi di POS, `nominal_lapangan` melebihi sisa terkini, trip dibatalkan, atau sopir dan helper mengirim pembaruan berbeda pada stop yang sama): server **tetap menyimpan file foto & catatan lapangan**, lalu menandai `status_verifikasi_bayar = "Perlu Tinjau"` dengan keterangan konflik pada `catatan_verifikasi` (tidak menjatuhkan aksi berikutnya di antrean dan tidak membuang bukti). Stop berstatus `Perlu Tinjau` otomatis muncul di tab **Setoran Delivery** `/posapp` agar kasir/admin menyelesaikannya secara sadar.
- **[CALL SAYA] Sesi kedaluwarsa & logout saat antrean offline masih berisi:** tombol Logout diblokir dengan peringatan selama `outboxQueue` belum kosong. Jika cookie sesi Frappe habis saat di lapangan, antrean Dexie **tidak dihapus**; aplikasi meminta login ulang dengan akun yang sama lalu melanjutkan sinkronisasi otomatis. Dexie hanya dibersihkan pada logout eksplisit saat antrean kosong atau perpindahan akun setelah konfirmasi.
- **Izin server-side:** sopir/helper tidak diberi izin baca/tulis mentah ke `Sales Invoice`, `Sales Order`, `Payment Entry`, `Vehicle`, atau `Driver` di Desk; semua endpoint di `inkasakti_theme/delivery/` memeriksa Role dari `Inkasakti Delivery Settings` serta kepemilikan trip (`driver_user` / `helper_user`), lalu mengeksekusi penyimpanan dengan validasi ketat (pola sama dengan `pos_payment/settle.py` dan `custom_order/orders.py`).
- **Routing:** `inkasakti_theme/hooks.py` mendaftarkan `website_route_rules = [{"from_route": "/delivery/<path:app_path>", "to_route": "delivery"}]`, menambah `Payment Entry.on_cancel` untuk menjaga sinkronisasi verifikasi, menambah `inkasakti_theme.delivery.install.run` ke `after_install` dan `after_migrate`, serta menambah pintasan `/delivery` di workspace `Inkasakti`.

## 9. Strategi implementasi multi-agen — Codex & Claude Code (setelah rancangan disetujui)

**[KEPUTUSAN]** Orkestrasi multi-agen memakai **Codex** (`providerInstanceId: "codex"`) dan **Claude Code** (`providerInstanceId: "claudeAgent"`) melalui `delegate_task` dengan `isolation: "worktree"` pada jalur paralel agar tiap agen bekerja terisolasi tanpa bentrok file:

1. **Tahap 0 — Fondasi & Kontrak (Codex, serial singkat):**
   - Membuat 4 DocType JSON (`Inkasakti Delivery Role`, `Inkasakti Delivery Settings`, `Inkasakti Ekspedisi`, `Inkasakti Ekspedisi Stop`), `delivery/install.py`, `delivery/settings.py`, `delivery/wa.py`, dan kontrak payload JSON untuk API.
   - Verifikasi: unit test skema & install berjalan hijau sebelum tahap paralel dimulai.
2. **Tahap 1 — Eksekusi Paralel (3 sub-agen terpisah via `delegate_task` worktree):**
   - **Codex — Agen A (Backend Ekspedisi & Armada):** `inkasakti_theme/delivery/api.py`, `inkasakti_theme/delivery/pwa.py`, `inkasakti_theme/www/delivery.py`, dan tes `tests/test_delivery_api.py`, `tests/test_delivery_fleet.py`, `tests/test_delivery_wa.py`.
   - **Codex — Agen B (Integrasi Kasir `/posapp` & Settlement):** `inkasakti_theme/delivery/settlement.py`, tab **"Setoran Delivery"** + `DeliveryVerifyModal.jsx` di `terminal/posapp/`, dan tes `tests/test_delivery_settlement.py` + `tests/js/delivery_settlement.test.mjs`.
   - **Claude Code — Agen C (Frontend PWA `/delivery` & Design System):** seluruh `delivery_app/` (React + Vite + Workbox + Dexie + UI Design System Inkasakti `tokens.css` + Modal Kamera + Modal Full-Screen Barcode BBM + cetak surat Ekspedisi) + tes `tests/js/delivery_offline.test.mjs` & lint/build `delivery_app/`.
3. **Tahap 2 — Integrasi, Tes & Cross-Provider Review:**
   - Integrasi seluruh cabang worktree: `hooks.py`, `workspace/inkasakti`, `integrations/delivery/install.py`, pembaruan `tests/test_tokens.py` (kecualikan bundle terkompilasi `public/delivery/` dan pindai `delivery_app/src/`), serta kenaikan `__version__`.
   - Jalankan seluruh suite: `python3 -m unittest discover -s tests -v`, `node --test tests/js/*.test.mjs`, `yarn build` di `delivery_app/` dan `terminal/posapp/`.
   - **Cross-review akhir:** **Claude Code** mereview keamanan backend, hak akses, dan integrasi akuntansi; **Codex** mereview PWA offline sync, idempotency, dan kepatuhan design system.

## 10. Pengujian penerimaan

1. **Dua sumber nota:** buat ekspedisi berisi 1 `Sales Invoice` POS `Dikirim` (lunas) dan 1 `Sales Order` custom `Siap Kirim` (DP 50%, sisa Rp1.986.000). Keduanya tampil dalam satu ekspedisi dengan kolom DP/Sisa/Lunas yang akurat.
2. **Alur lapangan & Mengetahui:** sopir tidak bisa klik **Berangkat** sebelum semua stop dicentang `barang_cocok` dan disetujui oleh user ber-Role `Kepala Pengiriman` (tanpa bergantung pada user ID tertentu).
3. **Kontak WhatsApp:** klik tombol WA pada pelanggan dengan nomor `0812-3456-7890` membuka `https://wa.me/6281234567890?text=...` dengan nomor nota dan alamat terisi.
4. **Foto verifikasi & Offline:** putus jaringan di browser → sopir ambil foto verifikasi pengiriman + catat pelunasan Cash Rp1.986.000 → tersimpan di antrean offline → nyalakan jaringan → otomatis tersinkron satu kali tanpa duplikasi foto/data.
5. **Verifikasi 2-tahap & biaya metode di `/posapp`:** kasir membuka Piutang → tab **Setoran Delivery** → melihat rincian pokok, biaya metode (hanya dari metode pelunasan pengiriman itu sendiri: DP QRIS lalu pelunasan Transfer/Cash menghasilkan `biaya_metode = 0`, sedangkan pelunasan QRIS menghitung 1% atas `nominal_lapangan`), serta foto bukti transfer / catatan tunai sopir → klik **Verifikasi & Lunaskan** → `Payment Entry` terbuat dan ter-submit pada shift kasir aktif lengkap dengan `deductions` biaya bila ada; klik kedua pada stop yang sama ditolak. Kasus **Tolak** mengembalikan status ke `Ditolak` tanpa membuat `Payment Entry`.
6. **Armada & Barcode BBM:** Kepala Pengiriman menambah `Vehicle` baru + upload gambar Barcode BBM dan menambah `Driver` dari `Employee` aktif langsung dari `/delivery` → data langsung muncul di Desk ERPNext (`Vehicle` & `Driver`) → sopir membuka modal **Barcode BBM** layar penuh dalam kondisi offline dan gambar tetap tampil tajam.
7. **Design system & tes repo:** `python3 -m unittest discover -s tests -v` dan `node --test tests/js/*.test.mjs` lulus seluruhnya tanpa warna mentah di luar `tokens.css`.

## 11. Dibiarkan kepada pembangun

Tata letak rinci komponen antarmuka, ukuran ikon/splash spesifik PWA `/delivery`, nama endpoint internal di `inkasakti_theme.delivery.*`, serta konfigurasi bundler Vite minor selama mematuhi token `tokens.css`, kontrak keamanan server, dan pola Workbox `terminal/posapp/vite.config.js`.
