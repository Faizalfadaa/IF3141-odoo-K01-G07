from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Pengguna(models.Model):
    _name = "catering.pengguna"
    _description = "Pengguna Warung Dalaraos"

    id_pengguna = fields.Char(string="ID Pengguna", required=True)
    username = fields.Char(string="Username", required=True)
    sandi_hash = fields.Char(string="Sandi Hash")
    nama = fields.Char(string="Nama", required=True)
    peran = fields.Selection(
        [
            ("kepala_kantor", "Kepala Kantor"),
            ("admin", "Tim Admin"),
            ("direktur", "Direktur Operasional"),
            ("dapur", "Tim Dapur"),
            ("packing", "Tim Packing"),
        ],
        string="Peran",
        required=True,
    )
    aktif = fields.Boolean(string="Aktif", default=True)

    def ubahPeran(self, peran) -> None:
        for rec in self:
            rec.peran = peran

    def nonaktifkan(self) -> None:
        for rec in self:
            rec.aktif = False


class ResUsersDalaraos(models.Model):
    """Perluasan model autentikasi Odoo (res.users) untuk FR-01 & FR-02."""
    _inherit = "res.users"

    dalaraos_role = fields.Selection(
        [
            ("kepala_kantor", "Kepala Kantor"),
            ("admin", "Tim Admin"),
            ("direktur", "Direktur Operasional"),
            ("dapur", "Tim Dapur"),
            ("packing", "Tim Packing"),
        ],
        string="Peran Warung Dalaraos",
        compute="_compute_dalaraos_role",
        inverse="_inverse_dalaraos_role",
        store=False,
    )

    dalaraos_password = fields.Char(
        string="Kata Sandi Awal",
        store=False,
        help="Isi kata sandi awal (minimal 8 karakter) saat membuat atau mereset akun.",
    )

    @api.depends("groups_id")
    def _compute_dalaraos_role(self):
        role_map = {
            "catering_management.group_dalaraos_kepala_kantor": "kepala_kantor",
            "catering_management.group_dalaraos_admin": "admin",
            "catering_management.group_dalaraos_direktur": "direktur",
            "catering_management.group_dalaraos_dapur": "dapur",
            "catering_management.group_dalaraos_packing": "packing",
        }
        for user in self:
            found = False
            for xml_id, role_key in role_map.items():
                group = self.env.ref(xml_id, raise_if_not_found=False)
                if group and group in user.groups_id:
                    found = role_key
                    break
            user.dalaraos_role = found

    def _inverse_dalaraos_role(self):
        role_to_xml = {
            "kepala_kantor": "catering_management.group_dalaraos_kepala_kantor",
            "admin": "catering_management.group_dalaraos_admin",
            "direktur": "catering_management.group_dalaraos_direktur",
            "dapur": "catering_management.group_dalaraos_dapur",
            "packing": "catering_management.group_dalaraos_packing",
        }
        all_dalaraos_groups = self.env["res.groups"]
        for xml_id in role_to_xml.values():
            grp = self.env.ref(xml_id, raise_if_not_found=False)
            if grp:
                all_dalaraos_groups |= grp

        for user in self:
            commands = [(3, g.id) for g in all_dalaraos_groups if g in user.groups_id]
            if user.dalaraos_role and user.dalaraos_role in role_to_xml:
                target_group = self.env.ref(role_to_xml[user.dalaraos_role])
                commands.append((4, target_group.id))
            if commands:
                user.sudo().write({"groups_id": commands})

    @api.model_create_multi
    def create(self, vals_list):
        passwords = []
        for vals in vals_list:
            # Validasi 1: Username tidak boleh kosong/spasi saja & tidak boleh duplikat
            login = (vals.get("login") or "").strip()
            if not login:
                raise ValidationError("Username / Email wajib diisi.")
            vals["login"] = login
            if self.sudo().search_count([("login", "=", login)]) > 0:
                raise ValidationError(f"Username '{login}' sudah terdaftar. Gunakan username lain.")

            # Validasi 2: Kata sandi awal minimal 8 karakter jika diisi lewat form Warung Dalaraos
            raw_pwd = vals.pop("dalaraos_password", False)
            if raw_pwd is not False:
                if len(raw_pwd) < 8:
                    raise ValidationError("Kata sandi awal harus terdiri dari minimal 8 karakter.")
                vals["password"] = raw_pwd
            passwords.append(raw_pwd)

        users = super().create(vals_list)
        return users

    def write(self, vals):
        # Validasi 3: Mencegah akun menonaktifkan dirinya sendiri saat sedang login
        if "active" in vals and not vals["active"]:
            if self.env.user in self:
                raise ValidationError("Anda tidak dapat menonaktifkan akun Anda sendiri yang sedang aktif.")

        # Validasi 4: Jika kata sandi baru diisi pada form, periksa panjang minimal 8 karakter
        raw_pwd = vals.pop("dalaraos_password", False)
        if raw_pwd:
            if len(raw_pwd) < 8:
                raise ValidationError("Kata sandi baru harus terdiri dari minimal 8 karakter.")
            vals["password"] = raw_pwd

        return super().write(vals)

    def ubahPeran(self, peran: str) -> None:
        for user in self:
            user.dalaraos_role = peran

    def nonaktifkan(self) -> None:
        for user in self:
            user.active = False