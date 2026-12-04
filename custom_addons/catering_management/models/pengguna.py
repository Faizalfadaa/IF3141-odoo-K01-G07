from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

PERAN = [
    ("kepala_kantor", "Kepala Kantor"),
    ("admin", "Tim Admin"),
    ("direktur", "Direktur Operasional"),
    ("dapur", "Tim Dapur"),
    ("packing", "Tim Packing"),
]
GRUP = {key: "catering_management.group_dalaraos_%s" % key for key, _label in PERAN}
# Satu-satunya kolom akun yang boleh diubah Kepala Kantor
KOLOM_KELOLA = {"name", "login", "active", "password", "dalaraos_password", "dalaraos_role"}


class ResUsersDalaraos(models.Model):
    """Perluasan model autentikasi Odoo (res.users) untuk FR-01 & FR-02."""

    _inherit = "res.users"

    dalaraos_role = fields.Selection(
        PERAN,
        string="Peran Warung Dalaraos",
        compute="_compute_dalaraos_role",
        inverse="_inverse_dalaraos_role",
    )
    dalaraos_password = fields.Char(string="Kata Sandi Awal", store=False)

    @api.depends("groups_id")
    def _compute_dalaraos_role(self):
        for user in self:
            groups = user.sudo().groups_id
            user.dalaraos_role = next(
                (k for k, x in GRUP.items() if self.env.ref(x) in groups), False
            )

    def _inverse_dalaraos_role(self):
        for user in self:
            role = user.dalaraos_role
            commands = [(3, self.env.ref(x).id) for k, x in GRUP.items() if k != role]
            if role:
                commands.append((4, self.env.ref(GRUP[role]).id))
            user.sudo().write({"groups_id": commands})

    def _is_pengelola(self):
        """Kepala Kantor yang bukan superadmin."""
        return (
            not self.env.su
            and self.env.user.has_group(GRUP["kepala_kantor"])
            and not self.env.user.has_group("base.group_system")
        )

    @staticmethod
    def _siapkan_sandi(vals):
        if "dalaraos_password" in vals:
            sandi = vals.pop("dalaraos_password")
            if sandi:
                vals["password"] = sandi
        if "password" in vals and len(vals["password"] or "") < 8:
            raise ValidationError("Kata sandi harus terdiri dari minimal 8 karakter.")

    @api.model_create_multi
    def create(self, vals_list):
        pengelola = self._is_pengelola()
        bersih = []
        for vals in vals_list:
            vals = dict(vals)
            if pengelola and set(vals) - KOLOM_KELOLA:
                raise AccessError("Kolom tersebut tidak boleh diatur oleh Kepala Kantor.")
            if "login" in vals:
                vals["login"] = (vals["login"] or "").strip()
                if not vals["login"]:
                    raise ValidationError("Username wajib diisi.")
                if self.sudo().with_context(active_test=False).search_count(
                    [("login", "=", vals["login"])]
                ):
                    raise ValidationError("Username '%s' sudah terdaftar." % vals["login"])
            dari_form = pengelola or "dalaraos_role" in vals
            self._siapkan_sandi(vals)
            if dari_form and not vals.get("password"):
                raise ValidationError("Kata sandi awal wajib diisi.")
            if pengelola:
                if not vals.get("dalaraos_role"):
                    raise ValidationError("Peran wajib dipilih.")
                vals["groups_id"] = [(6, 0, [self.env.ref("base.group_user").id])]
            bersih.append(vals)
        if not pengelola:
            return super().create(bersih)
        # sudo: aman karena kolom sudah dibatasi di atas
        users = super(ResUsersDalaraos, self.sudo().with_context(no_reset_password=True)).create(bersih)
        return users.sudo(False)

    def write(self, vals):
        vals = dict(vals)
        if not self.env.su and self.env.user in self:
            peran_baru = vals.get("dalaraos_role", self.env.user.dalaraos_role)
            if ("active" in vals and not vals["active"]) or peran_baru != self.env.user.dalaraos_role:
                raise ValidationError("Anda tidak dapat menonaktifkan atau mengubah peran akun sendiri.")
        self._siapkan_sandi(vals)
        if vals and self._is_pengelola():
            if set(vals) - KOLOM_KELOLA:
                # di luar kolom kelola, hanya boleh preferensi akun sendiri
                if self == self.env.user and not set(vals) - set(self.SELF_WRITEABLE_FIELDS):
                    return super().write(vals)
                raise AccessError("Kolom tersebut tidak boleh diubah oleh Kepala Kantor.")
            for user in self.sudo():
                if user.has_group("base.group_system") or not user.has_group("base.group_user"):
                    raise AccessError("Akun sistem tidak dapat diubah oleh Kepala Kantor.")
            return super(ResUsersDalaraos, self.sudo()).write(vals)
        return super().write(vals)

    def _cek_pengelola(self):
        if not (self.env.user.has_group(GRUP["kepala_kantor"]) or self.env.is_system()):
            raise AccessError("Hanya Kepala Kantor yang berwenang.")

    def _buka_wizard(self, model, judul):
        self.ensure_one()
        self._cek_pengelola()
        return {
            "type": "ir.actions.act_window",
            "name": judul,
            "res_model": model,
            "view_mode": "form",
            "target": "new",
            "context": {"default_user_id": self.id},
        }

    def action_dalaraos_nonaktifkan(self):
        return self._buka_wizard("catering.nonaktif.wizard", "Nonaktifkan Akun")

    def action_dalaraos_atur_ulang(self):
        return self._buka_wizard("catering.sandi.wizard", "Atur Ulang Kata Sandi")

    def action_dalaraos_aktifkan(self):
        self._cek_pengelola()
        self.write({"active": True})

    def ubahPeran(self, peran: str) -> None:
        self.write({"dalaraos_role": peran})

    def nonaktifkan(self) -> None:
        self.write({"active": False})


# Kelas "Pengguna" pada class diagram diwujudkan oleh res.users
Pengguna = ResUsersDalaraos
