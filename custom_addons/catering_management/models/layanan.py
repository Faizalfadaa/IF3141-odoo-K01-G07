from odoo import models
from odoo.exceptions import AccessError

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
