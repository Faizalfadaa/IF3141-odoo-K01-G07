"""F-07 s.d. F-10: perluasan model pesanan dan layanan; lihat F07_F10_INFORMASI_PESANAN.md."""

import pytz

from odoo import api, fields, models

from .pesanan_perubahan import FIELD_STATUS, STATUS_BERUBAH, STATUS_DRAF, STATUS_TERKONFIRMASI

ZONA_WAKTU = "Asia/Jakarta"  # Bandung (WIB)
# Acuan Tim Dapur dan Tim Packing (M4)
STATUS_ACUAN = (STATUS_TERKONFIRMASI, STATUS_BERUBAH)
TINDAKAN_DITANDAI = ("ubah", "batal")


def _format_jam(jam):
    menit = int(round((jam or 0.0) * 60))
    return "%02d.%02d" % (menit // 60, menit % 60)


class PesananInformasi(models.Model):
    _inherit = "catering.pesanan"

    # Jadwal dalam waktu lokal agar dapat dicari dan dikelompokkan per tanggal dan jam.
    tanggal_penyediaan = fields.Date(
        string="Tanggal Penyediaan", compute="_compute_jadwal_lokal", store=True, index=True
    )
    jam_penyediaan = fields.Float(string="Jam Penyediaan", compute="_compute_jadwal_lokal", store=True)
    rentang_jam = fields.Char(string="Rentang Waktu", compute="_compute_jadwal_lokal", store=True)

    # F-10: penanda perubahan untuk Tim Dapur dan Tim Packing, diisi oleh tandaiPerubahan().
    waktu_pembaruan = fields.Datetime(string="Pembaruan Terakhir", readonly=True, copy=False)
    catatan_perubahan = fields.Text(string="Perubahan Terakhir", readonly=True, copy=False)

    @api.depends("tanggal_waktu_penyediaan")
    def _compute_jadwal_lokal(self):
        zona = pytz.timezone(ZONA_WAKTU)
        for pesanan in self:
            if not pesanan.tanggal_waktu_penyediaan:
                pesanan.tanggal_penyediaan = False
                pesanan.jam_penyediaan = 0.0
                pesanan.rentang_jam = False
                continue
            lokal = pytz.utc.localize(pesanan.tanggal_waktu_penyediaan).astimezone(zona)
            pesanan.tanggal_penyediaan = lokal.date()
            pesanan.jam_penyediaan = lokal.hour + lokal.minute / 60.0
            pesanan.rentang_jam = "%s–%s WIB" % (_format_jam(lokal.hour), _format_jam(lokal.hour + 1))

    def catat_riwayat(self, jenis, sebelum=None, sesudah=None, alasan=False):
        """Setelah riwayat F-06 tercatat, tandai perubahan bagi Tim Dapur dan Tim Packing (UC-10)."""
        riwayat = super().catat_riwayat(jenis, sebelum, sesudah, alasan)
        # Pesanan Draf belum pernah tampil di dapur dan packing, jadi tidak perlu ditandai.
        if jenis in TINDAKAN_DITANDAI and self[FIELD_STATUS] != STATUS_DRAF:
            self.env["catering.layanan.informasi"].tandaiPerubahan(self)
        return riwayat


class DetailPesananInformasi(models.Model):
    _inherit = "catering.detail.pesanan"

    # Disimpan agar rekap produksi dapat dicari dan dikelompokkan per tanggal, jam, dan divisi.
    tanggal_penyediaan = fields.Date(related="pesanan_id.tanggal_penyediaan", store=True, index=True)
    rentang_jam = fields.Char(related="pesanan_id.rentang_jam", store=True)
    status_pesanan = fields.Selection(related=f"pesanan_id.{FIELD_STATUS}", string="Status Pesanan")
    divisi_dapur = fields.Char(string="Divisi Dapur", compute="_compute_divisi_dapur", store=True)

    @api.depends("menu_id.kelompok_menu")
    def _compute_divisi_dapur(self):
        field = self.env["catering.menu"]._fields["kelompok_menu"]
        label = dict(field._description_selection(self.env)) if field.type == "selection" else {}
        for baris in self:
            nilai = baris.menu_id.kelompok_menu
            baris.divisi_dapur = label.get(nilai, nilai) or False


class LayananPesananInformasi(models.AbstractModel):
    _inherit = "catering.layanan.pesanan"

    @api.model
    def cariPesanan(self, kriteria=None):
        """F-07: cari pesanan per kata kunci, tanggal, status, atau menu; urut waktu penyediaan."""
        kriteria = kriteria or {}
        domain = []
        kata_kunci = (kriteria.get("kata_kunci") or "").strip()
        if kata_kunci:
            domain += ["|", ("no_pesanan", "ilike", kata_kunci), ("pelanggan_id", "ilike", kata_kunci)]
        if kriteria.get("tanggal"):
            domain.append(("tanggal_penyediaan", "=", kriteria["tanggal"]))
        status = kriteria.get("status")
        if status:
            domain.append((FIELD_STATUS, "in", [status] if isinstance(status, str) else list(status)))
        if kriteria.get("menu_id"):
            domain.append(("detail_ids.menu_id", "=", kriteria["menu_id"]))
        return self.env["catering.pesanan"].search(domain, order="tanggal_waktu_penyediaan, id")


class LayananInformasiPesanan(models.AbstractModel):
    _inherit = "catering.layanan.informasi"

    @api.model
    def _pesanan_acuan(self, tgl, waktu=None, domain_tambahan=None):
        """Pesanan Terkonfirmasi dan Berubah pada tanggal (dan rentang jam) penyediaan tertentu."""
        domain = [(FIELD_STATUS, "in", list(STATUS_ACUAN)), ("tanggal_penyediaan", "=", tgl)]
        if waktu:
            mulai, akhir = waktu
            domain += [("jam_penyediaan", ">=", mulai), ("jam_penyediaan", "<", akhir)]
        return self.env["catering.pesanan"].search(
            domain + (domain_tambahan or []), order="tanggal_waktu_penyediaan, id"
        )

    @api.model
    def rekapDapur(self, tgl, waktu=None, divisi=None):
        """F-08: total porsi per menu; waktu = (jam mulai, jam akhir), divisi = kelompok menu."""
        rekap = {}
        for pesanan in self._pesanan_acuan(tgl, waktu):
            berubah = pesanan[FIELD_STATUS] == STATUS_BERUBAH
            catatan = (pesanan.catatan_khusus or "").strip()
            for baris in pesanan.detail_ids:
                if divisi and baris.divisi_dapur != divisi:
                    continue
                data = rekap.setdefault(
                    baris.menu_id.id,
                    {
                        "menu": baris.menu_id.display_name,
                        "divisi_dapur": baris.divisi_dapur or "",
                        "jumlah_porsi": 0,
                        "nomor_pesanan": [],
                        "catatan": [],
                        "ada_perubahan": False,
                    },
                )
                data["jumlah_porsi"] += baris.jumlah_porsi
                data["nomor_pesanan"].append(pesanan.display_name)
                data["ada_perubahan"] = data["ada_perubahan"] or berubah
                if catatan:
                    data["catatan"].append("%s: %s" % (pesanan.display_name, catatan))
        return sorted(rekap.values(), key=lambda data: (data["divisi_dapur"], data["menu"]))

    @api.model
    def rincianPacking(self, tgl, kemasan=None, waktu=None):
        """F-09: rincian paket per pesanan, tanpa nomor telepon dan alamat pelanggan."""
        domain = [("jenis_kemasan", "=", kemasan)] if kemasan else []
        return [
            {
                "nomor_pesanan": pesanan.display_name,
                "waktu_penyediaan": pesanan.tanggal_waktu_penyediaan,
                "jumlah_porsi_katering": pesanan.jumlah_porsi_katering,
                "jenis_kemasan": pesanan.jenis_kemasan,
                "cara_serah": pesanan.cara_serah,
                "isi_paket": [
                    {"menu": baris.menu_id.display_name, "jumlah_porsi": baris.jumlah_porsi}
                    for baris in pesanan.detail_ids
                ],
                "catatan": pesanan.catatan_khusus or "",
                "ada_perubahan": pesanan[FIELD_STATUS] == STATUS_BERUBAH,
                "catatan_perubahan": pesanan.catatan_perubahan or "",
            }
            for pesanan in self._pesanan_acuan(tgl, waktu, domain)
        ]

    @api.model
    def tandaiPerubahan(self, no):
        """F-10: simpan waktu dan ringkasan perubahan terakhir; no = record atau id pesanan."""
        pesanan = no if isinstance(no, models.BaseModel) else self.env["catering.pesanan"].browse(no)
        Riwayat = self.env["catering.riwayat.pesanan"].sudo()
        for record in pesanan.sudo():
            terakhir = Riwayat.search(
                [("pesanan_id", "=", record.id), ("jenis_tindakan", "in", list(TINDAKAN_DITANDAI))], limit=1
            )
            record.write(
                {
                    "waktu_pembaruan": terakhir.waktu_perubahan or fields.Datetime.now(),
                    "catatan_perubahan": terakhir.ringkasan() if terakhir else False,
                }
            )
