from odoo import fields, models


class AturanPenerimaan(models.Model):
    _name = "catering.aturan.penerimaan"
    _description = "Aturan Penerimaan Pesanan"

    name = fields.Char(string="Pengaturan", required=True)
    hari_sebelum = fields.Integer(string="Hari sebelum penyediaan", default=1, required=True)
    jam_batas = fields.Float(string="Jam terakhir penerimaan (WIB)", default=21.0, required=True)
    kemasan_dus = fields.Boolean(string="Dus tersedia", default=True)
    kemasan_tampah = fields.Boolean(string="Tampah tersedia", default=True)

    _sql_constraints = [
        ("hari_valid", "CHECK(hari_sebelum >= 0)", "Jumlah hari tidak boleh negatif."),
        ("jam_valid", "CHECK(jam_batas >= 0 AND jam_batas < 24)", "Jam harus berada dalam satu hari."),
        ("kemasan_valid", "CHECK(kemasan_dus OR kemasan_tampah)", "Aktifkan minimal satu jenis kemasan."),
    ]
