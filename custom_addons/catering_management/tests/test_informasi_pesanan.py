"""Tes F-07 s.d. F-10: pencarian pesanan, informasi dapur dan packing, penanda perubahan."""

import unittest
from datetime import datetime, time, timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged

from ..models.pesanan_perubahan import FIELD_STATUS, KONTEKS_INTERNAL

FIELD_PESANAN = (
    FIELD_STATUS,
    "tanggal_waktu_penyediaan",
    "jumlah_porsi_katering",
    "cara_serah",
    "jenis_kemasan",
    "catatan_khusus",
    "detail_ids",
    "pelanggan_id",
    "no_pesanan",
)


def _model_pesanan_belum_siap(env):
    """Field kontrak yang belum ada di model pesanan, detail, dan menu."""
    kurang = [f for f in FIELD_PESANAN if f not in env["catering.pesanan"]._fields]
    detail = env["catering.detail.pesanan"]._fields
    kurang += [f"detail.{f}" for f in ("menu_id", "jumlah_porsi") if f not in detail]
    if "kelompok_menu" not in env["catering.menu"]._fields:
        kurang.append("menu.kelompok_menu")
    return kurang


def _field_nama(model):
    return next(f for f in ("nama_menu", "nama", "name") if f in model._fields)


def _nilai_kelompok(model, urutan):
    """Nilai kelompok menu yang sah, baik field Selection maupun Char."""
    field = model._fields["kelompok_menu"]
    if field.type == "selection":
        return field._description_selection(model.env)[urutan][0]
    return ("Nasi", "Lauk")[urutan]


