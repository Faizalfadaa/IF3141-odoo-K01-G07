"""F-06: dialog Batalkan Pesanan (UC-06)."""

from odoo import _, fields, models


class BatalPesananWizard(models.TransientModel):
    _name = "catering.batal.pesanan.wizard"
    _description = "Batalkan Pesanan"

    pesanan_id = fields.Many2one("catering.pesanan", required=True, readonly=True, ondelete="cascade")
    alasan = fields.Text(string="Alasan Pembatalan", required=True)

    def action_batalkan(self):
        self.ensure_one()
        self.pesanan_id._batalkan_disetujui(self.alasan)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Pesanan dibatalkan"),
                "message": _(
                    "Pesanan %s dibatalkan. Data dan riwayatnya tetap tersimpan.", self.pesanan_id.display_name
                ),
                "type": "warning",
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }
