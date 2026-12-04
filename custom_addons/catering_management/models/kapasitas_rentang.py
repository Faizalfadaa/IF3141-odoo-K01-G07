"""Pengaturan kapasitas dan metrik dari pesanan Dalaraos."""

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

    pernah_mendekati_batas = fields.Boolean(string="Pernah mencapai ambang", readonly=True, copy=False)
    pernah_penuh = fields.Boolean(string="Pernah penuh", readonly=True, copy=False)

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
                    ("data_contoh", "=", record.data_contoh),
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
        "tanggal_berlaku",
        "mulai_rentang",
        "akhir_rentang",
        "batas_porsi",
        "ambang_peringatan_persen",
        "pesanan_mock_ids.status_administrasi",
        "pesanan_mock_ids.jumlah_porsi_katering",
        "pesanan_mock_ids.detail_ids.nama_menu",
        "pesanan_mock_ids.detail_ids.jumlah_porsi",
    )
    def _compute_metrics(self):
        pesanan_per_rentang = self.env["catering.capacity.service"]._pesanan_per_rentang(self)
        for record in self:
            orders = pesanan_per_rentang[record.id]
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
            ) or _("Belum ada rincian menu pada pesanan aktif.")

    @api.model
    def _cari_slot_operasional(self, tanggal, jam):
        if not tanggal:
            return self.browse()
        return self.sudo().search([
            ("data_contoh", "=", False), ("aktif", "=", True),
            ("tanggal_berlaku", "=", tanggal), ("mulai_rentang", "<=", jam),
            ("akhir_rentang", ">", jam),
        ], limit=1)

    def _catat_puncak(self):
        slots = self.sudo().filtered(lambda slot: slot.aktif and not slot.data_contoh)
        if not slots:
            return
        # Serialisasi pembaruan puncak untuk pesanan yang menyentuh rentang sama.
        self.env.cr.execute(
            "SELECT id FROM catering_capacity_slot WHERE id IN %s ORDER BY id FOR UPDATE",
            [tuple(slots.ids)],
        )
        slots.invalidate_recordset([
            "status_kapasitas", "porsi_terpakai", "jumlah_pesanan_aktif",
            "sisa_kapasitas", "pemanfaatan_persen", "pesan_peringatan", "ringkasan_menu",
            "pernah_mendekati_batas", "pernah_penuh",
        ])
        self.env["catering.pesanan"].invalidate_model(["kapasitas_id", "info_kapasitas"])
        self.env["catering.capacity.summary.wizard"].invalidate_model([
            "jumlah_pesanan_aktif", "total_porsi_aktif", "total_batas_kapasitas",
            "total_sisa_kapasitas", "porsi_tanpa_slot", "pemanfaatan_persen",
            "rekap_menu", "ringkasan_rentang",
        ])
        for slot in slots:
            penuh = slot.status_kapasitas == "penuh"
            ambang = penuh or slot.status_kapasitas == "mendekati_batas"
            if (ambang and not slot.pernah_mendekati_batas) or (penuh and not slot.pernah_penuh):
                super(KapasitasRentang, slot).write({
                    "pernah_mendekati_batas": slot.pernah_mendekati_batas or ambang,
                    "pernah_penuh": slot.pernah_penuh or penuh,
                })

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
        if not self.env.su and any(
            {"data_contoh", "pernah_mendekati_batas", "pernah_penuh"}.intersection(vals)
            for vals in vals_list
        ):
            raise ValidationError(_("Penanda kapasitas diisi oleh sistem."))
        records = super().create(vals_list)
        records._log_configuration_change("dibuat")
        records._catat_puncak()
        return records

    def write(self, vals):
        if {"data_contoh", "pernah_mendekati_batas", "pernah_penuh"}.intersection(vals):
            raise ValidationError(_("Penanda kapasitas diisi oleh sistem."))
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
                snapshot = self._snapshot(record)
                if any(snapshot[field] != before[record.id][field] for field in (
                    "tanggal_berlaku", "mulai_rentang", "akhir_rentang",
                )):
                    super(KapasitasRentang, record).write({
                        "pernah_mendekati_batas": False, "pernah_penuh": False,
                    })
                record._log_configuration_change("diperbarui", before[record.id])
        if before:
            self._catat_puncak()
        return result