@tagged("post_install", "-at_install")
class TestInformasiPesanan(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        kurang = _model_pesanan_belum_siap(cls.env)
        if kurang:
            raise unittest.SkipTest(
                "F-07 s.d. F-10 menunggu model pesanan; field belum ada: " + ", ".join(kurang)
            )
        Pelanggan = cls.env["catering.pelanggan"]
        cls.rina = Pelanggan.create({_field_nama(Pelanggan): "Ibu Rina Uji"})
        cls.jumi = Pelanggan.create({_field_nama(Pelanggan): "Ibu Jumi Uji"})

        Menu = cls.env["catering.menu"]
        nama_menu = _field_nama(Menu)
        kelompok_a, kelompok_b = _nilai_kelompok(Menu, 0), _nilai_kelompok(Menu, 1)
        cls.nasi = Menu.create({nama_menu: "Nasi Timbel Uji", "kelompok_menu": kelompok_a})
        cls.ayam = Menu.create({nama_menu: "Ayam Bakar Uji", "kelompok_menu": kelompok_b})
        cls.sayur = Menu.create({nama_menu: "Tumis Buncis Uji", "kelompok_menu": kelompok_b})

        cls.tanggal = fields.Date.context_today(cls.env["catering.pesanan"]) + timedelta(days=5)
        cls.p_pagi = cls._buat_pesanan(
            cls.rina, 9, "dus", [(cls.nasi, 100), (cls.ayam, 100)], "terkonfirmasi", "Tidak pedas"
        )
        cls.p_siang = cls._buat_pesanan(cls.jumi, 13, "tampah", [(cls.nasi, 50), (cls.sayur, 50)], "terkonfirmasi")
        cls.p_draf = cls._buat_pesanan(cls.rina, 9, "dus", [(cls.nasi, 30)], "draf")
        cls.p_batal = cls._buat_pesanan(cls.jumi, 10, "dus", [(cls.nasi, 20)], "dibatalkan")
        cls.p_lusa = cls._buat_pesanan(cls.rina, 9, "dus", [(cls.nasi, 10)], "terkonfirmasi", hari=1)
        cls.divisi_lauk = cls.p_pagi.detail_ids.filtered(lambda b: b.menu_id == cls.ayam).divisi_dapur

    @classmethod
    def _buat_pesanan(cls, pelanggan, jam, kemasan, menu, status, catatan=False, hari=0):
        # Jam penyediaan dalam WIB (UTC+7), disimpan Odoo dalam UTC.
        waktu = datetime.combine(cls.tanggal + timedelta(days=hari), time(jam)) - timedelta(hours=7)
        diantar = kemasan == "dus"
        pesanan = cls.env["catering.pesanan"].create(
            {
                "pelanggan_id": pelanggan.id,
                "tanggal_waktu_penyediaan": waktu,
                "jumlah_porsi_katering": max(jumlah for _menu, jumlah in menu),
                "cara_serah": "diantar" if diantar else "diambil",
                "alamat_pengantaran": "Jl. Contoh No. 42, Bandung" if diantar else False,
                "jenis_kemasan": kemasan,
                "catatan_khusus": catatan,
                "detail_ids": [(0, 0, {"menu_id": m.id, "jumlah_porsi": jumlah}) for m, jumlah in menu],
            }
        )
        pesanan.with_context(**{KONTEKS_INTERNAL: True}).write({FIELD_STATUS: status})
        return pesanan

    def _rekap(self, **kwargs):
        rekap = self.env["catering.layanan.informasi"].rekapDapur(self.tanggal, **kwargs)
        return {baris["menu"]: baris for baris in rekap}

    # ----------------------------------------------------------------- F-07
    def test_cari_pesanan_kata_kunci_dan_filter(self):
        Layanan = self.env["catering.layanan.pesanan"]
        hasil = Layanan.cariPesanan({"kata_kunci": "Rina Uji"})
        self.assertEqual(set(hasil.ids), {self.p_pagi.id, self.p_draf.id, self.p_lusa.id})
        self.assertEqual(Layanan.cariPesanan({"kata_kunci": self.p_siang.no_pesanan}), self.p_siang)
        self.assertEqual(Layanan.cariPesanan({"kata_kunci": "Rina Uji", "status": "draf"}), self.p_draf)
        self.assertEqual(Layanan.cariPesanan({"menu_id": self.sayur.id}), self.p_siang)

        sehari = Layanan.cariPesanan({"tanggal": self.tanggal, "kata_kunci": "Uji"})
        self.assertEqual(set(sehari.ids), {self.p_pagi.id, self.p_siang.id, self.p_draf.id, self.p_batal.id})
        waktu = sehari.mapped("tanggal_waktu_penyediaan")
        self.assertEqual(waktu, sorted(waktu), "Hasil harus urut berdasarkan waktu penyediaan.")
        self.assertFalse(Layanan.cariPesanan({"kata_kunci": "Tidak Ada Pesanan Ini"}))

    def test_detail_pesanan_memuat_riwayat_perubahan(self):
        self.p_pagi.ubah({"catatan_khusus": "Sambal dipisah"}, "Permintaan pelanggan")
        self.assertEqual(self.p_pagi.riwayat_ids.jenis_tindakan, "ubah")
        self.assertIn("Sambal dipisah", self.p_pagi.riwayat_ids.ringkasan())

    def test_jadwal_lokal_dihitung_dalam_wib(self):
        self.assertEqual(self.p_pagi.tanggal_penyediaan, self.tanggal)
        self.assertEqual(self.p_pagi.jam_penyediaan, 9.0)
        self.assertEqual(self.p_pagi.rentang_jam, "09.00–10.00 WIB")

    # ----------------------------------------------------------------- F-08
    def test_rekap_dapur_hanya_pesanan_terkonfirmasi_dan_berubah(self):
        rekap = self._rekap()
        self.assertEqual(rekap["Nasi Timbel Uji"]["jumlah_porsi"], 150)  # tanpa Draf, Dibatalkan, hari lain
        self.assertEqual(rekap["Ayam Bakar Uji"]["jumlah_porsi"], 100)
        self.assertEqual(rekap["Tumis Buncis Uji"]["jumlah_porsi"], 50)
        self.assertIn("Tidak pedas", rekap["Ayam Bakar Uji"]["catatan"][0])
        for baris in rekap.values():
            self.assertFalse({"pelanggan", "nomor_telepon", "alamat_pengantaran"} & set(baris))

    def test_rekap_dapur_per_rentang_waktu_dan_divisi(self):
        pagi = self._rekap(waktu=(8.0, 12.0))
        self.assertEqual(set(pagi), {"Nasi Timbel Uji", "Ayam Bakar Uji"})
        self.assertEqual(pagi["Nasi Timbel Uji"]["jumlah_porsi"], 100)
        lauk = self._rekap(divisi=self.divisi_lauk)
        self.assertEqual(set(lauk), {"Ayam Bakar Uji", "Tumis Buncis Uji"})

    # ----------------------------------------------------------------- F-09
    def test_rincian_packing_per_kemasan_tanpa_kontak_pelanggan(self):
        Informasi = self.env["catering.layanan.informasi"]
        semua = Informasi.rincianPacking(self.tanggal)
        self.assertEqual([r["nomor_pesanan"] for r in semua], [self.p_pagi.display_name, self.p_siang.display_name])
        dus = Informasi.rincianPacking(self.tanggal, "dus")
        self.assertEqual(len(dus), 1)
        self.assertEqual(dus[0]["cara_serah"], "diantar")
        self.assertEqual(
            sorted(dus[0]["isi_paket"], key=lambda isi: isi["menu"]),
            [{"menu": "Ayam Bakar Uji", "jumlah_porsi": 100}, {"menu": "Nasi Timbel Uji", "jumlah_porsi": 100}],
        )
        self.assertFalse({"pelanggan", "nomor_telepon", "alamat_pengantaran"} & set(dus[0]))

    # ----------------------------------------------------------------- F-10
    def test_perubahan_pesanan_terkonfirmasi_ditandai_untuk_dapur_dan_packing(self):
        self.assertFalse(self.p_pagi.waktu_pembaruan)
        baris_nasi = self.p_pagi.detail_ids.filtered(lambda b: b.menu_id == self.nasi)
        self.p_pagi.ubah(
            {"jumlah_porsi_katering": 110, "detail_ids": [(1, baris_nasi.id, {"jumlah_porsi": 110})]},
            "Tambah 10 porsi",
        )
        self.assertEqual(self.p_pagi[FIELD_STATUS], "berubah")
        self.assertTrue(self.p_pagi.waktu_pembaruan)
        self.assertIn("Jumlah porsi katering: 100 -> 110", self.p_pagi.catatan_perubahan)

        rekap = self._rekap()
        self.assertEqual(rekap["Nasi Timbel Uji"]["jumlah_porsi"], 160)
        self.assertTrue(rekap["Nasi Timbel Uji"]["ada_perubahan"])
        self.assertFalse(rekap["Tumis Buncis Uji"]["ada_perubahan"])

        packing = self.env["catering.layanan.informasi"].rincianPacking(self.tanggal, "dus")[0]
        self.assertTrue(packing["ada_perubahan"])
        self.assertEqual(packing["catatan_perubahan"], self.p_pagi.catatan_perubahan)

    def test_pembatalan_tidak_lagi_menjadi_acuan_tetapi_riwayat_tetap(self):
        self.p_siang.batalkan("Acara ditunda")
        self.assertNotIn("Tumis Buncis Uji", self._rekap())
        self.assertEqual(len(self.env["catering.layanan.informasi"].rincianPacking(self.tanggal)), 1)
        self.assertEqual(self.p_siang.riwayat_ids.jenis_tindakan, "batal")
        self.assertIn("Dibatalkan", self.p_siang.catatan_perubahan)

    def test_perubahan_pesanan_draf_tidak_ditandai(self):
        self.p_draf.ubah({"jumlah_porsi_katering": 40}, "Koreksi jumlah")
        self.assertEqual(self.p_draf[FIELD_STATUS], "draf")
        self.assertFalse(self.p_draf.waktu_pembaruan)

    # ------------------------------------------------------------ hak akses
    def test_tim_dapur_hanya_melihat_pesanan_acuan(self):
        dapur = self.env["res.users"].create(
            {
                "name": "Dapur Uji",
                "login": "dapur_uji_f08",
                "groups_id": [(6, 0, [self.env.ref("catering_management.group_dalaraos_dapur").id])],
            }
        )
        terlihat = self.env["catering.pesanan"].with_user(dapur).search([])
        self.assertTrue({self.p_pagi.id, self.p_siang.id, self.p_lusa.id} <= set(terlihat.ids))
        self.assertFalse({self.p_draf.id, self.p_batal.id} & set(terlihat.ids))
        baris = self.env["catering.detail.pesanan"].with_user(dapur).search([("menu_id", "=", self.nasi.id)])
        self.assertEqual(baris.pesanan_id, self.p_pagi | self.p_siang | self.p_lusa)
        rekap = self.env["catering.layanan.informasi"].with_user(dapur).rekapDapur(self.tanggal)
        self.assertEqual({r["menu"]: r["jumlah_porsi"] for r in rekap}["Nasi Timbel Uji"], 150)
