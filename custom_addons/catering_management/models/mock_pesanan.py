"""Explicitly isolated demo orders used until the group order model is ready."""

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PesananMock(models.Model):
    _name = "catering.capacity.mock.order"
    _description = "Pesanan Mock Kapasitas (Demo)"
    _order = "kapasitas_id, name"

    _sql_constraints = [
        (
            "mock_order_portions_positive",
            "CHECK(jumlah_porsi_katering > 0)",
            "Jumlah porsi katering harus lebih besar dari nol.",
        ),
        ("mock_order_name_unique", "UNIQUE(name)", "Referensi pesanan mock harus unik."),
    ]

    name = fields.Char(string="Referensi mock", required=True, index=True)
    kapasitas_id = fields.Many2one(
        "catering.capacity.slot", string="Rentang waktu", required=True,
        ondelete="cascade", index=True,
    )
    jumlah_porsi_katering = fields.Integer(
        string="Porsi katering", required=True,
    )
    status_administrasi = fields.Selection(
        [
            ("draf", "Draf"),
            ("terkonfirmasi", "Terkonfirmasi"),
            ("berubah", "Berubah"),
            ("dibatalkan", "Dibatalkan"),
        ],
        string="Status pesanan",
        required=True,
        default="draf",
        index=True,
    )
    detail_ids = fields.One2many(
        "catering.capacity.mock.order.line", "pesanan_id", string="Rincian menu mock",
    )
    data_contoh = fields.Boolean(string="Data contoh", default=False, readonly=True)

    @api.constrains("jumlah_porsi_katering")
    def _check_portions_positive(self):
        for record in self:
            if record.jumlah_porsi_katering <= 0:
                raise ValidationError(_("Jumlah porsi katering harus lebih besar dari nol."))


class PesananMockLine(models.Model):
    _name = "catering.capacity.mock.order.line"
    _description = "Rincian Menu Pesanan Mock"
    _order = "nama_menu"

    _sql_constraints = [
        (
            "mock_line_portions_positive",
            "CHECK(jumlah_porsi > 0)",
            "Jumlah porsi pada rincian menu harus lebih besar dari nol.",
        ),
    ]

    pesanan_id = fields.Many2one(
        "catering.capacity.mock.order", string="Pesanan mock", required=True,
        ondelete="cascade", index=True,
    )
    nama_menu = fields.Char(string="Nama menu", required=True)
    jumlah_porsi = fields.Integer(string="Porsi komponen menu", required=True)

    @api.constrains("jumlah_porsi")
    def _check_portions_positive(self):
        for record in self:
            if record.jumlah_porsi <= 0:
                raise ValidationError(_("Jumlah porsi pada rincian menu harus lebih besar dari nol."))
