from odoo import models

class DetailPesanan(models.Model):
    _name = "catering.detail.pesanan"
    _description = "Detail Pesanan"
    idDetail: str
    jumlahPorsi: int

    def ubahJumlah(self, jumlah) -> None:
        pass

    def getJumlahPorsi(self) -> int:
        pass