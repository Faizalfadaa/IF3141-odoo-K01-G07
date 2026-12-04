from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.pesanan import jadwal_dari_wib, waktu_wib


@tagged("post_install", "-at_install")
class TestOperasionalDalaraos(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tanggal = waktu_wib(fields.Datetime.now()).date() + timedelta(days=4)
        cls.model = cls.env["catering.pesanan"]
        cls.nasi = cls.env["catering.menu"].create({"name": "Nasi", "kelompok_menu": "Nasi"})
        cls.ayam = cls.env["catering.menu"].create({"name": "Ayam", "kelompok_menu": "Lauk"})
        cls.pelanggan = cls.env["catering.pelanggan"].create({
            "name": "Pelanggan Privat", "nomor_telepon": "081234567890",
        })
        cls.admin, cls.direktur, cls.dapur, cls.packing, cls.kepala = (
            cls.env["res.users"].create({
                "name": "Uji " + role, "login": "uji-" + role,
                "dalaraos_role": role, "dalaraos_password": "TidakUntukLogin01",
            })
            for role in ("admin", "direktur", "dapur", "packing", "kepala_kantor")
        )
        cls.slots = cls.env["catering.capacity.slot"]
        cls.pagi = cls.slots.with_user(cls.direktur).create({
            "tanggal_berlaku": cls.tanggal, "mulai_rentang": 9, "akhir_rentang": 10,
            "batas_porsi": 200, "ambang_peringatan_persen": 80,
        })
        cls.siang = cls.slots.with_user(cls.direktur).create({
            "tanggal_berlaku": cls.tanggal, "mulai_rentang": 11, "akhir_rentang": 12,
            "batas_porsi": 100, "ambang_peringatan_persen": 80,
        })

    def _nilai_pesanan(self, porsi=100, jam=9.5, **tambahan):
        return {
            "pelanggan_id": self.pelanggan.id,
            "tanggal_waktu_penyediaan": jadwal_dari_wib(self.tanggal, jam),
            "jumlah_porsi_katering": porsi,
            "cara_serah": "diantar", "alamat_pengantaran": "Alamat Privat",
            "jenis_kemasan": "dus", "catatan_produksi": "Pisahkan sambal",
            "detail_ids": [
                fields.Command.create({"menu_id": self.nasi.id, "jumlah_porsi": porsi}),
                fields.Command.create({"menu_id": self.ayam.id, "jumlah_porsi": porsi}),
            ],
            **tambahan,
        }

    def _pesanan(self, **nilai):
        return self.model.with_user(self.admin).create(self._nilai_pesanan(**nilai))

    def test_tombol_sesuai_peran_di_tampilan_odoo(self):
        scenarios = [
            (self.admin, "catering.pesanan", "view_pesanan_form", "action_periksa_pesanan", True),
            (self.kepala, "catering.pesanan", "view_pesanan_form", "action_periksa_pesanan", False),
            (self.admin, "catering.capacity.slot", "view_capacity_slot_form", "Ubah Pengaturan", False),
            (self.direktur, "catering.capacity.slot", "view_capacity_slot_form", "Ubah Pengaturan", True),
        ]
        for user, model, view, marker, displayed in scenarios:
            with self.subTest(role=user.dalaraos_role, model=model):
                arch = self.env[model].with_user(user).get_view(
                    view_id=self.env.ref("catering_management." + view).id, view_type="form",
                )["arch"]
                self.assertEqual(marker in arch, displayed)

    def test_alur_pesanan_dan_akses_operasional(self):
        pesanan = self._pesanan()
        dapur = self.env["catering.rekap.dapur"].with_user(self.dapur)
        packing = self.env["catering.rincian.packing"].with_user(self.packing)
        batal = self.env["catering.pembatalan.operasional"]
        self.assertEqual(pesanan.status_administrasi, "draf")
        self.assertEqual(self.pagi.porsi_terpakai, 100)
        self.assertFalse(dapur.search([("tanggal_penyediaan", "=", self.tanggal)]))
        self.assertFalse(packing.search([("name", "=", pesanan.name)]))

        action = pesanan.action_periksa_pesanan()
        dialog = self.env[action["res_model"]].with_user(self.admin).create({"pesanan_id": pesanan.id})
        with self.assertRaises(UserError):
            dialog.action_konfirmasi()
        dialog.diperiksa = True
        dialog.action_konfirmasi()
        self.assertEqual(pesanan.status_administrasi, "terkonfirmasi")
        self.assertEqual(dapur.search_count([("tanggal_penyediaan", "=", self.tanggal)]), 2)
        self.assertIn("Nasi: 100 porsi", packing.search([("name", "=", pesanan.name)]).isi_paket)
        for role in self.dapur | self.packing | self.direktur:
            with self.assertRaises(AccessError):
                pesanan.with_user(role).read(["alamat_pengantaran"])
            with self.assertRaises(AccessError):
                self.pelanggan.with_user(role).read(["nomor_telepon"])
        for role in self.dapur | self.packing | self.direktur:
            with self.assertRaises(AccessError):
                self.env["catering.riwayat.pesanan"].with_user(role).search([])

        pesanan.with_user(self.kepala)._ubah_disetujui({"catatan_produksi": "Tanpa sambal"}, "Koreksi produksi")
        packing.invalidate_model()
        dapur.invalidate_model()
        self.assertEqual(pesanan.status_administrasi, "berubah")
        self.assertEqual(packing.search([("name", "=", pesanan.name)]).status_administrasi, "berubah")
        self.assertTrue(all(dapur.search([("tanggal_penyediaan", "=", self.tanggal)]).mapped("berubah")))
        self.assertEqual(set(pesanan.riwayat_ids.mapped("jenis_tindakan")), {"buat", "konfirmasi", "ubah"})
        pesanan._batalkan_disetujui("Acara dibatalkan")
        self.assertFalse(packing.search([("name", "=", pesanan.name)]))
        self.assertFalse(dapur.search([("tanggal_penyediaan", "=", self.tanggal)]))
        self.assertTrue(batal.with_user(self.dapur).search([("name", "=", pesanan.name)]))
        self.assertTrue(batal.with_user(self.packing).search([("name", "=", pesanan.name)]))
        self.assertEqual(self.pagi.porsi_terpakai, 0)

    def test_ringkasan_periode_dan_riwayat_ambang(self):
        pesanan = self._pesanan(porsi=185)
        self._pesanan(porsi=100, jam=11.5)
        self._pesanan(porsi=20, jam=8)
        self.assertEqual(self.pagi.status_kapasitas, "mendekati_batas")
        self.assertEqual(self.siang.status_kapasitas, "penuh")
        self.assertTrue(self.siang.pernah_penuh)
        wizard = self.env["catering.capacity.summary.wizard"].with_user(self.direktur)
        summary = wizard.create({"tanggal": self.tanggal, "tanggal_akhir": self.tanggal + timedelta(days=1)})
        self.assertEqual(summary.jumlah_pesanan_aktif, 3)
        self.assertEqual(summary.total_porsi_aktif, 305)
        self.assertEqual(summary.total_batas_kapasitas, 300)
        self.assertEqual(summary.total_sisa_kapasitas, 15)
        self.assertEqual(summary.porsi_tanpa_slot, 20)
        self.assertIn("Nasi: 305 porsi", summary.rekap_menu)
        self.assertIn("Pernah penuh", summary.ringkasan_rentang)
        self.assertIn("09:00–10:00", summary.ringkasan_rentang)
        pesanan._ubah_disetujui({
            "tanggal_waktu_penyediaan": jadwal_dari_wib(self.tanggal, 11.5),
        }, "Pindah ke siang")
        self.assertEqual(self.pagi.porsi_terpakai, 0)
        self.assertEqual(self.siang.porsi_terpakai, 285)
        self.assertEqual(self.siang.sisa_kapasitas, -185)
        self.assertTrue(self.pagi.pernah_mendekati_batas)
        self.assertEqual(self.pagi.status_kapasitas, "tersedia")

    def test_jadwal_dan_status_dipagari(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._pesanan(tanggal_waktu_penyediaan=fields.Datetime.now() - timedelta(hours=1))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._pesanan(alamat_pengantaran=False)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._pesanan(detail_ids=[])
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._pesanan(porsi=98.5)
        jadwal_melewati_tenggat = jadwal_dari_wib(waktu_wib(fields.Datetime.now()).date(), 23.98)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._pesanan(tanggal_waktu_penyediaan=jadwal_melewati_tenggat)
        pesanan = self._pesanan(jam=8)
        with self.assertRaises(UserError):
            pesanan.action_periksa_pesanan()
        with self.assertRaises(AccessError):
            pesanan.write({"status_administrasi": "terkonfirmasi"})
        with self.assertRaises(AccessError):
            pesanan.detail_ids.write({"jumlah_porsi": 30})
        with self.assertRaises(AccessError):
            self.pagi.with_user(self.admin).write({"batas_porsi": 1000})

    def test_pencatatan_tiga_tahap_menyimpan_nomor_dan_waktu_wib(self):
        wizard = self.env["catering.catat.wizard"].with_user(self.admin).create({
            "pelanggan_id": self.pelanggan.id, "cara_serah": "diambil",
        })
        wizard.action_menu()
        wizard.write({
            "jumlah_porsi_katering": 80, "jenis_kemasan": "tampah",
            "baris_ids": [fields.Command.create({"menu_id": self.nasi.id, "jumlah_porsi": 80})],
        })
        wizard.action_jadwal()
        wizard.write({"tanggal_penyediaan": self.tanggal, "jam_penyediaan": 9.25})
        action = wizard.action_simpan_draf()
        order = self.model.browse(action["res_id"])
        self.assertTrue(order.name.startswith("DLR/"))
        self.assertEqual(order.dibuat_oleh, self.admin)
        self.assertEqual(order.tanggal_waktu_penyediaan, jadwal_dari_wib(self.tanggal, 9.25))
        self.assertEqual(order.status_administrasi, "draf")
        self.assertEqual(self.pagi.porsi_terpakai, 80)

    def test_kapasitas_baru_ditinjau_sebelum_diterapkan(self):
        wizard = self.env["catering.atur.kapasitas"].with_user(self.direktur).create({
            "tanggal_berlaku": self.tanggal, "mulai_rentang": 13, "akhir_rentang": 14,
            "batas_porsi": 150, "ambang_peringatan_persen": 80,
        })
        with self.assertRaises(UserError):
            wizard.action_simpan()
        wizard.action_tinjau()
        self.assertFalse(self.slots._cari_slot_operasional(self.tanggal, 13.5))
        wizard.action_simpan()
        slot = self.slots._cari_slot_operasional(self.tanggal, 13.5)
        self.assertEqual(slot.batas_porsi, 150)
        self.assertEqual(slot.riwayat_ids.aksi, "dibuat")
        self.assertEqual(slot.riwayat_ids.diubah_oleh, self.direktur)
