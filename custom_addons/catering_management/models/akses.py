from odoo import api, fields, models

from .pesanan import waktu_wib


class LogAkses(models.Model):
    _name = "catering.log.akses"
    _description = "Log Akses"
    _order = "id desc"

    username_input = fields.Char("Username Diinput")
    user_id = fields.Many2one("res.users", string="Pengguna")
    hasil = fields.Selection([("berhasil", "Berhasil"), ("gagal", "Gagal")])
    waktu = fields.Datetime("Waktu Percobaan", default=fields.Datetime.now)


class Beranda(models.TransientModel):
    _name = "catering.beranda"
    _description = "Beranda"

    nama = fields.Char(readonly=True)
    peran = fields.Selection(
        selection=lambda self: self.env["res.users"]._fields["dalaraos_role"].selection,
        readonly=True,
    )

    pesanan_hari_ini = fields.Integer(string="Pesanan Aktif Hari Ini", compute="_compute_ringkasan_admin")
    porsi_hari_ini = fields.Integer(string="Porsi Katering Hari Ini", compute="_compute_ringkasan_admin")

    @api.depends_context("uid")
    def _compute_ringkasan_admin(self):
        orders = self.env["catering.pesanan"]
        if self.env.user.has_group("catering_management.group_dalaraos_admin"):
            orders = self.env["catering.capacity.service"]._pesanan_aktif([
                ("tanggal_penyediaan", "=", waktu_wib(fields.Datetime.now()).date()),
            ])
        for record in self:
            record.pesanan_hari_ini = len(orders)
            record.porsi_hari_ini = sum(orders.mapped("jumlah_porsi_katering"))

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        res.update(nama=self.env.user.name, peran=self.env.user.dalaraos_role)
        return res

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = "Beranda"

    @api.model
    def action_buka(self):
        return {
            "type": "ir.actions.act_window",
            "name": "Beranda",
            "res_model": self._name,
            "res_id": self.create({}).id,
            "view_mode": "form",
            "target": "main",
        }

class NonaktifWizard(models.TransientModel):
    _name = "catering.nonaktif.wizard"
    _description = "Konfirmasi Nonaktifkan Akun"

    user_id = fields.Many2one("res.users", string="Pengguna", required=True, readonly=True)

    def action_ya(self):
        self.user_id.sudo(False).nonaktifkan()
        return {"type": "ir.actions.act_window_close"}


class SandiWizard(models.TransientModel):
    _name = "catering.sandi.wizard"
    _description = "Atur Ulang Kata Sandi"

    user_id = fields.Many2one("res.users", string="Pengguna", required=True, readonly=True)
    sandi_baru = fields.Char("Kata Sandi Baru", required=True)

    def action_ya(self):
        self.user_id.sudo(False).write({"dalaraos_password": self.sandi_baru})
        self.sandi_baru = "-"  # jangan simpan sandi di tabel sementara
        return {"type": "ir.actions.act_window_close"}
