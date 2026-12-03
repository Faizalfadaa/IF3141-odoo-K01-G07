from odoo import models

class DetailPesanan(models.Model):
    _name = "catering.detail.pesanan"
    idDetail: str
    jumlahPorsi: int

    def ubahJumlah(self, jumlah) -> None:
        pass

    def getJumlahPorsi(self) -> int:
        pass