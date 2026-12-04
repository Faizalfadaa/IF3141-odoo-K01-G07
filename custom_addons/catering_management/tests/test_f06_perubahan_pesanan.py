"""Tes F-06: perubahan, pembatalan, dan riwayat pesanan (FR-06)."""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..models.pesanan import jadwal_dari_wib, waktu_wib


@tagged("post_install", "-at_install")
class TestPerubahanPesanan(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Menu = cls.env["catering.menu"]
        nama = next(f for f in ("nama_menu", "nama", "name") if f in Menu._fields)
        cls.nasi = Menu.create({nama: "Nasi Putih F06"})
        cls.ayam = Menu.create({nama: "Ayam Goreng F06"})
        cls.sayur = Menu.create({nama: "Sayur Asem F06"})
        tanggal = waktu_wib(fields.Datetime.now()).date() + timedelta(days=6)
        cls.waktu = jadwal_dari_wib(tanggal, 10.0)
        cls.pelanggan = cls.env["catering.pelanggan"].create({"name": "Pelanggan F06", "nomor_telepon": "081234567890"})
        cls.env["catering.capacity.slot"].create({
            "tanggal_berlaku": waktu_wib(cls.waktu).date(), "mulai_rentang": 0,
            "akhir_rentang": 24, "batas_porsi": 200,
        })

    def _buat_pesanan(self, status="terkonfirmasi"):
        pesanan = self.env["catering.pesanan"].create(
            {
                "pelanggan_id": self.pelanggan.id,
                "tanggal_waktu_penyediaan": self.waktu,
                "jumlah_porsi_katering": 100,
                "cara_serah": "diantar",
                "alamat_pengantaran": "Jl. Contoh 1",
                "jenis_kemasan": "dus",
                "detail_ids": [
                    (0, 0, {"menu_id": self.nasi.id, "jumlah_porsi": 100}),
                    (0, 0, {"menu_id": self.ayam.id, "jumlah_porsi": 100}),
                ],
            }
        )
        if status == "terkonfirmasi":
            pesanan._konfirmasi()
        return pesanan

    def test_ubah_pesanan_terkonfirmasi_menjadi_berubah_dan_tercatat(self):
        pesanan = self._buat_pesanan()
        pesanan._ubah_disetujui({"jumlah_porsi_katering": 80, "catatan_khusus": "Tanpa sambal"}, "Pelanggan mengurangi porsi")
        self.assertEqual(pesanan.status_administrasi, "berubah")
        riwayat = pesanan.riwayat_ids.filtered(lambda r: r.jenis_tindakan == "ubah")
        self.assertEqual(len(riwayat), 1)
        self.assertEqual(riwayat.alasan, "Pelanggan mengurangi porsi")
        self.assertEqual(riwayat.data_sebelum["Jumlah porsi katering"], 100)
        self.assertEqual(riwayat.data_sesudah["Jumlah porsi katering"], 80)
        self.assertEqual(riwayat.dicatat_oleh, self.env.user)
        self.assertIn("Catatan: - -> Tanpa sambal", riwayat.ringkasan())

    def test_ubah_pesanan_draf_tetap_draf(self):
        pesanan = self._buat_pesanan(status="draf")
        pesanan._ubah_disetujui({"jumlah_porsi_katering": 90}, "Koreksi jumlah")
        self.assertEqual(pesanan.status_administrasi, "draf")
        self.assertEqual(len(pesanan.riwayat_ids.filtered(lambda r: r.jenis_tindakan == "ubah")), 1)

    def test_ubah_tanpa_alasan_ditolak(self):
        pesanan = self._buat_pesanan()
        with self.assertRaises(UserError):
            pesanan._ubah_disetujui({"jumlah_porsi_katering": 80}, "  ")
        with self.assertRaises(UserError):
            pesanan.write({"jumlah_porsi_katering": 80})
        self.assertEqual(pesanan.jumlah_porsi_katering, 100)
        self.assertEqual(pesanan.status_administrasi, "terkonfirmasi")

    def test_batalkan_tidak_menghapus_dan_tercatat(self):
        pesanan = self._buat_pesanan()
        pesanan._batalkan_disetujui("Acara ditunda")
        self.assertTrue(pesanan.exists())
        self.assertEqual(pesanan.status_administrasi, "dibatalkan")
        riwayat = pesanan.riwayat_ids.filtered(lambda r: r.jenis_tindakan == "batal")
        self.assertEqual(riwayat.alasan, "Acara ditunda")
        with self.assertRaises(UserError):
            pesanan._ubah_disetujui({"jumlah_porsi_katering": 50}, "Coba ubah")
        with self.assertRaises(UserError):
            pesanan._batalkan_disetujui("Dua kali")

    def test_wizard_ringkasan_tidak_menyimpan_sampai_dikonfirmasi(self):
        pesanan = self._buat_pesanan()
        wizard = self.env["catering.ubah.pesanan.wizard"]._buat_dari_pesanan(pesanan)
        baris_ayam = wizard.baris_ids.filtered(lambda b: b.menu_id == self.ayam)
        wizard.write(
            {
                "jam_penyediaan": 11.0,
                "alasan": "Pelanggan meminta jam diundur",
                "baris_ids": [(2, baris_ayam.id), (0, 0, {"menu_id": self.sayur.id, "jumlah_porsi": 100})],
            }
        )
        with self.assertRaises(UserError):
            wizard.action_konfirmasi_perubahan()
        wizard.action_tampilkan_ringkasan()
        self.assertEqual(wizard.tahap, "ringkasan")
        self.assertIn("Waktu penyediaan", wizard.ringkasan)
        self.assertEqual(pesanan.tanggal_waktu_penyediaan, self.waktu)
        self.assertEqual(pesanan.status_administrasi, "terkonfirmasi")
        self.assertFalse(pesanan.riwayat_ids.filtered(lambda r: r.jenis_tindakan == "ubah"))

        wizard.action_konfirmasi_perubahan()
        self.assertEqual(pesanan.tanggal_waktu_penyediaan, self.waktu + timedelta(hours=1))
        self.assertEqual(set(pesanan.detail_ids.menu_id.ids), {self.nasi.id, self.sayur.id})
        self.assertEqual(pesanan.status_administrasi, "berubah")
        self.assertEqual(len(pesanan.riwayat_ids.filtered(lambda r: r.jenis_tindakan == "ubah")), 1)

    def test_wizard_tanpa_perubahan_ditolak(self):
        pesanan = self._buat_pesanan()
        wizard = self.env["catering.ubah.pesanan.wizard"]._buat_dari_pesanan(pesanan)
        wizard.alasan = "Tidak ada yang diubah"
        with self.assertRaises(UserError):
            wizard.action_tampilkan_ringkasan()

    def test_wizard_batal(self):
        pesanan = self._buat_pesanan()
        wizard = self.env["catering.batal.pesanan.wizard"].create(
            {"pesanan_id": pesanan.id, "alasan": "Pelanggan membatalkan"}
        )
        wizard.action_batalkan()
        self.assertEqual(pesanan.status_administrasi, "dibatalkan")
