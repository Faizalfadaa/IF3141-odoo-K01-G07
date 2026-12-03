from odoo import models

class Pengguna(models.Model):
    _name = "catering.pengguna"
    idPengguna: str
    username: str
    sandiHash: str
    nama: str
    peran: str
    aktif: bool

    def ubahPeran(self, peran) -> None:
        pass

    def nonaktifkan(self) -> None:
        pass