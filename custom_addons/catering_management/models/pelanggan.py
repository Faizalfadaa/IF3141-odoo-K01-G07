from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class Pelanggan(models.Model):
    _name = "catering.pelanggan"
    _description = "Pelanggan Katering"
    _order = "name, id"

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
