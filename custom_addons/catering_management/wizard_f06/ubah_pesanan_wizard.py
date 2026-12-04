"""F-06: dialog Ubah Pesanan dengan ringkasan dan persetujuan (UC-06)."""

from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models.pesanan import jadwal_dari_wib
from ..models.pesanan_perubahan import FIELD_STATUS


def _pilihan_dari_pesanan(nama_field):
    def pilihan(self):
        field = self.env["catering.pesanan"]._fields.get(nama_field)
        return field._description_selection(self.env) if field else []

    return pilihan


class _BatalkanPercobaan(Exception):
    """Membatalkan penulisan percobaan setelah ringkasan dibentuk."""


class UbahPesananWizard(models.TransientModel):
    _name = "catering.ubah.pesanan.wizard"
    _description = "Ubah Pesanan"

    pesanan_id = fields.Many2one("catering.pesanan", required=True, readonly=True, ondelete="cascade")
    tahap = fields.Selection([("ubah", "Ubah"), ("ringkasan", "Ringkasan")], default="ubah", required=True)
    status_pesanan = fields.Char(compute="_compute_status_pesanan")

    pelanggan_id = fields.Many2one("catering.pelanggan", string="Pelanggan")
    catatan_produksi = fields.Text(string="Catatan Produksi")
    catatan_packing = fields.Text(string="Catatan Packing")
    versi_pesanan = fields.Datetime(readonly=True)
    tanggal_penyediaan = fields.Date(string="Tanggal Penyediaan")
    jam_penyediaan = fields.Float(string="Waktu Penyediaan (WIB)")
    jumlah_porsi_katering = fields.Integer(string="Jumlah Porsi Katering")
    jenis_kemasan = fields.Selection(selection=_pilihan_dari_pesanan("jenis_kemasan"), string="Jenis Kemasan")
    cara_serah = fields.Selection(selection=_pilihan_dari_pesanan("cara_serah"), string="Cara Penerimaan")
    alamat_pengantaran = fields.Text(string="Alamat Pengantaran")
    catatan_khusus = fields.Text(string="Catatan Pesanan")
    baris_ids = fields.One2many("catering.ubah.pesanan.wizard.baris", "wizard_id", string="Daftar Menu")
    alasan = fields.Text(string="Alasan Perubahan")
    ringkasan = fields.Html(string="Ringkasan Perubahan", sanitize=False, readonly=True)

    SALIN = (
        "catatan_produksi",
        "catatan_packing",
        "jumlah_porsi_katering",
        "jenis_kemasan",
        "cara_serah",
        "alamat_pengantaran",
        "catatan_khusus",
    )

    @api.depends("pesanan_id")
    def _compute_status_pesanan(self):
        for rec in self:
            rec.status_pesanan = rec.pesanan_id[FIELD_STATUS] if rec.pesanan_id else False

    @api.model
    def _buat_dari_pesanan(self, pesanan):
        nilai = {
            "pesanan_id": pesanan.id, "pelanggan_id": pesanan.pelanggan_id.id,
            "versi_pesanan": pesanan.write_date, "tanggal_penyediaan": pesanan.tanggal_penyediaan,
            "jam_penyediaan": pesanan.jam_penyediaan,
        }
        for nama in self.SALIN:
            if nama in pesanan._fields:
                nilai[nama] = pesanan[nama]
        if "detail_ids" in pesanan._fields:
            nilai["baris_ids"] = [
                (0, 0, {"menu_id": d.menu_id.id, "jumlah_porsi": d.jumlah_porsi}) for d in pesanan.detail_ids
            ]
        return self.create(nilai)

    def _buka(self):
        return {
            "type": "ir.actions.act_window",
            "name": _("Ubah Pesanan"),
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def _data_perubahan(self):
        """Hanya field yang berbeda dari data pesanan saat ini."""
        self.ensure_one()
        pesanan = self.pesanan_id
        data = {}
        if not self.tanggal_penyediaan or not 0 <= round(self.jam_penyediaan * 60) < 1440:
            raise UserError(_("Isi tanggal dan waktu penyediaan yang valid."))
        if (self.tanggal_penyediaan, self.jam_penyediaan) != (pesanan.tanggal_penyediaan, pesanan.jam_penyediaan):
            data["tanggal_waktu_penyediaan"] = jadwal_dari_wib(self.tanggal_penyediaan, self.jam_penyediaan)
        if self.pelanggan_id != pesanan.pelanggan_id:
            data["pelanggan_id"] = self.pelanggan_id.id
        for nama in self.SALIN:
            if nama not in pesanan._fields:
                continue
            baru, lama = self[nama], pesanan[nama]
            if isinstance(baru, str) or isinstance(lama, str):
                baru, lama = (baru or "").strip(), (lama or "").strip()
            if baru != lama:
                data[nama] = baru or (0 if nama == "jumlah_porsi_katering" else False)

        if "detail_ids" in pesanan._fields:
            baru = {}
            for baris in self.baris_ids:
                baru[baris.menu_id.id] = baru.get(baris.menu_id.id, 0) + baris.jumlah_porsi
            lama = {d.menu_id.id: d for d in pesanan.detail_ids}
            perintah = []
            for menu_id, detail in lama.items():
                if menu_id not in baru:
                    perintah.append((2, detail.id))
                elif baru[menu_id] != detail.jumlah_porsi:
                    perintah.append((1, detail.id, {"jumlah_porsi": baru[menu_id]}))
            for menu_id, jumlah in baru.items():
                if menu_id not in lama:
                    perintah.append((0, 0, {"menu_id": menu_id, "jumlah_porsi": jumlah}))
            if perintah:
                data["detail_ids"] = perintah
        return data

    @staticmethod
    def _html_ringkasan(sebelum, sesudah):
        baris = Markup("").join(
            Markup("<tr><td>%s</td><td>%s</td><td><b>%s</b></td></tr>")
            % (escape(kunci), escape(sebelum.get(kunci) or "-"), escape(nilai or "-"))
            for kunci, nilai in sesudah.items()
            if sebelum.get(kunci) != nilai
        )
        return (
            Markup(
                "<p>Periksa perubahan berikut sebelum disimpan. Kapasitas dihitung ulang setelah perubahan disimpan.</p>"
                '<table class="table table-sm"><thead><tr><th>Data</th><th>Sebelum</th><th>Sesudah</th></tr></thead>'
                "<tbody>%s</tbody></table>"
            )
            % baris
        )

    def action_tampilkan_ringkasan(self):
        """Memeriksa perubahan dengan penulisan percobaan, lalu menampilkan ringkasan."""
        self.ensure_one()
        alasan = (self.alasan or "").strip()
        if not alasan:
            raise UserError(_("Alasan perubahan wajib diisi."))
        data = self._data_perubahan()
        if not data:
            raise UserError(_("Belum ada data yang diubah."))
        pesanan = self.pesanan_id
        pesanan._kunci_perubahan()
        if pesanan.write_date != self.versi_pesanan:
            raise UserError(_("Pesanan telah diperbarui. Buka kembali formulir perubahan."))
        sebelum = pesanan._f06_snapshot()
        hasil = {}
        try:
            with self.env.cr.savepoint():
                pesanan._ubah_disetujui(data, alasan)
                hasil["sesudah"] = pesanan._f06_snapshot()
                raise _BatalkanPercobaan()
        except _BatalkanPercobaan:
            pass
        finally:
            self.env.invalidate_all()
        self.write({"tahap": "ringkasan", "ringkasan": self._html_ringkasan(sebelum, hasil["sesudah"])})
        return self._buka()

    def action_konfirmasi_perubahan(self):
        """Menyimpan perubahan setelah pengguna menyetujui ringkasan."""
        self.ensure_one()
        if self.tahap != "ringkasan":
            raise UserError(_("Periksa ringkasan perubahan terlebih dahulu."))
        pesanan = self.pesanan_id
        pesanan._kunci_perubahan()
        if pesanan.write_date != self.versi_pesanan:
            raise UserError(_("Pesanan telah diperbarui. Buka kembali formulir perubahan."))
        pesanan._ubah_disetujui(self._data_perubahan(), self.alasan)
        label = dict(pesanan._fields[FIELD_STATUS]._description_selection(self.env))
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Perubahan pesanan tersimpan"),
                "message": _(
                    "Pesanan %(pesanan)s berstatus %(status)s. Riwayat perubahan sudah dicatat.",
                    pesanan=pesanan.display_name,
                    status=label.get(pesanan[FIELD_STATUS], ""),
                ),
                "type": "success",
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }


class UbahPesananWizardBaris(models.TransientModel):
    _name = "catering.ubah.pesanan.wizard.baris"
    _description = "Baris Menu pada Ubah Pesanan"

    wizard_id = fields.Many2one("catering.ubah.pesanan.wizard", required=True, ondelete="cascade")
    menu_id = fields.Many2one("catering.menu", string="Menu", required=True)
    jumlah_porsi = fields.Integer(string="Jumlah Porsi", required=True, default=1)
