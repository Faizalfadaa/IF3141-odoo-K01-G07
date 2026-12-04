from odoo import fields, models


class Menu(models.Model):
    _name = "catering.menu"
    _description = "Menu Katering"
    _order = "kelompok_menu, name"

    name = fields.Char(string="Nama Menu", required=True, index=True)
    kelompok_menu = fields.Char(string="Kelompok / Divisi Dapur", required=True, default="Umum")
    aktif = fields.Boolean(default=True)
