from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class AturKapasitas(models.TransientModel):
    _name = "catering.atur.kapasitas"
    _description = "Tinjau Pengaturan Kapasitas"

    kapasitas_id = fields.Many2one("catering.capacity.slot", string="Rentang yang Diubah")
    tanggal_berlaku = fields.Date(required=True, default=fields.Date.context_today)
    mulai_rentang = fields.Float(string="Mulai (WIB)", required=True)
    akhir_rentang = fields.Float(string="Selesai (WIB)", required=True)
    batas_porsi = fields.Integer(string="Batas Kapasitas", required=True, default=100)
    ambang_peringatan_persen = fields.Float(string="Ambang Peringatan (%)", required=True, default=80)
    aktif = fields.Boolean(default=True)
    tahap = fields.Selection([("isi", "Isi Data"), ("tinjau", "Tinjau")], default="isi", required=True)

    _PENGATURAN = ("tanggal_berlaku", "mulai_rentang", "akhir_rentang", "batas_porsi",
                   "ambang_peringatan_persen", "aktif")

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        slot = self.env["catering.capacity.slot"].browse(values.get("kapasitas_id"))
        if slot:
            values.update({field: slot[field] for field in self._PENGATURAN if field in fields_list})
        return values

    @api.onchange("kapasitas_id")
    def _isi_pengaturan(self):
        if self.kapasitas_id:
            self.update({field: self.kapasitas_id[field] for field in self._PENGATURAN})

    def _periksa(self):
        self.ensure_one()
        if self.kapasitas_id.data_contoh:
            raise UserError(_("Pilih rentang kapasitas operasional."))
        if not 0 <= self.mulai_rentang < self.akhir_rentang <= 24:
            raise ValidationError(_("Jam selesai harus setelah jam mulai dan paling lambat pukul 24.00 WIB."))
        if self.batas_porsi <= 0 or not 0 < self.ambang_peringatan_persen <= 100:
            raise ValidationError(_("Batas porsi harus positif dan ambang harus di atas 0% hingga 100%."))
        bentrok = self.env["catering.capacity.slot"].search_count([
            ("id", "!=", self.kapasitas_id.id), ("data_contoh", "=", False),
            ("tanggal_berlaku", "=", self.tanggal_berlaku), ("mulai_rentang", "<", self.akhir_rentang),
            ("akhir_rentang", ">", self.mulai_rentang),
        ])
        if bentrok:
            raise ValidationError(_("Rentang ini bertumpang tindih dengan pengaturan yang sudah ada."))

    def action_tinjau(self):
        self._periksa()
        self.tahap = "tinjau"
        return self._buka()

    def action_kembali(self):
        self.ensure_one()
        self.tahap = "isi"
        return self._buka()

    def _buka(self):
        return {
            "type": "ir.actions.act_window", "name": _("Atur Batas Kapasitas"),
            "res_model": self._name, "res_id": self.id, "view_mode": "form", "target": "new",
        }

    def action_simpan(self):
        self._periksa()
        if self.tahap != "tinjau":
            raise UserError(_("Tinjau pengaturan sebelum menyimpan."))
        nilai = {field: self[field] for field in self._PENGATURAN}
        if self.kapasitas_id:
            slot = self.kapasitas_id
            slot.write(nilai)
        else:
            slot = self.env["catering.capacity.slot"].create(nilai)
        return {
            "type": "ir.actions.act_window", "name": _("Batas Kapasitas Tersimpan"),
            "res_model": slot._name, "res_id": slot.id, "view_mode": "form", "target": "current",
        }
