{
    "name": "Catering Management",
    "summary": "Sistem Informasi Pemesanan Katering Terintegrasi",
    "version": "17.0.1.1.0",
    "category": "Operations",
    "license": "LGPL-3",
    "depends": ["base", "web"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/user_views.xml",
        "views/auth_views.xml",
        "views/login_views.xml",
        "views/menus.xml",
        "data/seed_users.xml",
    ],
    "installable": True,
    "application": True,
    "assets": {
        "web.assets_backend": ["catering_management/static/src/css/dalaraos.scss"],
        "web.assets_frontend": ["catering_management/static/src/css/dalaraos.scss"],
    },
}
