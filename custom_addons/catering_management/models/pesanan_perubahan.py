"""F-06: perubahan dan pembatalan pesanan beserta riwayatnya (FR-06, UC-06).

Berkas ini hanya memperluas model ``catering.pesanan`` milik Anggota 2 (F-03 s.d. F-05)
lewat ``_inherit``. Nama field yang dipakai dikumpulkan di ``FIELD_TERLACAK`` dan
``FIELD_STATUS`` agar mudah disesuaikan saat integrasi. Lihat F06_PERUBAHAN_PESANAN.md.
"""

from odoo import _, api, fields, models
from odoo.exceptions import UserError

FIELD_STATUS = "status_administrasi"
STATUS_DRAF = "draf"
STATUS_TERKONFIRMASI = "terkonfirmasi"
STATUS_BERUBAH = "berubah"
STATUS_DIBATALKAN = "dibatalkan"
STATUS_AKTIF_TERKONFIRMASI = (STATUS_TERKONFIRMASI, STATUS_BERUBAH)

# Field pesanan yang perubahannya dicatat dalam riwayat, beserta labelnya.
FIELD_TERLACAK = {
    "tanggal_waktu_penyediaan": "Waktu penyediaan",
    "jumlah_porsi_katering": "Jumlah porsi katering",
    "cara_serah": "Cara penerimaan",
    "alamat_pengantaran": "Alamat pengantaran",
    "jenis_kemasan": "Jenis kemasan",
    "catatan_khusus": "Catatan",
    "detail_ids": "Menu",
}

KONTEKS_ALASAN = "f06_alasan"
KONTEKS_INTERNAL = "f06_internal"


