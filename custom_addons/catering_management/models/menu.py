from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class Menu(models.Model):
    _name = "catering.menu"
    _description = "Menu Katering"
    _order = "kelompok_menu, name"

    id_menu = fields.Char(string="ID Menu", readonly=True, copy=False, index=True)
    name = fields.Char(string="Nama Menu", required=True, index=True)
    kelompok_menu = fields.Char(string="Kelompok / Divisi Dapur", required=True, default="Umum")
    aktif = fields.Boolean(default=True)

    _sql_constraints = [
        ("kode_unik", "UNIQUE(id_menu)", "Kode referensi harus unik."),
        ("data_unik", "UNIQUE(name)", "Nama menu sudah terdaftar."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([
            dict(self._rapikan(vals), id_menu=self.env["ir.sequence"].next_by_code("catering.menu"))
            for vals in vals_list
        ])

    def write(self, vals):
        if "id_menu" in vals:
            raise ValidationError(_("Kode referensi diisi oleh sistem."))
        return super().write(self._rapikan(vals))

    @staticmethod
    def _rapikan(vals):
        values = dict(vals)
        for key in ('name', 'kelompok_menu'):
            if isinstance(values.get(key), str):
                values[key] = values[key].strip()
        return values
