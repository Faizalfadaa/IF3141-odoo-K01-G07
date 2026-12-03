{
    "name": "Catering Management",
    "summary": "Kapasitas katering F-11–F-14 dengan data mock sementara",
    "version": "17.0.1.0.0",
    "category": "Operations",
    "license": "LGPL-3",
    "author": "Kelompok 07",
    "depends": ["base"],
    "data": [
        "security/capacity_security.xml",
        "security/ir.model.access.csv",
        "views/capacity_views.xml",
        "views/mock_order_views.xml",
        "views/capacity_menus.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