class PesananPerubahan(models.Model):
    _inherit = "catering.pesanan"

    riwayat_ids = fields.One2many(
        "catering.riwayat.pesanan", "pesanan_id", string="Riwayat Perubahan", readonly=True
    )

    # ----------------------------------------------------------------- snapshot
    def _f06_format_nilai(self, nama_field):
        field = self._fields[nama_field]
        nilai = self[nama_field]
        if field.type == "datetime":
            if not nilai:
                return ""
            zona = self.with_context(tz=self.env.user.tz or "Asia/Jakarta")
            return fields.Datetime.context_timestamp(zona, nilai).strftime("%d/%m/%Y %H:%M")
        if field.type == "date":
            return nilai.strftime("%d/%m/%Y") if nilai else ""
        if field.type == "selection":
            pilihan = field._description_selection(self.env)
            return dict(pilihan).get(nilai, "") if nilai else ""
        if field.type == "many2one":
            return nilai.display_name or ""
        if field.type == "one2many" and nama_field == "detail_ids":
            return ", ".join(
                f"{baris.menu_id.display_name} x{baris.jumlah_porsi}" for baris in nilai.sorted("id")
            )
        if field.type in ("char", "text"):
            return (nilai or "").strip()
        return nilai

    def _f06_snapshot(self):
        """Nilai field terlacak dalam bentuk teks yang mudah dibaca."""
        self.ensure_one()
        return {
            label: self._f06_format_nilai(nama)
            for nama, label in FIELD_TERLACAK.items()
            if nama in self._fields
        }

    def catat_riwayat(self, jenis, sebelum=None, sesudah=None, alasan=False):
        """Mencatat satu baris riwayat. Juga dapat dipanggil F-03/F-05 untuk tindakan buat/konfirmasi."""
        self.ensure_one()
        return self.env["catering.riwayat.pesanan"].sudo().create(
            {
                "pesanan_id": self.id,
                "jenis_tindakan": jenis,
                "data_sebelum": sebelum or {},
                "data_sesudah": sesudah if sesudah is not None else self._f06_snapshot(),
                "alasan": alasan,
                "dicatat_oleh": self.env.user.id,
            }
        )

    # -------------------------------------------------------------------- write
    def write(self, vals):
        if self.env.context.get(KONTEKS_INTERNAL):
            return super().write(vals)
        terlacak = set(FIELD_TERLACAK) & set(vals)
        if not terlacak:
            return super().write(vals)

        # Pengguna tanpa hak ubah (Dapur, Packing, Direktur) menerima galat akses, bukan pesan alasan.
        self.check_access_rights("write")
        self.check_access_rule("write")
        if self.filtered(lambda p: p[FIELD_STATUS] == STATUS_DIBATALKAN):
            raise UserError(_("Pesanan yang sudah dibatalkan tidak dapat diubah."))
        alasan = (self.env.context.get(KONTEKS_ALASAN) or "").strip()
        terkonfirmasi = self.filtered(lambda p: p[FIELD_STATUS] in STATUS_AKTIF_TERKONFIRMASI)
        if terkonfirmasi and not alasan:
            raise UserError(
                _("Pesanan yang sudah dikonfirmasi hanya dapat diubah melalui Ubah Pesanan dengan alasan perubahan.")
            )

        sebelum = {pesanan.id: pesanan._f06_snapshot() for pesanan in self}
        hasil = super().write(vals)
        for pesanan in self:
            sesudah = pesanan._f06_snapshot()
            if sesudah == sebelum[pesanan.id]:
                continue
            if alasan or pesanan[FIELD_STATUS] in STATUS_AKTIF_TERKONFIRMASI:
                pesanan.catat_riwayat("ubah", sebelum[pesanan.id], sesudah, alasan or False)
            if pesanan[FIELD_STATUS] == STATUS_TERKONFIRMASI:
                pesanan.with_context(**{KONTEKS_INTERNAL: True}).write({FIELD_STATUS: STATUS_BERUBAH})
        return hasil

    # ------------------------------------------------------------------ operasi
    def ubah(self, data, alasan):
        """Mengubah data pesanan setelah disetujui (Pesanan.ubah pada class diagram M4)."""
        self.ensure_one()
        alasan = (alasan or "").strip()
        if not alasan:
            raise UserError(_("Alasan perubahan wajib diisi."))
        if not data:
            raise UserError(_("Belum ada data yang diubah."))
        return self.with_context(**{KONTEKS_ALASAN: alasan}).write(data)

    def batalkan(self, alasan):
        """Mengubah status menjadi Dibatalkan tanpa menghapus pesanan (Pesanan.batalkan pada M4)."""
        self.ensure_one()
        alasan = (alasan or "").strip()
        if not alasan:
            raise UserError(_("Alasan pembatalan wajib diisi."))
        if self[FIELD_STATUS] == STATUS_DIBATALKAN:
            raise UserError(_("Pesanan sudah dibatalkan."))
        label = dict(self._fields[FIELD_STATUS]._description_selection(self.env))
        sebelum = {"Status": label.get(self[FIELD_STATUS], "")}
        self.with_context(**{KONTEKS_INTERNAL: True}).write({FIELD_STATUS: STATUS_DIBATALKAN})
        self.catat_riwayat("batal", sebelum, {"Status": label.get(STATUS_DIBATALKAN, "Dibatalkan")}, alasan)

    # ------------------------------------------------------------------ actions
    def action_ubah_pesanan(self):
        self.ensure_one()
        if self[FIELD_STATUS] == STATUS_DIBATALKAN:
            raise UserError(_("Pesanan yang sudah dibatalkan tidak dapat diubah."))
        wizard = self.env["catering.ubah.pesanan.wizard"].buat_dari_pesanan(self)
        return wizard._buka()

    def action_batalkan_pesanan(self):
        self.ensure_one()
        if self[FIELD_STATUS] == STATUS_DIBATALKAN:
            raise UserError(_("Pesanan sudah dibatalkan."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Batalkan Pesanan"),
            "res_model": "catering.batal.pesanan.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_pesanan_id": self.id},
        }

    def action_lihat_riwayat(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Riwayat Perubahan %s", self.display_name),
            "res_model": "catering.riwayat.pesanan",
            "view_mode": "tree,form",
            "domain": [("pesanan_id", "=", self.id)],
            "context": {"create": False},
        }
