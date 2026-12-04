from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAuthAndUserAccess(TransactionCase):
    """Pengujian otomatis FR-01 (Autentikasi & Hak Akses) dan FR-02 (Pengelolaan Pengguna)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_kepala = cls.env.ref("catering_management.group_dalaraos_kepala_kantor")
        cls.group_admin = cls.env.ref("catering_management.group_dalaraos_admin")
        cls.group_direktur = cls.env.ref("catering_management.group_dalaraos_direktur")
        cls.group_dapur = cls.env.ref("catering_management.group_dalaraos_dapur")
        cls.group_packing = cls.env.ref("catering_management.group_dalaraos_packing")

        # Akun uji Kepala Kantor (A-02)
        cls.user_kepala = cls.env["res.users"].create({
            "name": "Uji Kepala Kantor",
            "login": "test_kepala_kantor",
            "password": "password123",
            "groups_id": [(6, 0, [cls.group_kepala.id])],
        })

        # Akun uji Tim Dapur (A-04)
        cls.user_dapur = cls.env["res.users"].create({
            "name": "Uji Tim Dapur",
            "login": "test_tim_dapur",
            "password": "password123",
            "groups_id": [(6, 0, [cls.group_dapur.id])],
        })

        # Akun uji Tim Admin (A-01)
        cls.user_admin = cls.env["res.users"].create({
            "name": "Uji Tim Admin",
            "login": "test_tim_admin",
            "password": "password123",
            "groups_id": [(6, 0, [cls.group_admin.id])],
        })

    def test_01_all_five_roles_exist(self):
        """Memastikan seluruh 5 grup peran Warung Dalaraos terdaftar pada sistem."""
        roles = [
            self.group_kepala,
            self.group_admin,
            self.group_direktur,
            self.group_dapur,
            self.group_packing,
        ]
        for role in roles:
            self.assertTrue(role.exists(), f"Grup peran {role.name} tidak ditemukan.")

    def _buat(self, login, peran):
        return self.env["res.users"].with_user(self.user_kepala).create({
            "name": login, "login": login,
            "dalaraos_role": peran, "dalaraos_password": "password123",
        })

    def test_02_kepala_kantor_can_create_and_assign_role(self):
        user = self._buat("staf_packing_baru", "packing")
        self.assertIn(self.group_packing, user.sudo().groups_id)

    def test_03_kepala_kantor_can_deactivate_and_reset_password(self):
        target = self._buat("staf_sementara", "admin")
        target.write({"dalaraos_password": "password_baru_123", "dalaraos_role": "dapur"})
        self.assertIn(self.group_dapur, target.sudo().groups_id)
        self.assertNotIn(self.group_admin, target.sudo().groups_id)
        wizard = self.env["catering.nonaktif.wizard"].with_user(self.user_kepala).create({"user_id": target.id})
        wizard.action_ya()
        self.assertFalse(target.sudo().active)

    def test_06_tidak_bisa_jadi_superadmin(self):
        self.assertFalse(self.user_kepala.has_group("base.group_system"))
        target = self._buat("staf_biasa", "admin")
        system = self.env.ref("base.group_system")
        with self.assertRaises(AccessError):
            target.write({"groups_id": [(4, system.id)]})
        with self.assertRaises(AccessError):
            self.user_kepala.with_user(self.user_kepala).write({"groups_id": [(4, system.id)]})
        with self.assertRaises(AccessError):
            self.env.ref("base.user_admin").with_user(self.user_kepala).write({"password": "dibajak123"})

    def test_07_validasi(self):
        with self.assertRaises(ValidationError):
            self._buat("peran_sendiri", "dapur").browse(self.user_kepala.id).write({"dalaraos_role": "dapur"})
        with self.assertRaises(ValidationError):
            self.env["res.users"].with_user(self.user_kepala).create(
                {"name": "x", "login": "tanpa_sandi", "dalaraos_role": "dapur"})

    def test_04_non_kepala_kantor_cannot_manage_users(self):
        """FR-01 & FR-02: Tim Dapur dan Tim Admin ditolak saat mencoba membuat akun baru."""
        with self.assertRaises(AccessError):
            self.env["res.users"].with_user(self.user_dapur).create({
                "name": "Akun Ilegal Dapur",
                "login": "ilegal_dapur",
                "groups_id": [(6, 0, [self.group_dapur.id])],
            })

        with self.assertRaises(AccessError):
            self.env["res.users"].with_user(self.user_admin).create({
                "name": "Akun Ilegal Admin",
                "login": "ilegal_admin",
                "groups_id": [(6, 0, [self.group_admin.id])],
            })

    def test_05_dapur_cannot_create_pesanan(self):
        """FR-01: Tim Dapur tidak diizinkan membuat/mengubah data catering.pesanan."""
        with self.assertRaises(AccessError):
            self.env["catering.pesanan"].with_user(self.user_dapur).create({})