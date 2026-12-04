from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class DetailPesanan(models.Model):
    _name = "catering.detail.pesanan"
    _description = "Detail Pesanan"
    _order = "id"

    _sql_constraints = [
        (
            "detail_menu_unik_per_pesanan",
            "UNIQUE(pesanan_id, menu_id)",
            "Menu yang sama tidak boleh dicatat dua kali dalam satu pesanan.",
        ),
    ]

    id_detail = fields.Char(
        string="ID Detail",
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env["ir.sequence"].next_by_code("catering.detail.pesanan"),
    )
    pesanan_id = fields.Many2one(
        "catering.pesanan",
        string="Pesanan",
        required=True,
        ondelete="cascade",
        index=True,
    )
    menu_id = fields.Many2one(
        "catering.menu",
        string="Menu",
        required=True,
        ondelete="restrict",
        domain=[("aktif", "=", True)],
    )
    jumlah_porsi = fields.Integer(string="Jumlah Porsi", required=True, default=1)

    @api.constrains("jumlah_porsi")
    def _periksa_jumlah_porsi(self):
        for detail in self:
            if detail.jumlah_porsi <= 0:
                raise ValidationError(_("Jumlah porsi setiap menu harus lebih besar dari nol."))

    def ubahJumlah(self, jumlah) -> None:
        if jumlah <= 0:
            raise ValidationError(_("Jumlah porsi setiap menu harus lebih besar dari nol."))
        self.write({"jumlah_porsi": jumlah})

    def getJumlahPorsi(self) -> int:
        self.ensure_one()
        return self.jumlah_porsi