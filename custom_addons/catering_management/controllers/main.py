from odoo import http
from odoo.http import request

from odoo.addons.web.controllers.home import Home


class HomeLogAkses(Home):
    @http.route()
    def web_login(self, *args, **kw):
        response = super().web_login(*args, **kw)
        if request.httprequest.method == "POST" and kw.get("login"):
            berhasil = bool(request.params.get("login_success"))
            request.env["catering.layanan"].sudo().catatLogAkses(kw["login"], berhasil)
        return response
