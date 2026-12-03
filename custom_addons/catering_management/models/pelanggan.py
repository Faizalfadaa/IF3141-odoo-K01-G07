from odoo import models

class Pelanggan(models.Model):
    _name = "catering.pelanggan"
    idPelanggan: str
    nama: str
    nomorTelepon: str

    def perbaruiKontak(self, data) -> None:
        pass