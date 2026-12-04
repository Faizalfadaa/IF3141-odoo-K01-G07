"""F-06: riwayat perubahan dan pembatalan pesanan (FR-06, UC-06)."""

from odoo import api, fields, models

JENIS_TINDAKAN = [
    ("buat", "Dibuat"),
    ("konfirmasi", "Dikonfirmasi"),
    ("ubah", "Diubah"),
    ("batal", "Dibatalkan"),
]


class RiwayatPesanan(models.Model):
    _name = "catering.riwayat.pesanan"
    _description = "Riwayat Perubahan Pesanan"
    _order = "waktu_perubahan desc, id desc"

    pesanan_id = fields.Many2one(
        "catering.pesanan", string="Pesanan", required=True, ondelete="cascade", index=True
    )
    waktu_perubahan = fields.Datetime(
        string="Waktu Perubahan", default=fields.Datetime.now, required=True, readonly=True
    )
    jenis_tindakan = fields.Selection(JENIS_TINDAKAN, string="Tindakan", required=True, readonly=True)
    data_sebelum = fields.Json(string="Data Sebelum", readonly=True)
    data_sesudah = fields.Json(string="Data Sesudah", readonly=True)
    alasan = fields.Text(string="Alasan", readonly=True)
    dicatat_oleh = fields.Many2one(
        "res.users", string="Dicatat Oleh", default=lambda self: self.env.user, readonly=True
    )
    ringkasan_perubahan = fields.Text(string="Ringkasan", compute="_compute_ringkasan_perubahan")

    @api.depends("data_sebelum", "data_sesudah", "jenis_tindakan")
    def _compute_ringkasan_perubahan(self):
        for rec in self:
            rec.ringkasan_perubahan = rec.ringkasan()

    def ringkasan(self):
        """Baris "Data: sebelum -> sesudah" untuk setiap nilai yang berbeda."""
        self.ensure_one()
        sebelum = self.data_sebelum or {}
        sesudah = self.data_sesudah or {}
        baris = [
            f"{kunci}: {sebelum.get(kunci) or '-'} -> {nilai or '-'}"
            for kunci, nilai in sesudah.items()
            if sebelum.get(kunci) != nilai
        ]
        return "\n".join(baris) or dict(JENIS_TINDAKAN).get(self.jenis_tindakan, "")
