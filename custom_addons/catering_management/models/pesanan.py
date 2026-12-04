from datetime import timedelta, time

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class Pesanan(models.Model):
    _name = "catering.pesanan"
    _description = "Pesanan"
    _rec_name = "no_pesanan"
    _order = "tanggal_waktu_penyediaan desc, id desc"

    _sql_constraints = [
        ("pesanan_nomor_unik", "UNIQUE(no_pesanan)", "Nomor pesanan harus unik."),
    ]

    no_pesanan = fields.Char(
        string="Nomor Pesanan",
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: _("Baru"),
        index=True,
    )
    pelanggan_id = fields.Many2one(
        "catering.pelanggan",
        string="Pelanggan",
        required=True,
        ondelete="restrict",
        index=True,
    )
    tanggal_waktu_penyediaan = fields.Datetime(
        string="Tanggal dan Waktu Penyediaan",
        required=True,
        index=True,
    )
    waktu_pencatatan = fields.Datetime(
        string="Waktu Pencatatan",
        required=True,
        readonly=True,
        copy=False,
        default=fields.Datetime.now,
    )
    jumlah_porsi_katering = fields.Integer(
        string="Jumlah Porsi Katering",
        required=True,
        default=1,
        help="Jumlah sajian untuk orang, bukan jumlah seluruh komponen menu.",
    )
    cara_serah = fields.Selection(
        [("diantar", "Diantar"), ("diambil", "Diambil Pelanggan")],
        string="Cara Penerimaan",
        required=True,
        default="diambil",
    )
    alamat_pengantaran = fields.Text(string="Alamat Pengantaran")
    jenis_kemasan = fields.Selection(
        [("dus", "Dus"), ("tampah", "Tampah")],
        string="Jenis Kemasan",
        required=True,
        default="dus",
    )
    catatan_khusus = fields.Text(string="Catatan Pesanan")
    status_administrasi = fields.Selection(
        [
            ("draf", "Draf"),
            ("terkonfirmasi", "Terkonfirmasi"),
            ("berubah", "Berubah"),
            ("dibatalkan", "Dibatalkan"),
        ],
        string="Status",
        required=True,
        readonly=True,
        copy=False,
        default="draf",
        index=True,
    )
    dibuat_oleh = fields.Many2one(
        "res.users",
        string="Dibuat Oleh",
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env.user,
    )
    detail_ids = fields.One2many(
        "catering.detail.pesanan",
        "pesanan_id",
        string="Daftar Menu",
        copy=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("no_pesanan") or vals["no_pesanan"] == _("Baru"):
                vals["no_pesanan"] = self.env["ir.sequence"].next_by_code(
                    "catering.pesanan"
                ) or _("Baru")
            vals["status_administrasi"] = "draf"
            vals.setdefault("dibuat_oleh", self.env.user.id)
            vals.setdefault("waktu_pencatatan", fields.Datetime.now())
        return super().create(vals_list)

    @api.constrains(
        "pelanggan_id",
        "tanggal_waktu_penyediaan",
        "jumlah_porsi_katering",
        "cara_serah",
        "alamat_pengantaran",
        "jenis_kemasan",
        "detail_ids",
    )
    def _periksa_data_pesanan(self):
        for pesanan in self:
            if pesanan.jumlah_porsi_katering <= 0:
                raise ValidationError(_("Jumlah porsi katering harus lebih besar dari nol."))
            if not pesanan.detail_ids:
                raise ValidationError(_("Pilih minimal satu menu untuk pesanan."))
            if pesanan.cara_serah == "diantar" and not (
                pesanan.alamat_pengantaran or ""
            ).strip():
                raise ValidationError(_("Alamat pengantaran wajib diisi untuk pesanan diantar."))
            if not pesanan.tanggal_waktu_penyediaan:
                raise ValidationError(_("Tanggal dan waktu penyediaan wajib diisi."))

            sekarang_utc = fields.Datetime.to_datetime(fields.Datetime.now())
            jadwal_utc = fields.Datetime.to_datetime(pesanan.tanggal_waktu_penyediaan)
            if jadwal_utc <= sekarang_utc:
                raise ValidationError(_("Tanggal dan waktu penyediaan harus berada di masa depan."))

            zona = pesanan.with_context(tz=self.env.user.tz or "Asia/Jakarta")
            sekarang_lokal = fields.Datetime.context_timestamp(zona, sekarang_utc)
            jadwal_lokal = fields.Datetime.context_timestamp(zona, jadwal_utc)
            if (
                jadwal_lokal.date() == sekarang_lokal.date() + timedelta(days=1)
                and sekarang_lokal.time() > time(21, 0)
            ):
                raise ValidationError(
                    _(
                        "Pesanan untuk H-1 hanya dapat diterima paling lambat pukul 21.00 WIB."
                    )
                )

    def action_validasi_pesanan(self):
        self.ensure_one()
        self._periksa_data_pesanan()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Data pesanan valid"),
                "message": _("Seluruh data pesanan sudah lengkap dan wajar."),
                "type": "success",
                "sticky": False,
            },
        }

    def action_simpan_draf(self):
        self.ensure_one()
        self._periksa_data_pesanan()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Pesanan tersimpan"),
                "message": _(
                    "Pesanan %s tersimpan dengan status Draf.", self.no_pesanan
                ),
                "type": "success",
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def totalPorsi(self) -> int:
        self.ensure_one()
        return self.jumlah_porsi_katering

    def konfirmasi(self) -> None:
        raise UserError(_("Konfirmasi pesanan merupakan bagian F-05."))

    def ubah(self, data) -> None:
        self.write(data)

    def batalkan(self) -> None:
        raise UserError(_("Pembatalan pesanan merupakan bagian F-06."))