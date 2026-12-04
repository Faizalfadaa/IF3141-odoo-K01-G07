from collections import defaultdict

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import format_date


class RingkasanKapasitasWizard(models.TransientModel):
    _name = "catering.capacity.summary.wizard"
    _description = "Ringkasan Pesanan dan Kapasitas"

    tanggal = fields.Date(string="Tanggal Mulai", required=True, default=fields.Date.context_today)
    tanggal_akhir = fields.Date(string="Tanggal Akhir", help="Kosongkan untuk melihat satu hari.")
    jumlah_pesanan_aktif = fields.Integer(string="Pesanan Aktif", compute="_compute_summary")
    total_porsi_aktif = fields.Integer(string="Porsi Aktif", compute="_compute_summary")
    total_batas_kapasitas = fields.Integer(string="Batas Kapasitas Terjadwal", compute="_compute_summary")
    total_sisa_kapasitas = fields.Integer(string="Sisa pada Rentang Terjadwal", compute="_compute_summary")
    porsi_tanpa_slot = fields.Integer(string="Porsi Tanpa Rentang Kapasitas", compute="_compute_summary")
    pemanfaatan_persen = fields.Float(string="Pemanfaatan Rentang Terjadwal (%)", compute="_compute_summary")
    rekap_menu = fields.Text(string="Rekap Porsi per Menu", compute="_compute_summary")
    ringkasan_rentang = fields.Html(string="Beban per Rentang Waktu", compute="_compute_summary")

    def _periode(self):
        self.ensure_one()
        return self.tanggal, self.tanggal_akhir or self.tanggal

    @api.constrains("tanggal", "tanggal_akhir")
    def _validasi_periode(self):
        for wizard in self:
            mulai, selesai = wizard._periode()
            if mulai and selesai and mulai > selesai:
                raise UserError(_("Tanggal akhir harus sama atau setelah tanggal mulai."))

    @api.depends("tanggal", "tanggal_akhir")
    def _compute_summary(self):
        slot_model = self.env["catering.capacity.slot"]
        service = self.env["catering.capacity.service"]
        for wizard in self:
            mulai, selesai = wizard._periode()
            wizard.update({
                "jumlah_pesanan_aktif": 0, "total_porsi_aktif": 0, "total_batas_kapasitas": 0,
                "total_sisa_kapasitas": 0, "porsi_tanpa_slot": 0, "pemanfaatan_persen": 0,
                "rekap_menu": False, "ringkasan_rentang": False,
            })
            if not mulai or not selesai or mulai > selesai:
                continue
            slots = slot_model.search([
                ("tanggal_berlaku", ">=", mulai), ("tanggal_berlaku", "<=", selesai),
                ("aktif", "=", True), ("data_contoh", "=", False),
            ])
            orders = service._pesanan_aktif([
                ("tanggal_penyediaan", ">=", mulai), ("tanggal_penyediaan", "<=", selesai),
            ])
            rekap = defaultdict(int)
            for detail in orders.detail_ids:
                rekap[detail.menu_id.name] += detail.jumlah_porsi
            total = sum(orders.mapped("jumlah_porsi_katering"))
            batas = sum(slots.mapped("batas_porsi"))
            terjadwal = sum(slots.mapped("porsi_terpakai"))
            wizard.update({
                "jumlah_pesanan_aktif": len(orders),
                "total_porsi_aktif": total,
                "total_batas_kapasitas": batas,
                "total_sisa_kapasitas": batas - terjadwal,
                "porsi_tanpa_slot": total - terjadwal,
                "pemanfaatan_persen": terjadwal / batas * 100 if batas else 0,
                "rekap_menu": "\n".join(_("%s: %s porsi", nama, porsi) for nama, porsi in sorted(rekap.items()))
                    or _("Belum ada pesanan aktif."),
                "ringkasan_rentang": wizard._tabel_rentang(slots),
            })

    def _tabel_rentang(self, slots):
        if not slots:
            return _("Belum ada rentang kapasitas aktif pada periode ini.")
        labels = dict(slots._fields["status_kapasitas"]._description_selection(self.env))
        rows = []
        for slot in slots:
            riwayat = _("Pernah penuh") if slot.pernah_penuh else (
                _("Pernah mencapai ambang") if slot.pernah_mendekati_batas else "—"
            )
            pct = slot.pemanfaatan_persen
            warna = {"tersedia": "success", "mendekati_batas": "warning", "penuh": "danger"}[slot.status_kapasitas]
            grafik = Markup(
                '<div class="progress" role="progressbar" aria-valuenow="%s" aria-valuemin="0" aria-valuemax="100">'
                '<div class="progress-bar bg-%s" style="width:%s%%"></div></div> %s%%'
            ) % (min(pct, 100), warna, min(pct, 100), f"{pct:.1f}")
            values = (
                format_date(self.env, slot.tanggal_berlaku),
                "%s–%s" % (slot._format_hour(slot.mulai_rentang), slot._format_hour(slot.akhir_rentang)),
                slot.jumlah_pesanan_aktif, slot.porsi_terpakai, slot.batas_porsi, slot.sisa_kapasitas,
                grafik, labels[slot.status_kapasitas], riwayat,
            )
            rows.append(Markup("<tr>%s</tr>") % Markup("").join(Markup("<td>%s</td>") % val for val in values))
        headers = ("Tanggal", "Rentang WIB", "Pesanan", "Porsi", "Batas", "Sisa", "Pemanfaatan", "Status", "Riwayat")
        return Markup('<table class="table table-sm table-striped"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>') % (
            Markup("").join(Markup("<th>%s</th>") % _(header) for header in headers),
            Markup("").join(rows),
        )

    def action_view_slots(self):
        mulai, selesai = self._periode()
        action = self.env["ir.actions.actions"]._for_xml_id("catering_management.action_capacity_slots")
        action["domain"] = [
            ("data_contoh", "=", False), ("tanggal_berlaku", ">=", mulai), ("tanggal_berlaku", "<=", selesai),
        ]
        return action
