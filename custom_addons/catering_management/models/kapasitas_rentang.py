from datetime import date, time
from decimal import Decimal
from odoo import models
from .pengguna import Pengguna

class KapasitasRentang(models.Model):
    _name = "catering.kapasitas.rentang"
    _description = "Kapasitas Rentang"
    idKapasitas: str
    tanggalBerlaku: date
    mulaiRentang: time
    akhirRentang: time
    batasPorsi: int
    ambangPeringatanPersen: Decimal
    ditetapkanOleh: Pengguna

    def hitungSisa(self, terpakai) -> int:
        pass

    def ubahBatas(self, nilai) -> None:
        pass

    def ubahAmbangPersen(self, persen) -> None:
        pass

    def tentukanStatus(self, terpakai) -> str:
        pass