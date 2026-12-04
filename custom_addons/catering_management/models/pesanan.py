from datetime import datetime, timedelta

from pytz import timezone

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .detail_pesanan import _EDIT_DARI_PESANAN


WIB = timezone("Asia/Jakarta")
STATUS_PESANAN = [
    ("draf", "Draf"),
    ("terkonfirmasi", "Terkonfirmasi"),
    ("berubah", "Berubah"),
    ("dibatalkan", "Dibatalkan"),
]
STATUS_MENGISI_KAPASITAS = ("draf", "terkonfirmasi", "berubah")
CARA_SERAH = [("diantar", "Diantar"), ("diambil", "Diambil Pelanggan")]
JENIS_KEMASAN = [("dus", "Dus"), ("tampah", "Tampah")]
_STATUS_INTERNAL = object()


def jadwal_dari_wib(tanggal, jam):
    waktu = datetime.combine(tanggal, datetime.min.time()) + timedelta(minutes=round(jam * 60))
    return WIB.localize(waktu).astimezone(timezone("UTC")).replace(tzinfo=None)


def waktu_wib(value):
    return timezone("UTC").localize(fields.Datetime.to_datetime(value)).astimezone(WIB)


class Pesanan(models.Model):
    _name = "catering.pesanan"
    _description = "Pesanan Katering"
    _order = "tanggal_waktu_penyediaan, id"

    name = fields.Char(string="Nomor Pesanan", required=True, readonly=True, copy=False, index=True, default="/")
    pelanggan_id = fields.Many2one("catering.pelanggan", string="Pelanggan", required=True, ondelete="restrict")
    nomor_telepon_pelanggan = fields.Char(related="pelanggan_id.nomor_telepon", string="Nomor Telepon")
    tanggal_waktu_penyediaan = fields.Datetime(string="Tanggal & Waktu Penyediaan", required=True, index=True)
    tanggal_penyediaan = fields.Date(compute="_compute_jadwal_wib", store=True, index=True)
    jam_penyediaan = fields.Float(string="Waktu Penyediaan (WIB)", compute="_compute_jadwal_wib", store=True)
    slot_jam = fields.Integer(string="Jam Mulai (WIB)", compute="_compute_jadwal_wib", store=True)
    jumlah_porsi_katering = fields.Integer(string="Porsi Katering", required=True)
    cara_serah = fields.Selection(CARA_SERAH, string="Cara Penerimaan", required=True)
    alamat_pengantaran = fields.Text()
    jenis_kemasan = fields.Selection(JENIS_KEMASAN, required=True)
    catatan_khusus = fields.Text(string="Catatan Pesanan")
    catatan_produksi = fields.Text(string="Catatan Produksi")
    catatan_packing = fields.Text(string="Catatan Packing")
    detail_ids = fields.One2many("catering.detail.pesanan", "pesanan_id", string="Daftar Menu", copy=True)
    status_administrasi = fields.Selection(STATUS_PESANAN, string="Status Pesanan", required=True,
                                          default="draf", readonly=True, copy=False, index=True)
    waktu_konfirmasi = fields.Datetime(readonly=True, copy=False)
    waktu_pembaruan = fields.Datetime(readonly=True, copy=False)
    catatan_revisi_operasional = fields.Text(readonly=True, copy=False)
    dibuat_oleh = fields.Many2one("res.users", string="Dicatat oleh", readonly=True, copy=False)
    waktu_pencatatan = fields.Datetime(string="Waktu Pencatatan", readonly=True, copy=False)
    kapasitas_id = fields.Many2one("catering.capacity.slot", string="Rentang Kapasitas", compute="_compute_kapasitas")
    info_kapasitas = fields.Char(string="Pemeriksaan Kapasitas", compute="_compute_kapasitas")

    _sql_constraints = [
        ("nomor_unik", "UNIQUE(name)", "Nomor pesanan harus unik."),
        ("porsi_positif", "CHECK(jumlah_porsi_katering > 0)", "Porsi katering harus positif."),
    ]

    _KOLOM_SISTEM = {
        "name", "dibuat_oleh", "waktu_pencatatan", "waktu_konfirmasi", "waktu_pembaruan",
        "status_administrasi", "tanggal_penyediaan", "jam_penyediaan", "slot_jam", "catatan_revisi_operasional",
    }

    @api.depends("tanggal_waktu_penyediaan")
    def _compute_jadwal_wib(self):
        for pesanan in self:
            jadwal = waktu_wib(pesanan.tanggal_waktu_penyediaan) if pesanan.tanggal_waktu_penyediaan else None
            pesanan.tanggal_penyediaan = jadwal.date() if jadwal else False
            pesanan.jam_penyediaan = jadwal.hour + jadwal.minute / 60 + jadwal.second / 3600 if jadwal else 0
            pesanan.slot_jam = jadwal.hour if jadwal else 0

    def _slot_operasional(self):
        self.ensure_one()
        return self.env["catering.capacity.slot"]._cari_slot_operasional(
            self.tanggal_penyediaan, self.jam_penyediaan,
        )

    @api.depends("tanggal_waktu_penyediaan", "jumlah_porsi_katering", "status_administrasi")
    def _compute_kapasitas(self):
        for pesanan in self:
            slot = pesanan._slot_operasional()
            pesanan.kapasitas_id = slot
            pesanan.info_kapasitas = (
                _("%(status)s Porsi aktif %(used)s/%(limit)s, sisa %(remaining)s.",
                  status=slot.pesan_peringatan, used=slot.porsi_terpakai,
                  limit=slot.batas_porsi, remaining=slot.sisa_kapasitas)
                if slot else _("Belum ada batas kapasitas untuk jadwal ini.")
            )

    @api.model
    def _masalah_jadwal(self, jadwal, waktu_diterima):
        if not jadwal:
            return _("Isi tanggal dan waktu penyediaan.")
        if jadwal <= fields.Datetime.now():
            return _("Waktu penyediaan harus berada di masa depan.")
        aturan = self.env.ref("catering_management.aturan_penerimaan_default").sudo()
        hari_batas = waktu_wib(jadwal).date() - timedelta(days=aturan.hari_sebelum)
        batas = waktu_wib(jadwal_dari_wib(hari_batas, aturan.jam_batas))
        if waktu_wib(waktu_diterima) > batas:
            return _("Batas penerimaan untuk jadwal ini adalah %s WIB.", batas.strftime("%d/%m/%Y %H:%M"))
        return ""

    def _validasi_data(self, waktu_diterima=None, validasi_kemasan=True):
        aturan = self.env.ref("catering_management.aturan_penerimaan_default").sudo()
        for pesanan in self:
            masalah = []
            if not pesanan.pelanggan_id:
                masalah.append(_("Pilih pelanggan."))
            if pesanan.jumlah_porsi_katering <= 0:
                masalah.append(_("Porsi katering harus berupa bilangan bulat positif."))
            if not pesanan.detail_ids:
                masalah.append(_("Tambahkan minimal satu menu."))
            if pesanan.cara_serah == "diantar" and not (pesanan.alamat_pengantaran or "").strip():
                masalah.append(_("Isi alamat pengantaran."))
            if validasi_kemasan and pesanan.jenis_kemasan and not aturan["kemasan_" + pesanan.jenis_kemasan]:
                masalah.append(_("Jenis kemasan ini sedang tidak tersedia."))
            jadwal = pesanan._masalah_jadwal(
                pesanan.tanggal_waktu_penyediaan,
                waktu_diterima or pesanan.waktu_pencatatan or fields.Datetime.now(),
            )
            if jadwal:
                masalah.append(jadwal)
            if masalah:
                raise ValidationError("\n".join(masalah))

    @staticmethod
    def _periksa_bilangan_porsi(nilai):
        if type(nilai) is not int or nilai <= 0:
            raise ValidationError(_("Jumlah porsi harus berupa bilangan bulat positif."))

    @api.model
    def _periksa_menu_baru(self, commands, pesanan=None):
        menu = self.env["catering.menu"]
        for command in commands:
            operation = command[0]
            detail_id = command[1] if len(command) > 1 else False
            values = command[2] if len(command) > 2 else False
            if operation == fields.Command.UPDATE and (
                not pesanan or detail_id not in pesanan.detail_ids.ids
            ):
                raise ValidationError(_("Rincian menu berasal dari pesanan lain."))
            if operation == fields.Command.DELETE and (
                not pesanan or detail_id not in pesanan.detail_ids.ids
            ):
                raise ValidationError(_("Rincian menu berasal dari pesanan lain."))
            if operation not in (fields.Command.CREATE, fields.Command.UPDATE, fields.Command.DELETE, fields.Command.CLEAR):
                raise ValidationError(_("Tambahkan atau ubah menu di dalam pesanan ini."))
            if isinstance(values, dict) and "pesanan_id" in values:
                raise ValidationError(_("Rincian menu tidak dapat dipindahkan."))
            if isinstance(values, dict) and "jumlah_porsi" in values:
                self._periksa_bilangan_porsi(values["jumlah_porsi"])
            if isinstance(values, dict) and values.get("menu_id"):
                pilihan = menu.browse(values["menu_id"]).exists()
                if not pilihan or not pilihan.aktif:
                    raise ValidationError(_("Pilih menu yang masih aktif."))

    @api.model_create_multi
    def create(self, vals_list):
        if not (self.env.su or self.env.user.has_group("catering_management.group_dalaraos_admin")):
            raise AccessError(_("Hanya Tim Admin dapat mencatat pesanan baru."))
        waktu = fields.Datetime.now()
        data = []
        for vals in vals_list:
            if self._KOLOM_SISTEM.intersection(vals):
                raise AccessError(_("Nomor, status, dan metadata pesanan diisi oleh sistem."))
            self._periksa_bilangan_porsi(vals.get("jumlah_porsi_katering"))
            detail = vals.get("detail_ids", [])
            self._periksa_menu_baru(detail)
            data.append(dict(
                vals,
                detail_ids=detail,
                name=self.env["ir.sequence"].next_by_code("catering.pesanan"),
                status_administrasi="draf",
                waktu_pencatatan=waktu,
                dibuat_oleh=self.env.uid,
            ))
        orders = super(Pesanan, self.with_context(_edit_detail_pesanan=_EDIT_DARI_PESANAN)).create(data)
        orders = orders.with_env(self.env)
        orders._validasi_data()
        for pesanan in orders:
            pesanan._catat_riwayat("buat")
        orders._slot_operasional_semua()._catat_puncak()
        return orders

    def _slot_operasional_semua(self):
        return self.env["catering.capacity.slot"].union(*(p._slot_operasional() for p in self))

    def write(self, vals):
        internal = self.env.context.get("_status_internal") is _STATUS_INTERNAL
        if not internal and self._KOLOM_SISTEM.intersection(vals):
            raise AccessError(_("Ubah status pesanan melalui tindakan yang tersedia."))
        if "jumlah_porsi_katering" in vals:
            self._periksa_bilangan_porsi(vals["jumlah_porsi_katering"])
        if "detail_ids" in vals:
            self.ensure_one()
            self._periksa_menu_baru(vals["detail_ids"], self)
        if not internal:
            self.check_access_rights("write")
            self.check_access_rule("write")
        slot_lama = self._slot_operasional_semua() if not internal else self.env["catering.capacity.slot"]
        result = super(Pesanan, self.with_context(_edit_detail_pesanan=_EDIT_DARI_PESANAN)).write(vals)
        if not internal:
            self._validasi_data(
                waktu_diterima=fields.Datetime.now() if "tanggal_waktu_penyediaan" in vals else None,
                validasi_kemasan="jenis_kemasan" in vals,
            )
            (slot_lama | self._slot_operasional_semua())._catat_puncak()
        return result

    def _ubah_status(self, status, **nilai):
        self.with_context(_status_internal=_STATUS_INTERNAL).write(
            dict(nilai, status_administrasi=status, waktu_pembaruan=fields.Datetime.now())
        )
        # Rekap berbasis SQL harus membaca nilai terbaru dalam transaksi ini.
        self.flush_recordset()
        self.detail_ids.flush_recordset()
        self._slot_operasional_semua()._catat_puncak()
        for model in (
            "catering.rekap.dapur", "catering.pesanan.dapur",
            "catering.rincian.packing", "catering.pembatalan.operasional",
        ):
            self.env[model].invalidate_model()

    def _periksa_konfirmasi(self):
        self.ensure_one()
        if not (self.env.su or self.env.user.has_group("catering_management.group_dalaraos_admin")):
            raise AccessError(_("Hanya Tim Admin dapat mengonfirmasi pesanan."))
        self.check_access_rights("write")
        self.check_access_rule("write")
        if self.status_administrasi != "draf":
            raise UserError(_("Hanya pesanan Draf yang bisa dikonfirmasi."))
        self._validasi_data()
        if not self._slot_operasional():
            raise UserError(_("Belum ada batas kapasitas untuk jadwal ini. Hubungi Direktur Operasional."))
        return True

    def action_validasi_pesanan(self):
        self.ensure_one()
        self.check_access_rights("read")
        self.check_access_rule("read")
        self._validasi_data()
        return {
            "type": "ir.actions.client", "tag": "display_notification",
            "params": {
                "title": _("Data Pesanan Valid"),
                "message": _("Seluruh data pesanan sudah lengkap dan wajar."),
                "type": "success",
            },
        }

    def action_periksa_pesanan(self):
        self._periksa_konfirmasi()
        return {
            "type": "ir.actions.act_window",
            "name": _("Periksa dan Konfirmasi Pesanan"),
            "res_model": "catering.konfirmasi.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_pesanan_id": self.id},
        }

    def _konfirmasi(self):
        self.ensure_one()
        self._kunci_perubahan()
        self._periksa_konfirmasi()
        self._ubah_status("terkonfirmasi", waktu_konfirmasi=fields.Datetime.now())
        self._catat_riwayat("konfirmasi", {"Status": "Draf"}, {"Status": "Terkonfirmasi"})
        return self._buka_form()

    def _kunci_perubahan(self):
        self.check_access_rights("write")
        self.check_access_rule("write")
        if self:
            self.env.cr.execute("SELECT id FROM catering_pesanan WHERE id IN %s ORDER BY id FOR UPDATE", [tuple(self.ids)])
            self.invalidate_recordset()

    def _buka_form(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": self.display_name,
            "res_model": self._name, "res_id": self.id, "view_mode": "form", "target": "current",
        }
