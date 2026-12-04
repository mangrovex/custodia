from uuid import uuid4
from odoo import api, fields, models, _
from odoo.exceptions import AccessError

class AuditEvent(models.Model):
    _name = 'cst.audit.event'
    _description = 'Custodia audit event'
    _inherit = ['cst.mixin.company']
    _order = 'event_at desc, id desc'
    event_uuid = fields.Char(required=True, default=lambda self: str(uuid4()), copy=False)
    event_type = fields.Char(required=True)
    event_at = fields.Datetime(required=True, default=fields.Datetime.now)
    actor_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    resource_model = fields.Char(required=True)
    resource_id = fields.Integer(required=True)
    _unique_uuid = models.Constraint('UNIQUE(event_uuid)', 'Event UUID must be unique.')

    @api.model
    def _record_event(self, event_type, resource):
        resource.ensure_one()
        resource.check_access('read')
        company = resource.company_id
        if company not in self.env.companies:
            raise AccessError(_('Company not authorized.'))
        return self.sudo().create({'event_type': event_type, 'actor_id': self.env.uid,
            'company_id': company.id, 'resource_model': resource._name, 'resource_id': resource.id})

    def write(self, vals):
        raise AccessError(_('Audit events cannot be modified.'))

    @api.ondelete(at_uninstall=False)
    def _prevent_delete(self):
        raise AccessError(_('Audit events cannot be deleted.'))
