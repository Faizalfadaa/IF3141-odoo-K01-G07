# Warung Dalaraos di Odoo

Instal atau upgrade **Catering Management** pada Odoo 17. Gunakan akun dengan
peran Dalaraos yang ditetapkan Kepala Kantor. Akun contoh dari modul hanya
dibuat jika database diinstal dengan data demo.

1. **Tim Admin** membuka **Pesanan → Daftar Menu** untuk menyiapkan menu dan
   **Pelanggan** untuk menyiapkan kontak. Pada **Catat Pesanan Baru**, isi
   pelanggan, menu, kemasan, dan jadwal WIB, lalu simpan sebagai draf.
2. **Direktur Operasional** membuka **Kapasitas → Atur Batas Kapasitas** untuk
   mengatur tanggal, rentang WIB, batas, dan ambang. Tinjau sebelum menyimpan.
   **Aturan Penerimaan** mengatur tenggat (bawaan H-1 pukul 21.00 WIB) serta
   pilihan Dus dan Tampah yang sedang tersedia.
3. **Tim Admin** membuka draf, memilih **Periksa Pesanan**, memeriksa kapasitas
   dan persetujuan pelanggan, lalu mengonfirmasi. Peringatan penuh membimbing
   keputusan admin dan tidak memblokir konfirmasi. Jadwal tanpa rentang yang
   telah diatur belum bisa dikonfirmasi.
4. **Tim Admin dan Kepala Kantor** memakai **Daftar Pesanan** untuk mencari
   nomor atau nama, menyaring tanggal/status/menu, membuka detail, serta
   mengubah atau membatalkan dengan alasan. Riwayat tersedia di detail pesanan.
5. **Tim Dapur** melihat **Informasi Dapur**. **Tim Packing** melihat **Rincian
   Packing**. Keduanya mendapat data terkonfirmasi terbaru, penanda revisi,
   dan pemberitahuan pembatalan tanpa kontak pelanggan. Catatan produksi dan
   catatan packing merupakan kolom tersendiri dan khusus untuk tim terkait.
6. **Direktur Operasional** memilih tanggal atau periode di **Ringkasan
   Operasional**. Porsi katering dihitung sekali per pesanan. Rekap menu
   menjumlahkan porsi komponen secara terpisah. Porsi aktif di luar jadwal
   kapasitas ditampilkan terpisah dari pemanfaatan rentang yang sudah diatur.

Pengaturan demo kapasitas yang sudah tersimpan dari versi lama dipisahkan dari
pesanan dan laporan operasional. Ketika menguji dengan data fiktif, buat
pesanan lewat alur yang sama pada database pengujian terpisah.
