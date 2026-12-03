"""Operational summary wizard and opt-in sample dataset loader."""

from odoo import api, fields, models, _, Command
from odoo.exceptions import UserError


class RingkasanKapasitasWizard(models.TransientModel):
    _name = "catering.capacity.summary.wizard"
    _description = "Ringkasan Pesanan dan Kapasitas (Mock)"

    tanggal = fields.Date(
        string="Tanggal penyediaan", required=True,
        default=fields.Date.context_today,
    )
    kapasitas_ids = fields.Many2many(
        "catering.capacity.slot", compute="_compute_slots", string="Rentang waktu",
    )
    jumlah_pesanan_aktif = fields.Integer(string="Pesanan aktif", compute="_compute_summary")
    total_porsi_aktif = fields.Integer(string="Total porsi aktif", compute="_compute_summary")
    total_batas_kapasitas = fields.Integer(string="Total kapasitas", compute="_compute_summary")
    total_sisa_kapasitas = fields.Integer(string="Total sisa kapasitas", compute="_compute_summary")
    pemanfaatan_persen = fields.Float(string="Pemanfaatan kapasitas (%)", compute="_compute_summary")
    rekap_menu = fields.Text(string="Rekap porsi per menu", compute="_compute_summary")
    sumber_data = fields.Char(string="Sumber data", default="MOCK — hanya data demonstrasi", readonly=True)

    @api.depends("tanggal")
    def _compute_slots(self):
        capacity_model = self.env["catering.capacity.slot"]
        for wizard in self:
            wizard.kapasitas_ids = capacity_model.search(
                [("tanggal_berlaku", "=", wizard.tanggal), ("aktif", "=", True)],
                order="mulai_rentang",
            ) if wizard.tanggal else capacity_model.browse()

    @api.depends(
        "tanggal",
        "kapasitas_ids.jumlah_pesanan_aktif",
        "kapasitas_ids.porsi_terpakai",
        "kapasitas_ids.batas_porsi",
        "kapasitas_ids.pesanan_mock_ids.status_administrasi",
        "kapasitas_ids.pesanan_mock_ids.jumlah_porsi_katering",
        "kapasitas_ids.pesanan_mock_ids.detail_ids.nama_menu",
        "kapasitas_ids.pesanan_mock_ids.detail_ids.jumlah_porsi",
    )
    def _compute_summary(self):
        capacity_model = self.env["catering.capacity.slot"]
        order_service = self.env["catering.capacity.service"]
        for wizard in self:
            slots = capacity_model.search(
                [("tanggal_berlaku", "=", wizard.tanggal), ("aktif", "=", True)],
                order="mulai_rentang",
            ) if wizard.tanggal else capacity_model.browse()
            active_order_count = 0
            used_portions = 0
            total_capacity = 0
            menu_totals = {}
            for slot in slots:
                orders = order_service.get_active_order_data(slot)
                active_order_count += len(orders)
                used_portions += sum(order["jumlah_porsi"] for order in orders)
                total_capacity += slot.batas_porsi
                for order in orders:
                    for line in order["detail"]:
                        menu_totals[line["nama_menu"]] = (
                            menu_totals.get(line["nama_menu"], 0) + line["jumlah_porsi"]
                        )
            wizard.jumlah_pesanan_aktif = active_order_count
            wizard.total_porsi_aktif = used_portions
            wizard.total_batas_kapasitas = total_capacity
            wizard.total_sisa_kapasitas = total_capacity - used_portions
            wizard.pemanfaatan_persen = (
                used_portions / total_capacity * 100.0 if total_capacity else 0.0
            )
            wizard.rekap_menu = "\n".join(
                "%s: %s porsi" % (menu, menu_totals[menu])
                for menu in sorted(menu_totals)
            ) or _("Belum ada rincian menu pada data mock aktif.")

    def action_view_slots(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Kapasitas tanggal terpilih"),
            "res_model": "catering.capacity.slot",
            "view_mode": "tree,form",
            "domain": [("tanggal_berlaku", "=", self.tanggal)],
            "context": {"default_tanggal_berlaku": self.tanggal},
        }

    def action_load_mock_data(self):
        self.ensure_one()
        if not self.tanggal:
            raise UserError(_("Pilih tanggal sebelum membuat data mock."))

        capacity_model = self.env["catering.capacity.slot"]
        existing = capacity_model.search([("tanggal_berlaku", "=", self.tanggal)])
        if existing:
            if existing.filtered("data_contoh"):
                return self.action_view_slots()
            raise UserError(
                _("Tanggal ini sudah memiliki kapasitas. Pilih tanggal kosong untuk membuat data mock.")
            )

        date_code = fields.Date.to_string(self.tanggal).replace("-", "")
        slots = capacity_model.create(
            [
                {
                    "tanggal_berlaku": self.tanggal,
                    "mulai_rentang": 9.0,
                    "akhir_rentang": 10.0,
                    "batas_porsi": 200,
                    "ambang_peringatan_persen": 80.0,
                    "data_contoh": True,
                },
                {
                    "tanggal_berlaku": self.tanggal,
                    "mulai_rentang": 11.0,
                    "akhir_rentang": 12.0,
                    "batas_porsi": 150,
                    "ambang_peringatan_persen": 80.0,
                    "data_contoh": True,
                },
                {
                    "tanggal_berlaku": self.tanggal,
                    "mulai_rentang": 13.0,
                    "akhir_rentang": 14.0,
                    "batas_porsi": 100,
                    "ambang_peringatan_persen": 80.0,
                    "data_contoh": True,
                },
            ]
        )
        slot_morning, slot_noon, slot_afternoon = slots
        order_model = self.env["catering.capacity.mock.order"]

        def order(reference, slot, portions, state, menu_lines):
            order_model.create(
                {
                    "name": "MOCK-%s-%s" % (date_code, reference),
                    "kapasitas_id": slot.id,
                    "jumlah_porsi_katering": portions,
                    "status_administrasi": state,
                    "data_contoh": True,
                    "detail_ids": [
                        Command.create({"nama_menu": menu, "jumlah_porsi": quantity})
                        for menu, quantity in menu_lines
                    ],
                }
            )

        order("01-A", slot_morning, 100, "terkonfirmasi", [("Nasi", 100), ("Ayam", 100), ("Sayur", 100)])
        order("01-B", slot_morning, 60, "draf", [("Nasi", 60), ("Ayam", 60)])
        order("01-C", slot_morning, 25, "berubah", [("Nasi", 25), ("Sayur", 25)])
        order("01-D", slot_morning, 30, "dibatalkan", [("Nasi", 30), ("Ayam", 30)])
        order("02-A", slot_noon, 90, "terkonfirmasi", [("Nasi", 90), ("Daging", 90), ("Sayur", 90)])
        order("03-A", slot_afternoon, 80, "terkonfirmasi", [("Nasi", 80), ("Ayam", 80)])
        order("03-B", slot_afternoon, 20, "draf", [("Nasi", 20), ("Gorengan", 20)])

        return self.action_view_slots()
