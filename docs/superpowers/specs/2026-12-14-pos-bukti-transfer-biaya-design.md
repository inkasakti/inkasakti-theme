# Terminal POS: Foto Bukti Transfer & Biaya Metode Bayar — Desain

Tanggal: 2026-12-14 · Lokasi kode: repo `inkasakti-theme` (app `inkasakti_theme` + terminal `terminal/` = app `easy_pos`)

## Tujuan & alasan

1. **Bukti transfer wajib.** Setiap pembayaran lewat transfer bank (bank mana pun) di terminal kasir `/posapp` harus disertai foto bukti transfer sebelum transaksi selesai dan struk dicetak, supaya setiap uang transfer yang diakui kasir bisa dicocokkan dengan mutasi rekening.
2. **Biaya tambahan per metode bayar.** Pelanggan dikenai biaya sesuai metode: QRIS +1%, debit sesama bank 0%, debit beda bank +0,1% bila total transaksi di atas Rp5.000.000.
3. **Kebijakan bisa diubah tanpa kode.** Semua nilai (metode mana wajib foto, persentase biaya, batas nominal) diatur di DocType Frappe milik tema Inkasakti, yang tampil di workspace **Inkasakti** (`/desk/inkasakti-theme/inkasakti`).

## Goals

- Tombol **📷 Foto Bukti** di setiap baris metode bayar yang wajib foto, segera setelah nominalnya diisi. Tombol **Selesaikan & Cetak** baru aktif setelah semua foto wajib ada.
- Biaya dihitung otomatis per baris pembayaran, tampil di layar bayar, ikut di total tagihan, tercatat di faktur, dan tercetak di struk.
- Tetap berfungsi saat terminal offline. Foto dan biaya ikut tersimpan di antrean, lalu terkirim saat sinkron.
- Server menjadi penentu akhir: faktur ditolak kalau foto wajib tidak ada, dan biaya dihitung ulang di server.

## Non-goals

- POS bawaan desk ERPNext (`/desk/point-of-sale`) tidak ikut. Aturan hanya berlaku untuk faktur dari terminal `/posapp`.
- Tidak ada verifikasi otomatis isi foto (OCR atau pencocokan mutasi).
- Foto tidak dihapus otomatis karena merupakan bukti keuangan.

## Anti-goals (gagal walau "jalan")

- Kasir bisa menyelesaikan transaksi transfer tanpa foto, termasuk lewat jalur offline atau draft.
- Angka biaya di layar berbeda dengan yang tercatat di faktur atau struk.
- Mengubah kebijakan harus menyentuh kode.
- Foto bisa diambil dari galeri atau file lama.

## Keputusan pengguna

- Cara 1: tombol foto per baris metode bayar (dipilih dari 3 cara, lihat Pendekatan).
- Batas Rp5 juta untuk debit beda bank dihitung dari **total belanja** (opsi A), bukan dari nominal yang digesek.
- Pengaturan berupa DocType Frappe di workspace Inkasakti.
- Semua perubahan ada di repo `inkasakti-theme`.

## Pendekatan yang dipertimbangkan

| Cara | Ringkas | Trade-off | Status |
|---|---|---|---|
| 1. Tombol foto per baris bayar | Foto diambil di baris metode, tombol selesai terkunci sampai lengkap | Perubahan UI sedikit lebih banyak; paling jelas bagi kasir; pembayaran campuran tertangani alami | **Dipilih** |
| 2. Jendela foto setelah tekan Bayar | Satu modal di akhir | Kasir baru tahu di akhir; split payment perlu modal berulang | Ditolak |
| 3. Unggah bukti setelah faktur jadi | Lampiran menyusul | Faktur sudah final tanpa bukti, melanggar kata "wajib" | Ditolak |

## Desain

### 1. Pengaturan: DocType `Inkasakti POS Settings` (Single, modul Inkasakti Theme)

| Field | Tipe | Arti |
|---|---|---|
| `aktifkan_foto_bukti` | Check (default 1) | Saklar utama aturan wajib foto |
| `aktifkan_biaya` | Check (default 1) | Saklar utama biaya metode bayar |
| `akun_biaya` | Link Account | Akun tempat biaya dicatat (wajib bila ada biaya > 0). Biaya ini menutup potongan administrasi bank, jadi akunnya dipilih pengguna, misalnya akun biaya administrasi bank, sehingga potongan bank tertutup oleh biaya dari pelanggan |
| `metode_bayar` | Table → `Inkasakti POS Metode Bayar` | Aturan per metode |

Tabel anak `Inkasakti POS Metode Bayar`: `mode_of_payment` (Link, unik), `wajib_foto_bukti` (Check), `biaya_persen` (Percent), `minimal_total` (Currency; 0 = selalu berlaku; biaya dikenakan bila total belanja **> nilai ini**), `keterangan` (Data, opsional, tampil di struk; default "Biaya layanan {metode} {persen}%").

Isi awal, hanya diisi bila tabel masih kosong saat install/migrate:

| Metode | Wajib foto | Biaya | Minimal total |
|---|---|---|---|
| QRIS | – | 1% | 0 |
| Debit BCA (sesama) | – | 0% | 0 |
| Debit (beda bank) | – | 0,1% | 5.000.000 |
| Transfer BCA, Transfer BRI, Transfer Mandiri, FIF Transfer | ✓ | 0% | 0 |

Metode yang tidak ada di tabel = tanpa foto, tanpa biaya. Link ke DocType ini ditambahkan ke workspace **Inkasakti** lewat `after_migrate` yang idempoten: menambah link hanya bila belum ada, dan tidak menimpa isi workspace yang diedit pengguna. Workspace tidak diekspor ke repo.

