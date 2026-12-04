from datetime import datetime
from odoo import models
from .pengguna import Pengguna

class Pesanan(models.Model):
    _name = "catering.pesanan"
    _description = "Pesanan"
    noPesanan: str
    tanggalWaktuPenyediaan: datetime
    waktuPencatatan: datetime
    jumlahPorsiKatering: int
    caraSerah: str
    alamatPengantaran: str | None
    jenisKemasan: str
    catatanKhusus: str | None
    statusAdministrasi: str
    dibuatOleh: Pengguna

    def totalPorsi(self) -> int:
        pass

    def konfirmasi(self) -> None:
        pass

    def ubah(self, data) -> None:
        pass

    def batalkan(self) -> None:
        pass