from odoo import SUPERUSER_ID, api
from odoo.tools import SQL


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    for model, field in (
        ("catering.menu", "id_menu"),
        ("catering.pelanggan", "id_pelanggan"),
        ("catering.detail.pesanan", "id_detail"),
    ):
        records = env[model].search([(field, "=", False)], order="id")
        table = SQL.identifier(records._table)
        column = SQL.identifier(field)
        for record_id in records.ids:
            reference = env["ir.sequence"].next_by_code(model)
            cr.execute(SQL("UPDATE %s SET %s = %s WHERE id = %s", table, column, reference, record_id))
