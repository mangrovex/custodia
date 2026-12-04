import base64
import hashlib
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError

class IntegrityCheck(models.Model):
    _name = 'cst.integrity.check'
    _description = 'Custodia file integrity check'
    _inherit = ['cst.mixin.company']
    name = fields.Char(required=True)
    file_data = fields.Binary(required=True, attachment=False)
    digest = fields.Char(readonly=True, copy=False)
    checked_at = fields.Datetime(readonly=True, copy=False)
    result = fields.Selection([('pending','Pending'),('match','Match'),('mismatch','Mismatch')], default='pending', readonly=True, copy=False)

    @api.model
    def _digest(self, value):
        try:
            raw = base64.b64decode(value or b'', validate=True)
        except (ValueError, TypeError):
            raise ValidationError(_('Invalid file encoding.'))
        if not raw or len(raw) > 10 * 1024 * 1024:
            raise ValidationError(_('File must be between 1 byte and 10 MiB.'))
        return hashlib.sha256(raw).hexdigest()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.update(digest=self._digest(vals.get('file_data')), result='pending', checked_at=False)
        records = super().create(vals_list)
        for rec in records:
            self.env['cst.audit.event']._record_event('integrity.baseline.created', rec)
        return records

    def write(self, vals):
        if set(vals) & {'file_data','digest','result','checked_at','company_id'}:
            raise AccessError(_('Integrity baseline and results are protected.'))
        return super().write(vals)

    def action_verify(self):
        self.check_access('write')
        for rec in self:
            result = 'match' if rec._digest(rec.with_context(bin_size=False).file_data) == rec.digest else 'mismatch'
            super(IntegrityCheck, rec).write({'result':result,'checked_at':fields.Datetime.now()})
            self.env['cst.audit.event']._record_event('integrity.'+result, rec)
