from datetime import datetime
from typing import Any
from odoo import models
from .pengguna import Pengguna

class RiwayatPesanan(models.Model):
    _name = "catering.riwayat.pesanan"
    _description = "Riwayat Pesanan"
    idRiwayat: str
    waktuPerubahan: datetime
    jenisTindakan: str
    dataSebelum: dict[str, Any]
    dataSesudah: dict[str, Any]
    alasan: str | None
    dicatatOleh: Pengguna

    def ringkasan(self) -> str:
        pass