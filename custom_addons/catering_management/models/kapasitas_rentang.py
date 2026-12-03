"""Capacity configuration and live mock metrics for the temporary demo."""

from math import ceil

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class KapasitasRentang(models.Model):
    _name = "catering.capacity.slot"
    _description = "Kapasitas Pesanan per Rentang Waktu"
    _order = "tanggal_berlaku, mulai_rentang"
    _rec_name = "name"

    _sql_constraints = [
        (
            "capacity_positive",
            "CHECK(batas_porsi > 0)",
            "Batas kapasitas harus lebih besar dari nol.",
        ),
        (
            "warning_percent_valid",
            "CHECK(ambang_peringatan_persen > 0 AND ambang_peringatan_persen <= 100)",
            "Ambang peringatan harus lebih besar dari 0% dan paling tinggi 100%.",
        ),
        (
            "slot_time_valid",
            "CHECK(mulai_rentang >= 0 AND mulai_rentang < akhir_rentang AND akhir_rentang <= 24)",
            "Rentang waktu harus valid dan waktu akhir harus setelah waktu mulai.",
        ),
    ]

    name = fields.Char(compute="_compute_name", store=True)
    tanggal_berlaku = fields.Date(
        string="Tanggal berlaku", required=True, index=True,
        default=fields.Date.context_today,
    )
    mulai_rentang = fields.Float(
        string="Mulai", required=True, help="Jam dalam format 24 jam, misalnya 9.5 untuk 09.30.",
    )
    akhir_rentang = fields.Float(
        string="Selesai", required=True, help="Jam dalam format 24 jam, misalnya 10.5 untuk 10.30.",
    )
    batas_porsi = fields.Integer(string="Batas kapasitas (porsi)", required=True, default=100)
    ambang_peringatan_persen = fields.Float(
        string="Ambang peringatan (%)", required=True, default=80.0,
    )
    aktif = fields.Boolean(default=True)
    data_contoh = fields.Boolean(string="Data contoh", default=False, readonly=True)

    jumlah_pesanan_aktif = fields.Integer(
        string="Pesanan aktif", compute="_compute_metrics",
    )
    porsi_terpakai = fields.Integer(string="Porsi terpakai", compute="_compute_metrics")
    sisa_kapasitas = fields.Integer(string="Sisa kapasitas", compute="_compute_metrics")
    pemanfaatan_persen = fields.Float(string="Pemanfaatan (%)", compute="_compute_metrics")
    status_kapasitas = fields.Selection(
        [
            ("tersedia", "Tersedia"),
            ("mendekati_batas", "Mendekati Batas"),
            ("penuh", "Penuh"),
        ],
        string="Status kapasitas",
        compute="_compute_metrics",
    )
    pesan_peringatan = fields.Char(string="Peringatan", compute="_compute_metrics")
    ringkasan_menu = fields.Text(string="Rekap porsi per menu", compute="_compute_metrics")
    pesanan_mock_ids = fields.One2many(
        "catering.capacity.mock.order", "kapasitas_id", string="Pesanan mock",
    )
    riwayat_ids = fields.One2many(
        "catering.capacity.history", "kapasitas_id", string="Riwayat pengaturan",
    )

    @api.depends("tanggal_berlaku", "mulai_rentang", "akhir_rentang")
    def _compute_name(self):
        for record in self:
            date_label = fields.Date.to_string(record.tanggal_berlaku) if record.tanggal_berlaku else ""
            record.name = "%s · %s–%s" % (
                date_label,
                record._format_hour(record.mulai_rentang),
                record._format_hour(record.akhir_rentang),
            )

    @staticmethod
    def _format_hour(value):
        minutes = int(round((value or 0.0) * 60))
        return "%02d:%02d" % (minutes // 60, minutes % 60)

    @api.constrains("tanggal_berlaku", "mulai_rentang", "akhir_rentang")
    def _check_overlapping_slots(self):
        for record in self:
            if not record.tanggal_berlaku or record.mulai_rentang >= record.akhir_rentang:
                continue
            overlapping = self.search(
                [
                    ("id", "!=", record.id),
                    ("tanggal_berlaku", "=", record.tanggal_berlaku),
                    ("mulai_rentang", "<", record.akhir_rentang),
                    ("akhir_rentang", ">", record.mulai_rentang),
                ],
                limit=1,
            )
            if overlapping:
                raise ValidationError(
                    _("Rentang waktu ini bertumpang tindih dengan kapasitas %(slot)s.", slot=overlapping.display_name)
                )

    @api.depends(
        "batas_porsi",
        "ambang_peringatan_persen",
        "pesanan_mock_ids.status_administrasi",
        "pesanan_mock_ids.jumlah_porsi_katering",
        "pesanan_mock_ids.detail_ids.nama_menu",
        "pesanan_mock_ids.detail_ids.jumlah_porsi",
    )
    def _compute_metrics(self):
        service = self.env["catering.capacity.service"]
        for record in self:
            orders = service.get_active_order_data(record)
            used = sum(order["jumlah_porsi"] for order in orders)
            limit = record.batas_porsi or 0
            threshold = ceil(limit * (record.ambang_peringatan_persen or 0.0) / 100.0)

            menu_totals = {}
            for order in orders:
                for line in order["detail"]:
                    menu_totals[line["nama_menu"]] = (
                        menu_totals.get(line["nama_menu"], 0) + line["jumlah_porsi"]
                    )

            record.jumlah_pesanan_aktif = len(orders)
            record.porsi_terpakai = used
            record.sisa_kapasitas = limit - used
            record.pemanfaatan_persen = (used / limit * 100.0) if limit else 0.0
            if used >= limit and limit:
                record.status_kapasitas = "penuh"
                record.pesan_peringatan = _("Penuh — pertimbangkan rentang waktu lain.")
            elif used >= threshold and used:
                record.status_kapasitas = "mendekati_batas"
                record.pesan_peringatan = _("Mendekati batas — periksa sisa kapasitas.")
            else:
                record.status_kapasitas = "tersedia"
                record.pesan_peringatan = _("Kapasitas masih tersedia.")
            record.ringkasan_menu = "\n".join(
                "%s: %s porsi" % (menu, menu_totals[menu])
                for menu in sorted(menu_totals)
            ) or _("Belum ada rincian menu pada data mock aktif.")

    @staticmethod
    def _snapshot(record):
        return {
            "tanggal_berlaku": fields.Date.to_string(record.tanggal_berlaku),
            "mulai_rentang": record.mulai_rentang,
            "akhir_rentang": record.akhir_rentang,
            "batas_porsi": record.batas_porsi,
            "ambang_peringatan_persen": record.ambang_peringatan_persen,
            "aktif": record.aktif,
        }

    def _log_configuration_change(self, action, before_values=None):
        for record in self:
            self.env["catering.capacity.history"].sudo().create(
                {
                    "kapasitas_id": record.id,
                    "aksi": action,
                    "nilai_sebelum": before_values or {},
                    "nilai_sesudah": self._snapshot(record),
                    "diubah_oleh": self.env.user.id,
                }
            )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._log_configuration_change("dibuat")
        return records

    def write(self, vals):
        tracked_fields = {
            "tanggal_berlaku", "mulai_rentang", "akhir_rentang", "batas_porsi",
            "ambang_peringatan_persen", "aktif",
        }
        before = {
            record.id: self._snapshot(record)
            for record in self
        } if tracked_fields.intersection(vals) else {}
        result = super().write(vals)
        if before:
            for record in self:
                record._log_configuration_change("diperbarui", before[record.id])
        return result
