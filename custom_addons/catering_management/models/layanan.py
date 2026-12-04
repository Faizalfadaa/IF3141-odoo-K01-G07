from datetime import time
from odoo import models
from odoo.exceptions import AccessError
from .pengguna import Pengguna
from .pesanan import Pesanan

class LayananAkun(models.AbstractModel):
    _name = "catering.layanan"
    _description = "Layanan Akun"

    # autentikasi(username, sandi) dijalankan oleh halaman login bawaan Odoo.

    def cekHakAkses(self, pengguna, aksi) -> bool:
        return aksi == "kelola_pengguna" and pengguna.dalaraos_role == "kepala_kantor"

    def tambahPengguna(self, data) -> int:
        return self.env["res.users"].create(data).id

    def ubahPengguna(self, id, data) -> None:
        self.env["res.users"].browse(id).write(data)

    def nonaktifkanPengguna(self, id) -> None:
        self.env["res.users"].browse(id).nonaktifkan()

    def aturUlangSandi(self, id, sandi) -> None:
        self.env["res.users"].browse(id).write({"dalaraos_password": sandi})

    def catatLogAkses(self, username, hasil) -> None:
        if not self.env.su:
            raise AccessError("Log akses hanya dicatat oleh sistem.")
        user = self.env["res.users"].search([("login", "=", username)], limit=1)
        self.env["catering.log.akses"].create({
            "username_input": username,
            "user_id": user.id,
            "hasil": "berhasil" if hasil else "gagal",
        })

class LayananPesanan(models.AbstractModel):
    _name = "catering.layanan.pesanan"
    _description = "Layanan Pesanan"
    batasWaktuPenerimaanH1: time

    def buatPesanan(self, data) -> Pesanan:
        return self.env["catering.pesanan"].create(data)

    def validasiPesanan(self, pesanan) -> bool:
        pesanan.ensure_one()
        pesanan._periksa_data_pesanan()
        return True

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
    _description = "Layanan Informasi"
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
    _description = "Layanan Kapasitas"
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