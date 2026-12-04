import json
import base64

from odoo import http
from odoo.exceptions import AccessError
from odoo.http import content_disposition, request


class EvidenceExport(http.Controller):
    @http.route('/custodia/evidence/<int:version_id>/file', type='http', auth='user', methods=['GET'])
    def download(self, version_id):
        version = request.env['cst.evidence.version'].browse(version_id).exists()
        if not version:
            return request.not_found()
        try:
            payload = version._payload()
        except AccessError:
            return request.not_found()
        if not payload:
            return request.not_found()
        version._audit('evidence.file.downloaded')
        return request.make_response(
            base64.b64decode(payload),
            headers=[('Content-Type', 'application/octet-stream'),
                     ('Content-Disposition', content_disposition(version.filename)),
                     ('X-Content-Type-Options', 'nosniff'), ('Cache-Control', 'no-store')],
        )
    @http.route('/custodia/evidence/<int:version_id>/manifest', type='http', auth='user', methods=['GET'])
    def manifest(self, version_id):
        version = request.env['cst.evidence.version'].browse(version_id).exists()
        if not version:
            return request.not_found()
        try:
            version.check_access('read')
        except AccessError:
            return request.not_found()
        data = {'uuid': version.evidence_id.uuid, 'version': version.number,
                'filename': version.filename, 'sha256': version.digest, 'state': version.state}
        version._audit('evidence.manifest.exported')
        return request.make_response(
            json.dumps(data, ensure_ascii=False),
            headers=[('Content-Type', 'application/json; charset=utf-8'),
                     ('Content-Disposition', 'attachment; filename="evidence-manifest.json"'),
                     ('Cache-Control', 'no-store')],
        )
