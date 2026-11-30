from odoo import models

class Pelanggan(models.Model):
    idPelanggan: str
    nama: str
    nomorTelepon: str

    def perbaruiKontak(self, data) -> None:
        pass