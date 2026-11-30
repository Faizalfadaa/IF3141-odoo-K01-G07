from datetime import datetime
from typing import Any
from odoo import models
from .pengguna import Pengguna

class RiwayatKapasitas(models.Model):
    idRiwayatKapasitas: str
    waktuPerubahan: datetime
    nilaiSebelum: dict[str, Any]
    nilaiSesudah: dict[str, Any]
    dicatatOleh: Pengguna

    def ringkasan(self) -> str:
        pass