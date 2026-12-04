from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class Control(models.Model):
    _name = 'cst.control'
    _description = 'Custodia control'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']

    name = fields.Char(required=True)
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    description = fields.Text(required=True)
    kind = fields.Selection([('preventive', 'Preventive'), ('detective', 'Detective'),
                             ('corrective', 'Corrective')], required=True, default='preventive')
    frequency = fields.Selection([('event', 'Per event'), ('daily', 'Daily'), ('monthly', 'Monthly'),
                                  ('quarterly', 'Quarterly'), ('annual', 'Annual')], required=True, default='monthly')
    risk_ids = fields.Many2many('cst.risk', check_company=True)
    requirement_id = fields.Many2one('cst.requirement', check_company=True, ondelete='restrict')
    test_ids = fields.One2many('cst.control.test', 'control_id')
    _code = models.Constraint('UNIQUE(company_id, code)', 'Control code must be unique per company.')

    @api.constrains('company_id', 'owner_id', 'risk_ids', 'requirement_id')
    def _check_scope(self):
        for control in self:
            if control.company_id not in control.owner_id.company_ids:
                raise ValidationError(_('The owner must belong to the control company.'))
            control.risk_ids.check_access('read')
            control.requirement_id.check_access('read')

    @api.model_create_multi
    def create(self, values):
        controls = super().create([dict(vals, uuid=self._fields['uuid'].default(self)) for vals in values])
        for control in controls:
            self.env['cst.audit.event']._record_event('control.created', control)
        return controls

    def write(self, vals):
        result = super().write(vals)
        for control in self:
            self.env['cst.audit.event']._record_event('control.updated', control)
        return result


class ControlTest(models.Model):
    _name = 'cst.control.test'
    _description = 'Custodia control effectiveness test'
    _check_company_auto = True
    _order = 'planned_date desc, id desc'

    name = fields.Char(required=True)
    control_id = fields.Many2one('cst.control', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='control_id.company_id', store=True)
    planned_date = fields.Date(required=True, default=fields.Date.context_today)
    outcome = fields.Selection([('effective', 'Effective'), ('partial', 'Partially effective'),
                                ('ineffective', 'Ineffective')])
    observations = fields.Text()
    corrective_action = fields.Text()
    evidence_version_id = fields.Many2one('cst.evidence.version', check_company=True, ondelete='restrict')
    performed_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    verified_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    state = fields.Selection([('planned', 'Planned'), ('review', 'In review'),
                              ('verified', 'Verified')], required=True, default='planned', readonly=True)

    @api.model_create_multi
    def create(self, values):
        records = super().create([dict(vals, state='planned', performed_by_id=False, verified_by_id=False)
                                  for vals in values])
        records.control_id.check_access('read')
        records.evidence_version_id.check_access('read')
        records._audit('control.test.planned')
        return records

    def _audit(self, event):
        for test in self:
            self.env['cst.audit.event']._record_event(event, test)

    def write(self, vals):
        self.check_access('write')
        if set(vals) & {'control_id', 'state', 'performed_by_id', 'verified_by_id'}:
            raise AccessError(_('Use the control test workflow.'))
        for test in self.sorted('id'):
            serialize_update(test)
            if test.state != 'planned':
                raise AccessError(_('Submitted results are immutable.'))
        result = super().write(vals)
        self.evidence_version_id.check_access('read')
        return result

    def action_submit(self):
        self.ensure_one()
        self.check_access('write')
        serialize_update(self)
        evidence = self.evidence_version_id
        evidence.check_access('read')
        if (self.state != 'planned' or not self.outcome or not (self.observations or '').strip()
                or not evidence or evidence.state != 'approved'
                or (self.outcome != 'effective' and not (self.corrective_action or '').strip())):
            raise UserError(_('Record the result, observations, approved evidence and any corrective action.'))
        super().write({'state': 'review', 'performed_by_id': self.env.uid})
        self._audit('control.test.submitted')

    def action_verify(self):
        self.ensure_one()
        self.check_access('write')
        serialize_update(self)
        if self.state != 'review':
            raise UserError(_('The result must be in review.'))
        if (not self.env.user.has_group('cst_risk.group_risk_reviewer')
                or self.env.user in (self.performed_by_id | self.control_id.owner_id)):
            raise AccessError(_('An independent reviewer must verify the result.'))
        self.evidence_version_id.check_access('read')
        super().write({'state': 'verified', 'verified_by_id': self.env.uid})
        self._audit('control.test.verified')
