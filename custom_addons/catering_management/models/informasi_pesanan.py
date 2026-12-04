from odoo import fields, models, tools

from .pesanan import STATUS_PESANAN


class PesananDapur(models.Model):
    """Rincian per pesanan untuk produksi, terpisah dari rekap jumlah per menu."""

    _name = "catering.pesanan.dapur"
    _description = "Pesanan Dapur"
    _auto = False
    _order = "tanggal_penyediaan, jam_penyediaan, name"

    name = fields.Char(string="Nomor Pesanan", readonly=True)
    tanggal_penyediaan = fields.Date(readonly=True)
    jam_penyediaan = fields.Float(string="Waktu Penyediaan (WIB)", readonly=True)
    jam_akhir_pencarian = fields.Float(string="Sebelum Pukul (WIB)", related="jam_penyediaan")
    isi_produksi = fields.Text(string="Menu dan Porsi per Divisi", readonly=True)
    catatan_produksi = fields.Text(readonly=True)
    status_administrasi = fields.Selection(STATUS_PESANAN, string="Status", readonly=True)
    waktu_pembaruan = fields.Datetime(readonly=True)
    catatan_revisi_operasional = fields.Text(string="Perubahan Terakhir", readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE VIEW catering_pesanan_dapur AS
            SELECT p.id, p.name, p.tanggal_penyediaan, p.jam_penyediaan,
                   p.catatan_produksi, p.status_administrasi, p.waktu_pembaruan,
                   p.catatan_revisi_operasional,
                   string_agg(m.kelompok_menu || ' · ' || m.name || ': '
                              || d.jumlah_porsi || ' porsi', chr(10)
                              ORDER BY m.kelompok_menu, m.name) AS isi_produksi
            FROM catering_pesanan p
            JOIN catering_detail_pesanan d ON d.pesanan_id = p.id
            JOIN catering_menu m ON m.id = d.menu_id
            WHERE p.status_administrasi IN ('terkonfirmasi', 'berubah')
            GROUP BY p.id
        """)
