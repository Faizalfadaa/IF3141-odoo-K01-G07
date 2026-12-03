{
    "name": "Catering Management",
    "summary": "Sistem Informasi Pemesanan Katering Terintegrasi",
    "version": "17.0.1.0.0",
    "category": "Operations",
    "license": "LGPL-3",
    "depends": ["base"],
    "data": [],
    "installable": True,
    "application": True,
    "auto_install": False,
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/user_views.xml",
        "views/menus.xml",
        "data/seed_users.xml",
    ],
}