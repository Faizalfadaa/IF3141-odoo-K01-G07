from odoo import models

class DetailPesanan(models.Model):
    idDetail: str
    jumlahPorsi: int

    def ubahJumlah(self, jumlah) -> None:
        pass

    def getJumlahPorsi(self) -> int:
        pass