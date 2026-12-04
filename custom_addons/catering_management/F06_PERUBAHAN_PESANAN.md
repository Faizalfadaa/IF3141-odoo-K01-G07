# F-06 Perubahan, Pembatalan, dan Riwayat Pesanan (Anggota 3)

Implementasi FR-06 dan UC-06 dari Milestone 3 dan 4. Bagian ini hanya menambah berkas baru;
model pesanan, menu, grup peran, dan tampilan milik anggota lain tidak diubah.

## Berkas

| Berkas | Isi |
| --- | --- |
| `models/riwayat_pesanan.py` | Model `catering.riwayat.pesanan` (menggantikan skeleton class diagram) |
| `models/pesanan_perubahan.py` | `_inherit = "catering.pesanan"`: `ubah()`, `batalkan()`, `catat_riwayat()`, pencatatan riwayat saat data berubah |
| `wizard_f06/ubah_pesanan_wizard.py` | Dialog Ubah Pesanan: isi perubahan, ringkasan sebelum/sesudah, Konfirmasi Perubahan Pesanan atau Kembali |
| `wizard_f06/batal_pesanan_wizard.py` | Dialog Batalkan Pesanan dengan alasan |
| `views/pesanan_perubahan_views.xml` | Form wizard, daftar riwayat, dan tiga tindakan pada menu Action form pesanan |
| `security/f06/ir.model.access.csv` | Hak akses dialog F-06 untuk Tim Admin dan Kepala Kantor (akses riwayat sudah ada di CSV Anggota 1) |
| `tests/test_f06_perubahan_pesanan.py` | 7 tes FR-06; dilewati otomatis selama field pesanan Anggota 2 belum ada |

## Perilaku (sesuai FR-06 dan UC-06)

- Perubahan pesanan Terkonfirmasi atau Berubah wajib memakai alasan; status Terkonfirmasi menjadi Berubah. Pesanan Draf tetap Draf.
- Sebelum disimpan, dialog menampilkan ringkasan sebelum/sesudah; data baru tersimpan setelah Konfirmasi Perubahan Pesanan. Kembali menutup dialog tanpa mengubah data.
- Pembatalan mengubah status menjadi Dibatalkan tanpa menghapus pesanan. Pesanan Dibatalkan tidak dapat diubah lagi.
- Setiap perubahan dan pembatalan dicatat: jenis tindakan, data sebelum dan sesudah, alasan, pengguna, dan waktu.
- Pemeriksaan data (FR-04) tetap dijalankan oleh constraint milik model pesanan, karena perubahan disimpan lewat `write()` biasa.
- Kapasitas (F-12) tidak dihitung di sini; layanan kapasitas membaca pesanan aktif sehingga ikut berubah setelah perubahan atau pembatalan disimpan.

## Kontrak dengan model pesanan (Anggota 2)

F-06 membaca field berikut pada `catering.pesanan`. Jika namanya berbeda, cukup ubah
`FIELD_STATUS` dan `FIELD_TERLACAK` di `models/pesanan_perubahan.py` serta `SALIN` di wizard.

| Field | Tipe | Keterangan |
| --- | --- | --- |
| `status_administrasi` | Selection | Nilai `draf`, `terkonfirmasi`, `berubah`, `dibatalkan` |
| `tanggal_waktu_penyediaan` | Datetime | |
| `jumlah_porsi_katering` | Integer | |
| `cara_serah` | Selection | Alamat ditampilkan bila nilainya `diantar` |
| `alamat_pengantaran` | Text | |
| `jenis_kemasan` | Selection | |
| `catatan_khusus` | Text | |
| `detail_ids` | One2many ke `catering.detail.pesanan` | Baris memakai `menu_id` dan `jumlah_porsi` |

F-03 dan F-05 dapat mencatat tindakan buat dan konfirmasi ke riwayat yang sama dengan
`pesanan.catat_riwayat("buat")` dan `pesanan.catat_riwayat("konfirmasi")`.

## Langkah integrasi

Berkas F-06 belum didaftarkan karena `catering.pesanan` (Anggota 2) dan grup
`group_dalaraos_admin` serta `group_dalaraos_kepala_kantor` (Anggota 1, branch
`feat/manajemen-akun`) belum ada di `main`. Setelah keduanya digabung:

1. `__init__.py`: tambahkan `from . import wizard_f06`.
2. `models/__init__.py`: tambahkan `from . import riwayat_pesanan` dan `from . import pesanan_perubahan` (setelah model pesanan).
3. `__manifest__.py` bagian `data`: tambahkan `"security/f06/ir.model.access.csv"` (setelah berkas grup) dan `"views/pesanan_perubahan_views.xml"`.
4. `tests/__init__.py`: tambahkan `from . import test_f06_perubahan_pesanan`.
5. Opsional, tombol di header form pesanan milik Anggota 2:

   ```xml
   <button name="action_ubah_pesanan" type="object" string="Ubah Pesanan"
           invisible="status_administrasi == 'dibatalkan'"
           groups="catering_management.group_dalaraos_admin,catering_management.group_dalaraos_kepala_kantor"/>
   <button name="action_batalkan_pesanan" type="object" string="Batalkan Pesanan"
           invisible="status_administrasi == 'dibatalkan'"
           groups="catering_management.group_dalaraos_admin,catering_management.group_dalaraos_kepala_kantor"/>
   ```

   dan tab riwayat: `<page string="Riwayat Perubahan"><field name="riwayat_ids"/></page>`.
   Tanpa langkah ini, tindakan Ubah, Batalkan, dan Riwayat tetap tersedia di menu Action form pesanan.
