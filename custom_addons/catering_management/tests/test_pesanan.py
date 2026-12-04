from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPencatatanDanValidasiPesanan(TransactionCase):
    """Pengujian F-03 dan F-04 berdasarkan skenario uji Milestone 4."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pelanggan = cls.env["catering.pelanggan"].create(
            {"name": "Pelanggan Uji", "nomor_telepon": "081234567890"}
        )
        cls.nasi = cls.env["catering.menu"].create(
            {"name": "Nasi Putih Uji", "kelompok_menu": "Nasi"}
        )
        cls.ayam = cls.env["catering.menu"].create(
            {"name": "Ayam Goreng Uji", "kelompok_menu": "Ayam"}
        )

    def _data_pesanan(self, **perubahan):
        data = {
            "pelanggan_id": self.pelanggan.id,
            "tanggal_waktu_penyediaan": fields.Datetime.now() + timedelta(days=3),
            "jumlah_porsi_katering": 50,
            "cara_serah": "diambil",
            "jenis_kemasan": "dus",
            "catatan_khusus": "Tanpa sambal",
            "detail_ids": [
                (0, 0, {"menu_id": self.nasi.id, "jumlah_porsi": 50}),
                (0, 0, {"menu_id": self.ayam.id, "jumlah_porsi": 50}),
            ],
        }
        data.update(perubahan)
        return data

    def test_f03_mencatat_pesanan_baru_sebagai_draf(self):
        pesanan = self.env["catering.pesanan"].create(self._data_pesanan())

        self.assertTrue(pesanan.name.startswith("DLR/"))
        self.assertEqual(pesanan.status_administrasi, "draf")
        self.assertEqual(pesanan.dibuat_oleh, self.env.user)
        self.assertTrue(pesanan.waktu_pencatatan)
        self.assertEqual(pesanan.pelanggan_id, self.pelanggan)
        self.assertEqual(len(pesanan.detail_ids), 2)
        self.assertEqual(pesanan.jumlah_porsi_katering, 50)
        self.assertTrue(pesanan.pelanggan_id.id_pelanggan.startswith("PLG/"))
        self.assertTrue(self.nasi.id_menu.startswith("MNU/"))
        self.assertTrue(all(ref.startswith("DTL/") for ref in pesanan.detail_ids.mapped("id_detail")))

    def test_f03_nomor_pesanan_unik(self):
        pertama = self.env["catering.pesanan"].create(self._data_pesanan())
        kedua = self.env["catering.pesanan"].create(self._data_pesanan())
        self.assertNotEqual(pertama.name, kedua.name)

    def test_f04_data_valid_lolos_pemeriksaan(self):
        pesanan = self.env["catering.pesanan"].create(self._data_pesanan())
        self.assertEqual(pesanan.action_validasi_pesanan()["params"]["type"], "success")

    def test_f04_porsi_katering_harus_positif(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env["catering.pesanan"].create(
                self._data_pesanan(jumlah_porsi_katering=0)
            )

    def test_f04_setiap_menu_harus_memiliki_porsi_positif(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env["catering.pesanan"].create(
                self._data_pesanan(
                    detail_ids=[
                        (0, 0, {"menu_id": self.nasi.id, "jumlah_porsi": 0})
                    ]
                )
            )

    def test_f04_minimal_satu_menu(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env["catering.pesanan"].create(self._data_pesanan(detail_ids=[]))

    def test_f04_jadwal_tidak_boleh_sudah_lewat(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env["catering.pesanan"].create(
                self._data_pesanan(
                    tanggal_waktu_penyediaan=fields.Datetime.now() - timedelta(minutes=1)
                )
            )

    def test_f04_pesanan_h1_ditolak_setelah_pukul_21_wib(self):
        sekarang_utc = datetime(2026, 12, 4, 15, 0, 0)  # 22.00 WIB
        jadwal_utc = datetime(2026, 12, 5, 3, 0, 0)  # 10.00 WIB pada H-1
        with patch.object(fields.Datetime, "now", return_value=sekarang_utc):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.env["catering.pesanan"].create(
                    self._data_pesanan(tanggal_waktu_penyediaan=jadwal_utc)
                )

    def test_f04_alamat_wajib_untuk_pesanan_diantar(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env["catering.pesanan"].create(
                self._data_pesanan(cara_serah="diantar", alamat_pengantaran=False)
            )

        pesanan = self.env["catering.pesanan"].create(
            self._data_pesanan(
                cara_serah="diantar", alamat_pengantaran="Jl. Contoh No. 7"
            )
        )
        self.assertEqual(pesanan.alamat_pengantaran, "Jl. Contoh No. 7")

    def test_method_domain_pelanggan_menu_dan_detail(self):
        self.pelanggan.write({"nomor_telepon": "089999999999"})
        self.nasi.write({"kelompok_menu": "Makanan Pokok"})
        pesanan = self.env["catering.pesanan"].create(self._data_pesanan())
        detail = pesanan.detail_ids.filtered(lambda d: d.menu_id == self.nasi)
        pesanan._ubah_disetujui({"detail_ids": [fields.Command.update(detail.id, {"jumlah_porsi": 45})]},
                                 "Koreksi porsi menu")

        self.assertEqual(self.pelanggan.nomor_telepon, "089999999999")
        self.assertEqual(self.nasi.kelompok_menu, "Makanan Pokok")
        self.assertEqual(detail.jumlah_porsi, 45)
