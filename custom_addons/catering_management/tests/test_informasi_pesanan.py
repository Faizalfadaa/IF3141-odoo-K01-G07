"""Scenarios from PR #5 against the shared models and operational views."""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged

from ..models.pesanan import jadwal_dari_wib, waktu_wib


@tagged("post_install", "-at_install")
class TestInformasiPesanan(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tanggal = waktu_wib(fields.Datetime.now()).date() + timedelta(days=9)
        cls.pelanggan = cls.env["catering.pelanggan"].create({
            "name": "Pelanggan Privat PR5", "nomor_telepon": "081234567890",
        })
        cls.nasi = cls.env["catering.menu"].create({"name": "Nasi Timbel PR5", "kelompok_menu": "Nasi"})
        cls.ayam = cls.env["catering.menu"].create({"name": "Ayam Bakar PR5", "kelompok_menu": "Lauk"})
        cls.dapur, cls.packing = (
            cls.env["res.users"].create({
                "name": role, "login": "pr5-" + role, "dalaraos_role": role,
                "dalaraos_password": "UjiInternal123",
            })
            for role in ("dapur", "packing")
        )
        cls.env["catering.capacity.slot"].create({
            "tanggal_berlaku": cls.tanggal, "mulai_rentang": 8, "akhir_rentang": 12,
            "batas_porsi": 300,
        })
        cls.pagi = cls._pesanan(9, 100, "dus", cls.nasi | cls.ayam)
        cls.lain = cls._pesanan(10, 50, "tampah", cls.nasi)
        cls.draf = cls._pesanan(9, 30, "dus", cls.nasi)
        cls.pagi._konfirmasi()
        cls.lain._konfirmasi()

    @classmethod
    def _pesanan(cls, jam, porsi, kemasan, menu):
        return cls.env["catering.pesanan"].create({
            "pelanggan_id": cls.pelanggan.id,
            "tanggal_waktu_penyediaan": jadwal_dari_wib(cls.tanggal, jam),
            "jumlah_porsi_katering": porsi,
            "cara_serah": "diantar", "alamat_pengantaran": "Alamat Privat PR5",
            "jenis_kemasan": kemasan, "catatan_produksi": "Tidak pedas",
            "catatan_khusus": "Catatan Privat PR5",
            "detail_ids": [
                fields.Command.create({"menu_id": item.id, "jumlah_porsi": porsi}) for item in menu
            ],
        })

    def test_daftar_pesanan_filter_pelanggan_menu_dan_status(self):
        model = self.env["catering.pesanan"]
        hasil = model.search([
            ("tanggal_penyediaan", "=", self.tanggal),
            ("pelanggan_id.name", "ilike", "Privat PR5"),
            ("status_administrasi", "=", "terkonfirmasi"),
            ("detail_ids.menu_id", "=", self.ayam.id),
        ])
        self.assertEqual(hasil, self.pagi)
        self.assertIn("hari_ini", model.get_view(view_type="search")["arch"])
        self.assertEqual(self.pagi.jam_penyediaan, 9.0)

    def test_dapur_memiliki_rincian_per_pesanan_dan_rekap_per_divisi(self):
        model = self.env["catering.pesanan.dapur"].with_user(self.dapur)
        daftar = model.search([("tanggal_penyediaan", "=", self.tanggal)])
        self.assertEqual(daftar.ids, [self.pagi.id, self.lain.id])
        self.assertIn("Lauk · Ayam Bakar PR5: 100 porsi", daftar[0].isi_produksi)
        self.assertEqual(daftar[0].catatan_produksi, "Tidak pedas")
        rekap = self.env["catering.rekap.dapur"].with_user(self.dapur).search([
            ("tanggal_penyediaan", "=", self.tanggal),
            ("jam_penyediaan", ">=", 8), ("jam_penyediaan", "<", 10), ("divisi", "=", "Lauk"),
        ])
        self.assertEqual(rekap.mapped("jumlah_porsi"), [100])
        with self.assertRaises(AccessError):
            self.pagi.with_user(self.dapur).read(["alamat_pengantaran"])

    def test_packing_filter_kemasan_dan_revisi_aman_untuk_kedua_tim(self):
        self.pagi._ubah_disetujui({
            "jumlah_porsi_katering": 110, "alamat_pengantaran": "Rahasia Pelanggan",
        }, "Alasan privat")
        packing = self.env["catering.rincian.packing"].with_user(self.packing).search([
            ("tanggal_penyediaan", "=", self.tanggal), ("jenis_kemasan", "=", "dus"),
        ])
        dapur = self.env["catering.pesanan.dapur"].with_user(self.dapur).browse(self.pagi.id)
        self.assertEqual(packing.ids, [self.pagi.id])
        for record in (packing, dapur):
            self.assertEqual(record.status_administrasi, "berubah")
            self.assertTrue(record.waktu_pembaruan)
            self.assertIn("100 → 110", record.catatan_revisi_operasional)
            self.assertNotIn("Rahasia Pelanggan", record.catatan_revisi_operasional)
            self.assertNotIn("Alasan privat", record.catatan_revisi_operasional)
        self.assertFalse(self.env["catering.pesanan.dapur"].with_user(self.packing).check_access_rights(
            "read", raise_exception=False,
        ))

    def test_pembatalan_menghapus_acuan_dapur_dan_packing(self):
        self.lain._batalkan_disetujui("Acara dibatalkan")
        for model, role in (("catering.pesanan.dapur", self.dapur), ("catering.rincian.packing", self.packing)):
            self.assertFalse(self.env[model].with_user(role).search([("id", "=", self.lain.id)]))
            self.assertTrue(self.env["catering.pembatalan.operasional"].with_user(role).search([
                ("id", "=", self.lain.id),
            ]))
