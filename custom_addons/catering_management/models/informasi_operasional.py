from odoo import fields, models, tools

from .pesanan import CARA_SERAH, JENIS_KEMASAN, STATUS_PESANAN


class RekapDapur(models.Model):
    _name = "catering.rekap.dapur"
    _description = "Rekap Produksi Dapur"
    _auto = False
    _order = "tanggal_penyediaan, jam_penyediaan, name"

    name = fields.Char(string="Menu", readonly=True)
    divisi = fields.Char(string="Divisi Dapur", readonly=True)
    tanggal_penyediaan = fields.Date(readonly=True)
    jam_penyediaan = fields.Float(string="Waktu Penyediaan (WIB)", readonly=True)
    jam_akhir_pencarian = fields.Float(string="Sebelum Pukul (WIB)", related="jam_penyediaan")
    jumlah_porsi = fields.Integer(string="Total Porsi Menu", readonly=True)
    catatan_produksi = fields.Text(readonly=True)
    berubah = fields.Boolean(string="Ada Revisi", readonly=True)
    waktu_pembaruan = fields.Datetime(readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE VIEW catering_rekap_dapur AS
            SELECT min(detail.id) AS id, menu.name, menu.kelompok_menu AS divisi,
                   pesanan.tanggal_penyediaan, pesanan.jam_penyediaan,
                   sum(detail.jumlah_porsi) AS jumlah_porsi,
                   string_agg(DISTINCT NULLIF(pesanan.catatan_produksi, ''), E'\n') AS catatan_produksi,
                   bool_or(pesanan.status_administrasi = 'berubah') AS berubah,
                   max(pesanan.waktu_pembaruan) AS waktu_pembaruan
            FROM catering_detail_pesanan detail
            JOIN catering_pesanan pesanan ON pesanan.id = detail.pesanan_id
            JOIN catering_menu menu ON menu.id = detail.menu_id
            WHERE pesanan.status_administrasi IN ('terkonfirmasi', 'berubah')
            GROUP BY detail.menu_id, menu.name, menu.kelompok_menu,
                     pesanan.tanggal_penyediaan, pesanan.jam_penyediaan
        """)


class RincianPacking(models.Model):
    _name = "catering.rincian.packing"
    _description = "Rincian Packing"
    _auto = False
    _order = "tanggal_penyediaan, jam_penyediaan, name"

    name = fields.Char(string="Nomor Pesanan", readonly=True)
    tanggal_penyediaan = fields.Date(readonly=True)
    jam_penyediaan = fields.Float(string="Waktu Penyediaan (WIB)", readonly=True)
    jam_akhir_pencarian = fields.Float(string="Sebelum Pukul (WIB)", related="jam_penyediaan")
    jumlah_porsi_katering = fields.Integer(string="Jumlah Paket", readonly=True)
    jenis_kemasan = fields.Selection(JENIS_KEMASAN, readonly=True)
    cara_serah = fields.Selection(CARA_SERAH, string="Cara Penerimaan", readonly=True)
    isi_paket = fields.Text(readonly=True)
    catatan_packing = fields.Text(readonly=True)
    status_administrasi = fields.Selection(STATUS_PESANAN, string="Status", readonly=True)
    waktu_pembaruan = fields.Datetime(readonly=True)
    catatan_revisi_operasional = fields.Text(string="Perubahan Terakhir", readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE VIEW catering_rincian_packing AS
            SELECT pesanan.id, pesanan.name, pesanan.tanggal_penyediaan, pesanan.jam_penyediaan,
                   pesanan.jumlah_porsi_katering, pesanan.jenis_kemasan, pesanan.cara_serah,
                   pesanan.catatan_packing, pesanan.status_administrasi, pesanan.waktu_pembaruan,
                   pesanan.catatan_revisi_operasional,
                   string_agg(menu.name || ': ' || detail.jumlah_porsi || ' porsi', E'\n'
                              ORDER BY menu.name) AS isi_paket
            FROM catering_pesanan pesanan
            JOIN catering_detail_pesanan detail ON detail.pesanan_id = pesanan.id
            JOIN catering_menu menu ON menu.id = detail.menu_id
            WHERE pesanan.status_administrasi IN ('terkonfirmasi', 'berubah')
            GROUP BY pesanan.id
        """)


class PembatalanOperasional(models.Model):
    _name = "catering.pembatalan.operasional"
    _description = "Pemberitahuan Pembatalan"
    _auto = False
    _order = "waktu_pembaruan desc, id desc"

    name = fields.Char(string="Nomor Pesanan", readonly=True)
    tanggal_penyediaan = fields.Date(readonly=True)
    jam_penyediaan = fields.Float(string="Waktu Penyediaan (WIB)", readonly=True)
    waktu_pembaruan = fields.Datetime(string="Waktu Pembatalan", readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE VIEW catering_pembatalan_operasional AS
            SELECT id, name, tanggal_penyediaan, jam_penyediaan, waktu_pembaruan
            FROM catering_pesanan
            WHERE status_administrasi = 'dibatalkan' AND waktu_konfirmasi IS NOT NULL
        """)
