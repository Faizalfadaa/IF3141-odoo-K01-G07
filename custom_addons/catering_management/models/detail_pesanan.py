from odoo import api, fields, models, _
from odoo.exceptions import AccessError


# Penulisan baris harus melewati validasi dan riwayat model pesanan.
_EDIT_DARI_PESANAN = object()


class DetailPesanan(models.Model):
    _name = "catering.detail.pesanan"
    _description = "Isi Pesanan Katering"
    _rec_name = "menu_id"

    pesanan_id = fields.Many2one("catering.pesanan", required=True, index=True, ondelete="cascade")
    menu_id = fields.Many2one("catering.menu", string="Menu", required=True, ondelete="restrict")
    jumlah_porsi = fields.Integer(string="Porsi Menu", required=True, default=1)

    _sql_constraints = [
        ("porsi_positif", "CHECK(jumlah_porsi > 0)", "Porsi menu harus berupa bilangan bulat positif."),
        ("menu_unik", "UNIQUE(pesanan_id, menu_id)", "Satu menu hanya boleh muncul satu kali dalam pesanan."),
    ]

    def _periksa_jalur_perubahan(self):
        if self.env.context.get("_edit_detail_pesanan") is not _EDIT_DARI_PESANAN:
            raise AccessError(_("Ubah rincian menu melalui formulir pesanan."))

    @api.model_create_multi
    def create(self, vals_list):
        self._periksa_jalur_perubahan()
        return super().create(vals_list)

    def write(self, vals):
        self._periksa_jalur_perubahan()
        return super().write(vals)

    def unlink(self):
        self._periksa_jalur_perubahan()
        return super().unlink()
