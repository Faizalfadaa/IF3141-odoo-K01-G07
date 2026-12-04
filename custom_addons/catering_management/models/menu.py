from odoo import api, fields, models


class Menu(models.Model):
    _name = "catering.menu"
    _description = "Menu"
    _rec_name = "nama_menu"
    _order = "kelompok_menu, nama_menu"

    _sql_constraints = [
        ("menu_nama_unik", "UNIQUE(nama_menu)", "Nama menu sudah terdaftar."),
    ]

    id_menu = fields.Char(
        string="ID Menu",
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env["ir.sequence"].next_by_code("catering.menu"),
    )
    nama_menu = fields.Char(string="Nama Menu", required=True, index=True)
    kelompok_menu = fields.Char(
        string="Kelompok Menu",
        required=True,
        help="Contoh: nasi, sayuran, ayam, daging, atau gorengan.",
    )
    aktif = fields.Boolean(string="Aktif", default=True)
    detail_pesanan_ids = fields.One2many(
        "catering.detail.pesanan", "menu_id", string="Rincian Pesanan"
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("nama_menu"):
                vals["nama_menu"] = vals["nama_menu"].strip()
            if vals.get("kelompok_menu"):
                vals["kelompok_menu"] = vals["kelompok_menu"].strip()
        return super().create(vals_list)

    def perbaruiData(self, data) -> None:
        self.write(data)
