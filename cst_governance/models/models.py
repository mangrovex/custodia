from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError

class Context(models.Model):
    _name = 'cst.context'
    _description = 'Organizational context'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    name = fields.Char(required=True)
    review_date = fields.Date()
    factor_ids = fields.One2many('cst.context.factor','context_id')
    _unique = models.Constraint('UNIQUE(company_id, code)', 'Duplicate context code.')

class Factor(models.Model):
    _name = 'cst.context.factor'
    _description = 'Context factor'
    context_id = fields.Many2one('cst.context', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='context_id.company_id', store=True, index=True)
    name = fields.Char(required=True)
    factor_type = fields.Selection([('strength','Strength'),('weakness','Weakness'),('opportunity','Opportunity'),('threat','Threat')], required=True)
    description = fields.Text()

class Stakeholder(models.Model):
    _name = 'cst.stakeholder'
    _description = 'Interested party'
    _inherit = ['cst.mixin.company']
    _check_company_auto = True
    name = fields.Char(required=True)
    partner_id = fields.Many2one('res.partner', check_company=True)
    expectations = fields.Text()

class Policy(models.Model):
    _name = 'cst.policy'
    _description = 'Security policy'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    name = fields.Char(required=True)
    version_ids = fields.One2many('cst.policy.version','policy_id')
    _unique = models.Constraint('UNIQUE(company_id, code)', 'Duplicate policy code.')

class PolicyVersion(models.Model):
    _name = 'cst.policy.version'
    _description = 'Security policy version'
    policy_id = fields.Many2one('cst.policy', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='policy_id.company_id', store=True, index=True)
    name = fields.Char(required=True)
    content = fields.Text(required=True)
    state = fields.Selection([('draft','Draft'),('approved','Approved')], default='draft', required=True, copy=False)
    approved_by = fields.Many2one('res.users', readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    _unique = models.Constraint('UNIQUE(policy_id, name)', 'Duplicate policy version.')

    @api.model_create_multi
    def create(self, vals_list):
        if any(v.get('state','draft') != 'draft' or v.get('approved_by') or v.get('approved_at') for v in vals_list):
            raise AccessError(_('Create policy versions in draft.'))
        return super().create(vals_list)

    def write(self, vals):
        if {'state','approved_by','approved_at','policy_id'} & vals.keys() or any(r.state != 'draft' for r in self):
            raise AccessError(_('Protected policy version.'))
        return super().write(vals)

    def action_approve(self):
        self.check_access('write')
        if not self.env.user.has_group('cst_core.group_cst_admin'):
            raise AccessError(_('Approval requires authorization.'))
        for rec in self:
            if rec.state != 'draft' or rec.create_uid == self.env.user:
                raise AccessError(_('Independent approval of a draft is required.'))
            super(PolicyVersion, rec).write({'state':'approved','approved_by':self.env.uid,'approved_at':fields.Datetime.now()})
            self.env['cst.audit.event']._record_event('policy.approved', rec)

    @api.ondelete(at_uninstall=False)
    def _protect_approved(self):
        if any(r.state != 'draft' for r in self):
            raise AccessError(_('Approved policy versions cannot be deleted.'))

class Objective(models.Model):
    _name = 'cst.objective'
    _description = 'Security objective'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _check_company_auto = True
    name = fields.Char(required=True)
    process_id = fields.Many2one('cst.process', check_company=True)
    owner_id = fields.Many2one('res.users', required=True, default=lambda self:self.env.user)
    target = fields.Text(required=True)
    due_date = fields.Date()
    _unique = models.Constraint('UNIQUE(company_id, code)', 'Duplicate objective code.')
