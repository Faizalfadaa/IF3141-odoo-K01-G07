from odoo import _, fields, models
from odoo.exceptions import UserError, ValidationError

from .pesanan import CARA_SERAH, JENIS_KEMASAN, jadwal_dari_wib


class CatatPesanan(models.TransientModel):
    _name = "catering.catat.wizard"
    _description = "Catat Pesanan Baru"

    tahap = fields.Selection([("pelanggan", "Pelanggan"), ("menu", "Menu"), ("jadwal", "Jadwal")],
                             default="pelanggan", required=True)
    pelanggan_id = fields.Many2one("catering.pelanggan", string="Pelanggan")
    cara_serah = fields.Selection(CARA_SERAH, string="Cara Penerimaan", default="diambil")
    alamat_pengantaran = fields.Text()
    jumlah_porsi_katering = fields.Integer(string="Porsi Katering")
    jenis_kemasan = fields.Selection(JENIS_KEMASAN)
    baris_ids = fields.One2many("catering.catat.wizard.baris", "wizard_id", string="Daftar Menu")
    tanggal_penyediaan = fields.Date(string="Tanggal Penyediaan")
    jam_penyediaan = fields.Float(string="Jam Penyediaan (WIB)")
    catatan_khusus = fields.Text(string="Catatan Pesanan")
    catatan_produksi = fields.Text()
    catatan_packing = fields.Text()

    def _buka_tahap(self, tahap):
        self.ensure_one()
        self.tahap = tahap
        return {
            "type": "ir.actions.act_window", "name": _("Catat Pesanan Baru"),
            "res_model": self._name, "res_id": self.id, "view_mode": "form", "target": "new",
        }

    def _periksa_pelanggan(self):
        if not self.pelanggan_id or not self.cara_serah:
            raise ValidationError(_("Pilih pelanggan dan cara penerimaan."))
        if self.cara_serah == "diantar" and not (self.alamat_pengantaran or "").strip():
            raise ValidationError(_("Isi alamat pengantaran."))

    def _periksa_menu(self):
        if not self.baris_ids or self.jumlah_porsi_katering <= 0 or not self.jenis_kemasan:
            raise ValidationError(_("Isi daftar menu, porsi katering positif, dan jenis kemasan."))
        if any(baris.jumlah_porsi <= 0 or not baris.menu_id.aktif for baris in self.baris_ids):
            raise ValidationError(_("Setiap menu harus aktif dan memiliki jumlah porsi positif."))
        if len(self.baris_ids.menu_id) != len(self.baris_ids):
            raise ValidationError(_("Setiap menu hanya boleh dipilih satu kali."))
        aturan = self.env.ref("catering_management.aturan_penerimaan_default").sudo()
        if not aturan["kemasan_" + self.jenis_kemasan]:
            raise ValidationError(_("Jenis kemasan ini sedang tidak tersedia."))

    def action_menu(self):
        self.ensure_one()
        self._periksa_pelanggan()
        return self._buka_tahap("menu")

    def action_jadwal(self):
        self.ensure_one()
        self._periksa_menu()
        return self._buka_tahap("jadwal")

    def action_kembali(self):
        self.ensure_one()
        return self._buka_tahap("menu" if self.tahap == "jadwal" else "pelanggan")

    def action_simpan_draf(self):
        self.ensure_one()
        if self.tahap != "jadwal":
            raise UserError(_("Lengkapi data sampai tahap Jadwal."))
        self._periksa_pelanggan()
        self._periksa_menu()
        if not self.tanggal_penyediaan or not 0 <= round(self.jam_penyediaan * 60) < 1440:
            raise ValidationError(_("Isi tanggal dan jam penyediaan yang valid."))
        pesanan = self.env["catering.pesanan"].create({
            "pelanggan_id": self.pelanggan_id.id,
            "cara_serah": self.cara_serah,
            "alamat_pengantaran": self.alamat_pengantaran if self.cara_serah == "diantar" else False,
            "jumlah_porsi_katering": self.jumlah_porsi_katering,
            "jenis_kemasan": self.jenis_kemasan,
            "tanggal_waktu_penyediaan": jadwal_dari_wib(self.tanggal_penyediaan, self.jam_penyediaan),
            "catatan_khusus": self.catatan_khusus,
            "catatan_produksi": self.catatan_produksi,
            "catatan_packing": self.catatan_packing,
            "detail_ids": [
                fields.Command.create({"menu_id": line.menu_id.id, "jumlah_porsi": line.jumlah_porsi})
                for line in self.baris_ids
            ],
        })
        self.unlink()
        return pesanan._buka_form()


class BarisCatatPesanan(models.TransientModel):
    _name = "catering.catat.wizard.baris"
    _description = "Baris Menu Catat Pesanan"

    wizard_id = fields.Many2one("catering.catat.wizard", required=True, ondelete="cascade")
    menu_id = fields.Many2one("catering.menu", required=True, domain=[("aktif", "=", True)])
    jumlah_porsi = fields.Integer(string="Porsi Menu", required=True, default=1)


class KonfirmasiPesanan(models.TransientModel):
    _name = "catering.konfirmasi.wizard"
    _description = "Periksa dan Konfirmasi Pesanan"

    pesanan_id = fields.Many2one("catering.pesanan", required=True, readonly=True, ondelete="cascade")
    info_kapasitas = fields.Char(related="pesanan_id.info_kapasitas")
    diperiksa = fields.Boolean(string="Kapasitas telah diperiksa dan pelanggan sudah menyetujui")

    def action_konfirmasi(self):
        self.ensure_one()
        if not self.diperiksa:
            raise UserError(_("Periksa kapasitas dan pastikan pelanggan menyetujui rincian pesanan."))
        pesanan = self.pesanan_id
        buka_pesanan = pesanan._konfirmasi()
        self.unlink()
        return {
            "type": "ir.actions.client", "tag": "display_notification",
            "params": {
                "title": _("Pesanan Terkonfirmasi"),
                "message": _("%s telah tersedia untuk Tim Dapur dan Tim Packing.", pesanan.name),
                "type": "success", "next": buka_pesanan,
            },
        }
