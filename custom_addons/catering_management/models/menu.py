from odoo import models

class Menu(models.Model):
    _name = "catering.menu"
    idMenu: str
    namaMenu: str
    kelompokMenu: str

    def perbaruiData(self, data) -> None:
        pass