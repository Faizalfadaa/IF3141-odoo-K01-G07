from collections import defaultdict

from odoo import api, models

from .pesanan import STATUS_MENGISI_KAPASITAS


class LayananKapasitas(models.AbstractModel):
    _name = "catering.capacity.service"
    _description = "Perhitungan Pesanan Aktif"

    @api.model
    def _pesanan_aktif(self, domain):
        # Kapasitas dan ringkasan hanya menampilkan agregat. Direktur tidak
        # memerlukan akses ke pesanan yang berisi kontak pelanggan.
        return self.env["catering.pesanan"].sudo().search(
            [("status_administrasi", "in", STATUS_MENGISI_KAPASITAS), *domain]
        )

    @api.model
    def _pesanan_per_rentang(self, slots):
        hasil = defaultdict(list)
        operasional = slots.filtered(lambda slot: slot.id and not slot.data_contoh)
        demo = slots.filtered(lambda slot: slot.id and slot.data_contoh)
        if operasional:
            rentang_per_tanggal = defaultdict(list)
            for slot in operasional:
                rentang_per_tanggal[slot.tanggal_berlaku].append(slot)
            orders = self._pesanan_aktif([("tanggal_penyediaan", "in", list(rentang_per_tanggal))])
            for order, data in zip(orders, self._normalisasi(orders)):
                for slot in rentang_per_tanggal[order.tanggal_penyediaan]:
                    if slot.mulai_rentang <= order.jam_penyediaan < slot.akhir_rentang:
                        hasil[slot.id].append(data)
        if demo:
            records = self.env["catering.capacity.mock.order"].sudo().search([
                ("kapasitas_id", "in", demo.ids),
                ("status_administrasi", "in", STATUS_MENGISI_KAPASITAS),
            ])
            for order, data in zip(records, self._normalisasi(records, mock=True)):
                hasil[order.kapasitas_id.id].append(data)
        return hasil

    @api.model
    def _normalisasi(self, records, mock=False):
        return [
            {
                "jumlah_porsi": order.jumlah_porsi_katering,
                "detail": [
                    {
                        "nama_menu": detail.nama_menu if mock else detail.menu_id.name,
                        "jumlah_porsi": detail.jumlah_porsi,
                    }
                    for detail in order.detail_ids
                ],
            }
            for order in records
        ]
