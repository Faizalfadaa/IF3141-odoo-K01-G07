from odoo import models

class Menu(models.Model):
    idMenu: str
    namaMenu: str
    kelompokMenu: str

    def perbaruiData(self, data) -> None:
        pass