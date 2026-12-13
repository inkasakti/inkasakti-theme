# Profil perusahaan Inkasakti

Buka `index.html` untuk melihat situs. Halaman bisa dihosting langsung sebagai HTML statis atau dikelola di Instatic.

## Impor ke Instatic

1. Jalankan perintah ini dari folder `company-profile` untuk membuat ZIP dengan `index.html` di akarnya.

   ```powershell
   Compress-Archive -Path index.html, site.css, assets -DestinationPath ../inkasakti-instatic.zip -Force
   ```

2. Di dashboard Instatic, tekan **Ctrl+K**, pilih **Import Site**, lalu masukkan ZIP.
3. Di **Review import → Style rules**, pilih **Keep as stylesheet** untuk `site.css` agar pengaturan responsif dan diagram tetap mengikuti CSS aslinya.
4. Jika ada konflik rute `index`, pilih **Overwrite** bila halaman yang ada masih Home bawaan yang kosong. Untuk situs yang sudah berisi, buat cadangan dan periksa rutenya sebelum mengganti halaman.
5. Di **Settings → General → Language**, isi `id`. Instatic memakai bahasa situs ini untuk atribut `lang` pada halaman terbit.
6. Periksa font, gambar, dan tautan antarbagian pada kanvas desktop dan ponsel. Terbitkan dari editor setelah isi siap.

Teks dan gambar bisa diperbarui langsung pada halaman di editor. Ubah juga teks alternatif dan keterangan saat mengganti foto. Setelah foto asli tersedia, perbarui kedua ilustrasi UI8. Pasang tautan WhatsApp setelah nomor resmi dikonfirmasi.

[Panduan Super Import Instatic](https://github.com/CoreBunch/Instatic/blob/v0.0.24/docs/features/site-import.md)
