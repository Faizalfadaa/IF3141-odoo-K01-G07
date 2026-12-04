from odoo import api, fields, models


class Pelanggan(models.Model):
    _name = "catering.pelanggan"
    _description = "Pelanggan"
    _rec_name = "nama"
    _order = "nama"

    _sql_constraints = [
        (
            "pelanggan_nama_telepon_unik",
            "UNIQUE(nama, nomor_telepon)",
            "Pelanggan dengan nama dan nomor telepon tersebut sudah terdaftar.",
        ),
    ]

    id_pelanggan = fields.Char(
        string="ID Pelanggan",
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env["ir.sequence"].next_by_code("catering.pelanggan"),
    )
    nama = fields.Char(string="Nama Pelanggan", required=True, index=True)
    nomor_telepon = fields.Char(string="Nomor Telepon", required=True, index=True)
    pesanan_ids = fields.One2many("catering.pesanan", "pelanggan_id", string="Pesanan")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("nama"):
                vals["nama"] = vals["nama"].strip()
            if vals.get("nomor_telepon"):
                vals["nomor_telepon"] = vals["nomor_telepon"].strip()
        return super().create(vals_list)

    def perbaruiKontak(self, data) -> None:
        self.write(data)