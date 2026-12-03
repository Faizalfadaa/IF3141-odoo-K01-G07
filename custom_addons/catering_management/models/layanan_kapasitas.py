"""Mock data adapter for capacity calculations.

Only this adapter knows that the current source is the demo order model. When
the shared Pesanan model is ready, replace this method's query and preserve
the normalized return shape consumed by the capacity models.
"""

from odoo import api, models


class LayananKapasitas(models.AbstractModel):
    _name = "catering.capacity.service"
    _description = "Layanan Kapasitas (Adapter Mock)"

    @api.model
    def get_active_order_data(self, capacity_slot):
        """Return normalized active order data for one slot.

        Each result represents one catering order. `jumlah_porsi` is the
        per-person catering portion count; menu component lines are returned
        separately for the operational menu recap and must not be added back
        into capacity usage.
        """
        orders = self.env["catering.capacity.mock.order"].search(
            [
                ("kapasitas_id", "=", capacity_slot.id),
                ("status_administrasi", "in", ["draf", "terkonfirmasi", "berubah"]),
            ]
        )
        return [
            {
                "referensi": order.name,
                "jumlah_porsi": order.jumlah_porsi_katering,
                "detail": [
                    {
                        "nama_menu": line.nama_menu,
                        "jumlah_porsi": line.jumlah_porsi,
                    }
                    for line in order.detail_ids
                ],
            }
            for order in orders
        ]
