from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class Pelanggan(models.Model):
    _name = "catering.pelanggan"
    _description = "Pelanggan Katering"
    _order = "name, id"

    id_pelanggan = fields.Char(string="ID Pelanggan", readonly=True, copy=False, index=True)
    name = fields.Char(string="Nama Pelanggan", required=True, index=True)
    nomor_telepon = fields.Char(string="Nomor Telepon", required=True)

    @api.constrains("name", "nomor_telepon")
    def _periksa_kontak(self):
        for pelanggan in self:
            telepon = (pelanggan.nomor_telepon or "").strip()
            digit = "".join(karakter for karakter in telepon if karakter.isascii() and karakter.isdigit())
            if not (pelanggan.name or "").strip():
                raise ValidationError(_("Isi nama pelanggan."))
            if not 7 <= len(digit) <= 16 or any(
                karakter not in "0123456789+(). -"
                for karakter in telepon
            ):
                raise ValidationError(_("Isi nomor telepon pelanggan dengan 7 sampai 16 digit."))

    _sql_constraints = [
        ("kode_unik", "UNIQUE(id_pelanggan)", "Kode referensi harus unik."),
        ("data_unik", "UNIQUE(name, nomor_telepon)", "Pelanggan dengan nama dan nomor ini sudah terdaftar."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([
            dict(self._rapikan(vals), id_pelanggan=self.env["ir.sequence"].next_by_code("catering.pelanggan"))
            for vals in vals_list
        ])

    def write(self, vals):
        if "id_pelanggan" in vals:
            raise ValidationError(_("Kode referensi diisi oleh sistem."))
        return super().write(self._rapikan(vals))

    @staticmethod
    def _rapikan(vals):
        values = dict(vals)
        for key in ('name', 'nomor_telepon'):
            if isinstance(values.get(key), str):
                values[key] = values[key].strip()
        return values
