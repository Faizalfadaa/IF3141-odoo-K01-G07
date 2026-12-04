# F-07 s.d. F-10 Informasi Pesanan dan Penanda Perubahan (Anggota 4)

Implementasi FR-07 s.d. FR-10 dan UC-07 s.d. UC-10 dari Milestone 3 dan 4. Bagian ini hanya
menambah berkas baru dan memperluas model anggota lain lewat `_inherit`; berkas milik anggota
lain tidak diubah.

## Berkas

| Berkas | Isi |
| --- | --- |
| `models/informasi_pesanan.py` | Perluasan `catering.pesanan`, `catering.detail.pesanan`, `catering.layanan.pesanan` (`cariPesanan`), dan `catering.layanan.informasi` (`rekapDapur`, `rincianPacking`, `tandaiPerubahan`) |
| `views/informasi_pesanan_views.xml` | Daftar, pencarian, dan detail pesanan (F-07); Pesanan Dapur dan Rekap Produksi (F-08); Rincian Packing (F-09); penanda Berubah (F-10); menu |
| `security/informasi/informasi_security.xml` | Aturan baris: Tim Dapur dan Tim Packing hanya melihat pesanan Terkonfirmasi atau Berubah |
| `tests/test_informasi_pesanan.py` | 10 tes F-07 s.d. F-10; dilewati otomatis selama field pesanan Anggota 2 belum ada |

## Perilaku

- **F-07 (Tim Admin, Kepala Kantor):** menu *Daftar Pesanan*. Cari nomor pesanan atau nama
  pelanggan, saring status, tanggal (Hari ini, Besok, Mulai hari ini), atau menu. Daftar urut
  berdasarkan waktu penyediaan. Detail memuat data pesanan, status, menu, dan tab Riwayat
  Perubahan. Tampilan ini hanya baca; tombol Ubah dan Batalkan memanggil dialog F-06.
  Hasil kosong menampilkan "Pesanan tidak ditemukan".
- **F-08 (Tim Dapur):** menu *Informasi Dapur*. *Pesanan Dapur* menampilkan pesanan, rentang
  waktu, menu per divisi dapur, dan catatan produksi. *Rekap Produksi* menjumlahkan porsi per
  menu (default hari ini) dan dapat dikelompokkan per tanggal, rentang waktu, atau divisi.
  Nama, telepon, dan alamat pelanggan tidak ditampilkan.
- **F-09 (Tim Packing):** menu *Rincian Packing*. Nomor pesanan, isi paket (menu dan jumlah),
  jenis kemasan (filter Dus/Tampah), waktu, cara penerimaan, catatan pengemasan, dan penanda.
  Telepon dan alamat pelanggan tidak ditampilkan.
- **F-10:** setiap kali F-06 mencatat riwayat ubah atau batal pada pesanan yang bukan Draf,
  `tandaiPerubahan()` menyimpan waktu pembaruan dan ringkasan perubahan terakhir. Pesanan
  Berubah tampil berwarna kuning dengan banner "Pesanan berubah", waktu pembaruan, dan data
  sebelum -> sesudah. Pesanan Dibatalkan tidak lagi tampil di dapur dan packing, tetapi data
  dan riwayatnya tetap tersimpan.
- Pesanan acuan dapur dan packing: **Terkonfirmasi dan Berubah** (mengikuti M4; M3 FR-08/FR-09
  hanya menyebut Terkonfirmasi). Divisi dapur = kelompok menu.

## Kontrak dengan model pesanan (Anggota 2)

Selain field pada F06_PERUBAHAN_PESANAN.md (`status_administrasi`, `tanggal_waktu_penyediaan`,
`jumlah_porsi_katering`, `cara_serah`, `alamat_pengantaran`, `jenis_kemasan`,
`catatan_khusus`, `detail_ids` dengan `menu_id` dan `jumlah_porsi`), bagian ini memakai:

| Model | Field | Tipe | Keterangan |
| --- | --- | --- | --- |
| `catering.pesanan` | `no_pesanan` | Char | Nomor pesanan; sebaiknya juga `_rec_name` |
| `catering.pesanan` | `pelanggan_id` | Many2one ke `catering.pelanggan` | Pelanggan dengan `_rec_name` nama |
| `catering.detail.pesanan` | `pesanan_id` | Many2one ke `catering.pesanan` | |
| `catering.menu` | `kelompok_menu` | Selection atau Char | Dipakai sebagai divisi dapur |
| `catering.pesanan` | `jenis_kemasan` | Selection | Nilai `dus` dan `tampah` (filter packing) |
| `catering.pesanan` | `cara_serah` | Selection | Nilai `diantar` dan `diambil` |

Jika nama berbeda, sesuaikan `models/informasi_pesanan.py`, `views/informasi_pesanan_views.xml`,
dan `FIELD_PESANAN` di tes.

## Langkah integrasi

Lakukan setelah model pesanan Anggota 2 masuk dan F-06 sudah didaftarkan (lihat
F06_PERUBAHAN_PESANAN.md):

1. `models/__init__.py`: tambahkan `from . import informasi_pesanan` **setelah**
   `from . import pesanan_perubahan`.
2. `__manifest__.py` bagian `data`:
   - `"security/informasi/informasi_security.xml"` setelah `"security/security.xml"`;
   - `"views/informasi_pesanan_views.xml"` setelah `"views/menus.xml"` dan
     `"views/pesanan_perubahan_views.xml"`.
3. `tests/__init__.py`: tambahkan `from . import test_informasi_pesanan`.
4. Upgrade modul dan jalankan tes:

   ```bash
   docker compose run --rm web odoo -d odoo_test -u catering_management --test-enable --test-tags /catering_management --stop-after-init --without-demo=all
   ```

5. Bila Anggota 2 juga membuat menu daftar pesanan, gabungkan dengan menu *Daftar Pesanan*
   di sini agar Tim Admin tidak melihat dua menu.

## Verifikasi

Diuji pada salinan modul dengan stub field kontrak di atas (bukan di repo), F-06 dan berkas
ini didaftarkan: 25 tes lulus (10 tes F-07 s.d. F-10, 7 tes F-06, dan tes yang sudah ada), dan
tampilan dicek di browser sebagai Tim Admin, Tim Dapur, dan Tim Packing.