### 2. Aturan dikirim ke terminal

Endpoint whitelisted di `inkasakti_theme` (atau di `easy_pos`, pilihan builder) mengembalikan saklar dan tabel aturan. Terminal mengambilnya saat shift dibuka dan menyimpannya ke cache lokal yang sama dengan master data offline (`engine/sync`), sehingga aturan tetap tersedia saat offline.

### 3. Perhitungan biaya (klien & server, rumus sama)

- `total_belanja` = grand total sebelum biaya (sudah termasuk diskon dan pajak).
- Untuk setiap baris pembayaran dengan aturan `biaya_persen > 0` dan (`minimal_total == 0` atau `total_belanja > minimal_total`):
  `porsi` = nominal yang diisi kasir untuk metode itu (bagian belanja yang dibayar lewat metode tersebut),
  `biaya` = round(`porsi` × `biaya_persen` / 100, presisi mata uang),
  nominal baris yang dikirim = `porsi` + `biaya`.
- Total tagihan = `total_belanja` + Σ `biaya`. Kembalian hanya dari baris tunai, seperti sekarang.
- Layar bayar menampilkan, per baris: "QRIS Rp100.000 + biaya Rp1.000". Ringkasan menampilkan baris "Biaya layanan" dan total tagihan baru.
- Biaya tidak dikenai pajak (baris biaya ditambahkan setelah pajak).

Field baru di **Sales Invoice Payment**: `custom_ik_porsi` (Currency), `custom_ik_biaya` (Currency), `custom_ik_bukti_transfer` (Attach Image). Semuanya read-only di desk dan dibuat lewat `install_fields`, seperti `pos_delivery.py`.

### 4. Foto bukti transfer

- Komponen kamera React baru di `terminal/posapp` (`getUserMedia`, kamera belakang). Tidak ada input file dan tidak ada galeri. Ada tombol ambil, ulangi, dan pakai.
- Foto dikecilkan di klien menjadi JPEG dengan sisi terpanjang ±1600 px dan kualitas ±0,8 (target < 400 KB), lalu disimpan sebagai data URL di `custom_ik_bukti_transfer` pada baris pembayarannya. Dengan begitu foto ikut di payload biasa, di antrean offline, dan di draft.
- Kalau nominal baris dikosongkan, fotonya ikut dihapus.
- Kalau kamera tidak tersedia atau izin ditolak, muncul pesan jelas. Transaksi transfer tidak bisa diselesaikan; kasir bisa memilih metode lain.

### 5. Penegakan di server (hook `Sales Invoice`, hanya faktur terminal)

Faktur terminal dikenali dari penanda yang dipasang `easy_pos` (misalnya `pos_profile` + field `ep_*`; builder memilih penanda yang pasti ada, termasuk untuk faktur offline).

- **`validate`**: data URL di `custom_ik_bukti_transfer` diubah menjadi File privat yang dilampirkan ke faktur, lalu field diisi URL file-nya. Biaya dihitung ulang dari pengaturan saat ini dengan rumus §3. Baris biaya lama (akun = `akun_biaya`, ditandai milik fitur ini) dihapus, lalu satu baris Sales Taxes and Charges `Actual` per metode yang kena biaya ditambahkan. `custom_ik_biaya` dan nominal baris pembayaran disesuaikan dengan hasil hitung server.
- **`before_submit`**: setiap baris pembayaran dengan `amount > 0` yang metodenya `wajib_foto_bukti` harus punya file bukti. Kalau tidak, faktur ditolak dengan pesan "Foto bukti transfer untuk {metode} wajib diambil sebelum menyelesaikan transaksi." Ini digabung dengan `validate_before_submit` yang sudah ada (pengambilan/pengiriman), sebagai fungsi terpisah di hooks.
- Faktur retur (credit note) tidak dicek wajib foto.
- **Retur hanya mengembalikan nilai barang** (keputusan pengguna): baris biaya metode bayar tidak ikut ke credit note, karena biaya itu sudah terpakai untuk administrasi bank. `create_credit_note` harus membuang baris biaya milik fitur ini dari pajak/biaya yang disalin ke retur.

### 6. Struk

- Struk online memakai print format faktur, dan baris biaya muncul dari tabel pajak dan biaya.
- Struk offline (`buildOfflineReceiptHtml` di `InvoicePay`) ditambah baris biaya agar sama dengan layar.

### 7. Uji

- Python: rumus biaya (batas tepat 5.000.000 tidak kena, 5.000.001 kena), split payment, wajib foto ditolak/diterima, konversi data URL → File, seed tidak menimpa isi tabel.
- JS: perhitungan biaya di klien sama dengan contoh di server (tabel kasus bersama), tombol selesai terkunci tanpa foto.
- Manual di server: transaksi online dan offline dengan QRIS, debit beda bank > 5 juta, dan transfer + tunai.

## Diserahkan ke builder

Nama endpoint dan letak file, penanda "faktur terminal", gaya komponen kamera (mengikuti token tema), dan cara menandai baris biaya milik fitur ini.

## Catatan keputusan Claude (bisa dikoreksi)

- Biaya dibebankan ke pelanggan dan dicatat ke satu akun yang dipilih di pengaturan (untuk menutup administrasi bank).
- Pemetaan "Debit BCA" = sesama bank dan "Debit" = beda bank.
- Kamera saja, tanpa galeri, mengikuti pola absen swafoto.
- Foto bukti tidak dihapus otomatis.
- POS desk ERPNext di luar cakupan.
