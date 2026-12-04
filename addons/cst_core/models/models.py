from uuid import uuid4
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, AccessError

class CompanyMixin(models.AbstractModel):
    _name = 'cst.mixin.company'
    _description = 'Custodia company ownership'
    _check_company_auto = True
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)

class IdentityMixin(models.AbstractModel):
    _name = 'cst.mixin.identity'
    _description = 'Custodia identity'
    uuid = fields.Char(required=True, default=lambda self: str(uuid4()), readonly=True, copy=False, index=True)
    code = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)

    def write(self, vals):
        if 'uuid' in vals or 'company_id' in vals:
            raise AccessError(_('Identity and company cannot be changed.'))
        return super().write(vals)

class Facility(models.Model):
    _name = 'cst.facility'
    _description = 'Custodia facility'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _check_company_auto = True
    name = fields.Char(required=True)
    description = fields.Text()
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Code must be unique per company.')
    _unique_uuid = models.Constraint('UNIQUE(uuid)', 'UUID must be unique.')

class Process(models.Model):
    _name = 'cst.process'
    _description = 'Custodia process'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _check_company_auto = True
    _parent_store = True
    name = fields.Char(required=True)
    description = fields.Text()
    parent_id = fields.Many2one('cst.process', check_company=True, ondelete='restrict')
    parent_path = fields.Char(index=True)
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    facility_ids = fields.Many2many('cst.facility', check_company=True)
    criticality = fields.Selection([('low','Low'),('medium','Medium'),('high','High')], default='medium', required=True)
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Code must be unique per company.')
    _unique_uuid = models.Constraint('UNIQUE(uuid)', 'UUID must be unique.')

    @api.constrains('parent_id')
    def _check_parent(self):
        if self._has_cycle():
            raise ValidationError(_('Process hierarchy cannot contain cycles.'))

    @api.constrains('owner_id','company_id')
    def _check_owner(self):
        for rec in self:
            if rec.company_id not in rec.owner_id.company_ids:
                raise ValidationError(_('Owner must have access to the company.'))
