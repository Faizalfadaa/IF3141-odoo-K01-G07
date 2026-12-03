from odoo import Command, fields
from odoo.tests.common import TransactionCase


class TestCapacitySummary(TransactionCase):
    """F-14 aggregation checks using only explicitly marked mock orders."""

    def test_summary_counts_active_catering_portions_and_menu_lines(self):
        service_date = fields.Date.from_string("2030-06-15")
        capacity_model = self.env["catering.capacity.slot"]
        order_model = self.env["catering.capacity.mock.order"]

        morning = capacity_model.create(
            {
                "tanggal_berlaku": service_date,
                "mulai_rentang": 9.0,
                "akhir_rentang": 10.0,
                "batas_porsi": 200,
                "ambang_peringatan_persen": 80.0,
            }
        )
        afternoon = capacity_model.create(
            {
                "tanggal_berlaku": service_date,
                "mulai_rentang": 13.0,
                "akhir_rentang": 14.0,
                "batas_porsi": 100,
                "ambang_peringatan_persen": 80.0,
            }
        )

        def add_order(reference, slot, portions, state, lines):
            order_model.create(
                {
                    "name": reference,
                    "kapasitas_id": slot.id,
                    "jumlah_porsi_katering": portions,
                    "status_administrasi": state,
                    "detail_ids": [
                        Command.create({"nama_menu": menu, "jumlah_porsi": amount})
                        for menu, amount in lines
                    ],
                }
            )

        add_order(
            "TEST-001", morning, 100, "terkonfirmasi",
            [("Nasi", 100), ("Ayam", 100), ("Sayur", 100)],
        )
        add_order("TEST-002", morning, 60, "draf", [("Nasi", 60), ("Ayam", 60)])
        add_order("TEST-003", morning, 25, "berubah", [("Nasi", 25), ("Sayur", 25)])
        add_order("TEST-004", morning, 30, "dibatalkan", [("Nasi", 30), ("Ayam", 30)])
        add_order("TEST-005", afternoon, 80, "terkonfirmasi", [("Nasi", 80), ("Ayam", 80)])

        wizard = self.env["catering.capacity.summary.wizard"].create(
            {"tanggal": service_date}
        )

        self.assertEqual(wizard.jumlah_pesanan_aktif, 4)
        self.assertEqual(wizard.total_porsi_aktif, 265)
        self.assertEqual(wizard.total_batas_kapasitas, 300)
        self.assertEqual(wizard.total_sisa_kapasitas, 35)
        self.assertAlmostEqual(wizard.pemanfaatan_persen, 265 / 300 * 100)
        self.assertIn("Nasi: 265 porsi", wizard.rekap_menu)
        self.assertIn("Ayam: 240 porsi", wizard.rekap_menu)
        self.assertIn("Sayur: 125 porsi", wizard.rekap_menu)

        # The first order has three 100-portion menu components, but occupies
        # only 100 catering portions in the capacity calculation.
        self.assertEqual(morning.porsi_terpakai, 185)
        self.assertEqual(morning.jumlah_pesanan_aktif, 3)
        self.assertEqual(morning.status_kapasitas, "mendekati_batas")
        self.assertEqual(afternoon.status_kapasitas, "mendekati_batas")
