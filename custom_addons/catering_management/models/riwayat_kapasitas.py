"""Audit trail for capacity limit and warning-threshold changes."""

import json

from odoo import api, fields, models


class RiwayatKapasitas(models.Model):
    _name = "catering.capacity.history"
    _description = "Riwayat Pengaturan Kapasitas"
    _order = "create_date desc, id desc"

    kapasitas_id = fields.Many2one(
        "catering.capacity.slot", string="Rentang kapasitas", required=True,
        ondelete="cascade", index=True,
    )
    aksi = fields.Selection(
        [("dibuat", "Dibuat"), ("diperbarui", "Diperbarui")],
        string="Aksi", required=True,
    )
    nilai_sebelum = fields.Text(string="Nilai sebelum")
    nilai_sesudah = fields.Text(string="Nilai sesudah", required=True)
    diubah_oleh = fields.Many2one(
        "res.users", string="Diubah oleh", required=True, ondelete="restrict",
        default=lambda self: self.env.user,
    )
    waktu_perubahan = fields.Datetime(
        string="Waktu perubahan", required=True, default=fields.Datetime.now,
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            for field_name in ("nilai_sebelum", "nilai_sesudah"):
                if isinstance(vals.get(field_name), dict):
                    vals[field_name] = json.dumps(vals[field_name], sort_keys=True, indent=2)
        return super().create(vals_list)

    def ringkasan(self):
        self.ensure_one()
        return "%s — %s — %s" % (
            self.aksi,
            self.kapasitas_id.display_name,
            self.diubah_oleh.display_name,
        )
