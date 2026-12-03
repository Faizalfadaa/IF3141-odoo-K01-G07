from datetime import time
from odoo import models
from .pengguna import Pengguna
from .pesanan import Pesanan

class LayananAkun(models.AbstractModel):
    _name = "catering.layanan"
    def autentikasi(self, username, sandi) -> bool:
        pass

    def cekHakAkses(self, pengguna, aksi) -> bool:
        pass

    def tambahPengguna(self, data) -> Pengguna:
        pass

    def ubahPengguna(self, id, data) -> None:
        pass

    def nonaktifkanPengguna(self, id) -> None:
        pass

    def aturUlangSandi(self, id) -> None:
        pass

    def catatLogAkses(self, username, hasil) -> None:
        pass

class LayananPesanan(models.AbstractModel):
    _name = "catering.layanan.pesanan"
    batasWaktuPenerimaanH1: time

    def buatPesanan(self, data) -> Pesanan:
        pass

    def validasiPesanan(self, pesanan) -> bool:
        pass

    def konfirmasiPesanan(self, no) -> None:
        pass

    def ubahPesanan(self, no, data, alasan) -> None:
        pass

    def batalkanPesanan(self, no, alasan) -> None:
        pass

    def cariPesanan(self, filter) -> list:
        pass

    def ubahBatasWaktuH1(self, jam) -> None:
        pass

class LayananInformasi(models.AbstractModel):
    _name = "catering.layanan.informasi"
    def rekapDapur(self, tgl, waktu) -> list:
        pass

    def rincianPacking(self, tgl, kemasan) -> list:
        pass

    def tandaiPerubahan(self, no) -> None:
        pass

    def ringkasanDirektur(self, periode) -> list:
        pass

class LayananKapasitas(models.AbstractModel):
    _name = "catering.layanan.kapasitas"
    def aturBatas(self, data) -> None:
        pass

    def hitungTerpakai(self, tgl, waktu) -> int:
        pass

    def hitungSisa(self, tgl, waktu) -> int:
        pass

    def tentukanStatus(self, tgl, waktu) -> str:
        pass

    def buatPeringatan(self, tgl, waktu) -> str:
        pass