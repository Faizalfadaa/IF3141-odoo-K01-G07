"""Perubahan, pembatalan, dan riwayat pesanan (FR-06)."""

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .pesanan import _STATUS_INTERNAL

FIELD_STATUS = "status_administrasi"
STATUS_DRAF = "draf"
STATUS_TERKONFIRMASI = "terkonfirmasi"
STATUS_BERUBAH = "berubah"
STATUS_DIBATALKAN = "dibatalkan"
STATUS_AKTIF_TERKONFIRMASI = (STATUS_TERKONFIRMASI, STATUS_BERUBAH)

# Field pesanan yang perubahannya dicatat dalam riwayat, beserta labelnya.
FIELD_TERLACAK = {
    "pelanggan_id": "Pelanggan",
    "catatan_produksi": "Catatan produksi",
    "catatan_packing": "Catatan packing",
    "tanggal_waktu_penyediaan": "Waktu penyediaan",
    "jumlah_porsi_katering": "Jumlah porsi katering",
    "cara_serah": "Cara penerimaan",
    "alamat_pengantaran": "Alamat pengantaran",
    "jenis_kemasan": "Jenis kemasan",
    "catatan_khusus": "Catatan",
    "detail_ids": "Menu",
}

_KONTEKS_ALASAN = "f06_alasan"
_UBAH_DISETUJUI = object()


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

    def _catat_riwayat(self, jenis, sebelum=None, sesudah=None, alasan=False):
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
        if self.env.context.get("_status_internal") is _STATUS_INTERNAL:
            return super().write(vals)
        terlacak = set(FIELD_TERLACAK) & set(vals)
        if not terlacak:
            return super().write(vals)

        # Pengguna tanpa hak ubah (Dapur, Packing, Direktur) menerima galat akses, bukan pesan alasan.
        self._kunci_perubahan()
        if self.filtered(lambda p: p[FIELD_STATUS] == STATUS_DIBATALKAN):
            raise UserError(_("Pesanan yang sudah dibatalkan tidak dapat diubah."))
        alasan = self.env.context.get(_KONTEKS_ALASAN, "") if self.env.context.get("_ubah_disetujui") is _UBAH_DISETUJUI else ""
        if not alasan:
            raise UserError(_("Ubah pesanan melalui tindakan Ubah Pesanan dan isi alasannya."))

        sebelum = {pesanan.id: pesanan._f06_snapshot() for pesanan in self}
        hasil = super().write(vals)
        for pesanan in self:
            sesudah = pesanan._f06_snapshot()
            if sesudah == sebelum[pesanan.id]:
                continue
            pesanan._catat_riwayat("ubah", sebelum[pesanan.id], sesudah, alasan or False)
            status = STATUS_BERUBAH if pesanan[FIELD_STATUS] in STATUS_AKTIF_TERKONFIRMASI else STATUS_DRAF
            kolom_operasional = ("Waktu penyediaan", "Jumlah porsi katering", "Jenis kemasan", "Cara penerimaan", "Menu")
            perubahan = [
                _("%(field)s: %(before)s → %(after)s", field=_(kolom),
                  before=sebelum[pesanan.id][kolom] or "—", after=sesudah[kolom] or "—")
                for kolom in kolom_operasional if sebelum[pesanan.id][kolom] != sesudah[kolom]
            ]
            pesanan._ubah_status(
                status, catatan_revisi_operasional="\n".join(perubahan) if status == STATUS_BERUBAH else False,
            )
        return hasil

    # ------------------------------------------------------------------ operasi
    def _ubah_disetujui(self, data, alasan):
        """Mengubah data pesanan setelah disetujui (Pesanan.ubah pada class diagram M4)."""
        self.ensure_one()
        alasan = (alasan or "").strip()
        if not alasan:
            raise UserError(_("Alasan perubahan wajib diisi."))
        if not data:
            raise UserError(_("Belum ada data yang diubah."))
        if data.get("cara_serah") == "diambil":
            data = dict(data, alamat_pengantaran=False)
        return self.with_context(f06_alasan=alasan, _ubah_disetujui=_UBAH_DISETUJUI).write(data)

    def _batalkan_disetujui(self, alasan):
        """Mengubah status menjadi Dibatalkan tanpa menghapus pesanan (Pesanan.batalkan pada M4)."""
        self.ensure_one()
        alasan = (alasan or "").strip()
        if not alasan:
            raise UserError(_("Alasan pembatalan wajib diisi."))
        self._kunci_perubahan()
        if self[FIELD_STATUS] == STATUS_DIBATALKAN:
            raise UserError(_("Pesanan sudah dibatalkan."))
        label = dict(self._fields[FIELD_STATUS]._description_selection(self.env))
        sebelum = dict(self._f06_snapshot(), Status=label.get(self[FIELD_STATUS], ""))
        self._ubah_status(STATUS_DIBATALKAN)
        self._catat_riwayat("batal", sebelum, dict(sebelum, Status=label[STATUS_DIBATALKAN]), alasan)

    # ------------------------------------------------------------------ actions
    def action_ubah_pesanan(self):
        self.ensure_one()
        self.check_access_rights("write")
        self.check_access_rule("write")
        if self[FIELD_STATUS] == STATUS_DIBATALKAN:
            raise UserError(_("Pesanan yang sudah dibatalkan tidak dapat diubah."))
        wizard = self.env["catering.ubah.pesanan.wizard"]._buat_dari_pesanan(self)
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
