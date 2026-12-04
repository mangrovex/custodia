from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class PersonnelWorkflow(models.AbstractModel):
    _name = 'cst.personnel.workflow'
    _description = 'Employee compliance record workflow'
    _inherit = 'cst.mixin.company'

    employee_id = fields.Many2one('hr.employee', required=True, check_company=True, ondelete='restrict')
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    due_date = fields.Date(required=True)
    evidence_version_id = fields.Many2one('cst.evidence.version', check_company=True, ondelete='restrict')
    state = fields.Selection([('draft', 'Draft'), ('review', 'In review'), ('done', 'Confirmed')],
                             required=True, default='draft', readonly=True, copy=False)
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    confirmed_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    confirmed_on = fields.Date(readonly=True, copy=False)
    expires_on = fields.Date(readonly=True, copy=False)
    validity = fields.Selection([('pending', 'Pending'), ('current', 'Current'), ('expired', 'Expired')],
                                compute='_compute_validity')
    _workflow_fields = frozenset({'state', 'submitted_by_id', 'confirmed_by_id', 'confirmed_on', 'expires_on'})

    @api.depends('state', 'expires_on')
    @api.depends_context('tz')
    def _compute_validity(self):
        today = fields.Date.context_today(self)
        for record in self:
            record.validity = ('pending' if record.state != 'done' else
                               'expired' if record.expires_on and record.expires_on < today else 'current')

    def _operator_group(self):
        raise NotImplementedError

    def _reviewer_group(self):
        raise NotImplementedError

    def _validate_submission(self):
        self.employee_id.check_access('read')
        self.evidence_version_id.check_access('read')
        if self.evidence_version_id.state != 'approved':
            raise UserError(_('Approved evidence is required.'))

    def _validity_months(self):
        return 0

    def _validity_start(self, confirmation_date):
        return confirmation_date

    @api.constrains('company_id', 'employee_id', 'owner_id', 'evidence_version_id')
    def _check_scope(self):
        for record in self:
            record.employee_id.check_access('read')
            record.evidence_version_id.check_access('read')
            owner = record.owner_id
            if (record.company_id not in owner.company_ids
                    or not owner.with_user(owner).has_group(record._operator_group())):
                raise ValidationError(_('The responsible user must be authorized in this company.'))

    @api.model_create_multi
    def create(self, values):
        records = super().create([
            dict(dict(vals, **{field: False for field in self._workflow_fields}), state='draft')
            for vals in values
        ])
        records._audit('created')
        return records

    def _audit(self, suffix):
        for record in self:
            self.env['cst.audit.event']._record_event(record._name + '.' + suffix, record)

    def _lock(self):
        self.check_access('write')
        for record in self.sorted('id'):
            serialize_update(record)

    def write(self, vals):
        self._lock()
        if set(vals) & (self._workflow_fields | {'company_id', 'employee_id'}):
            raise AccessError(_('Employee, company and workflow metadata are protected.'))
        for record in self:
            if record.state != 'draft' or record.owner_id != self.env.user:
                raise AccessError(_('Only the responsible user may edit a draft.'))
        return super().write(vals)

    def action_submit(self):
        self.ensure_one()
        self._lock()
        if self.state != 'draft' or self.env.user != self.owner_id:
            raise AccessError(_('Only the responsible user may submit a draft.'))
        self._validate_submission()
        super().write({'state': 'review', 'submitted_by_id': self.env.uid})
        self._audit('submitted')

    def _review(self, confirm):
        self.ensure_one()
        self._lock()
        excluded = self.create_uid | self.owner_id | self.submitted_by_id | self.employee_id.user_id
        if not self.env.user.has_group(self._reviewer_group()) or self.env.user in excluded:
            raise AccessError(_('An independent reviewer is required.'))
        if self.state != 'review':
            raise UserError(_('The record must be in review.'))
        if confirm:
            self._validate_submission()
            today = fields.Date.context_today(self)
            months = self._validity_months()
            super().write({'state': 'done', 'confirmed_by_id': self.env.uid, 'confirmed_on': today,
                           'expires_on': fields.Date.add(self._validity_start(today), months=months) if months else False})
        else:
            super().write({'state': 'draft'})
        self._audit('confirmed' if confirm else 'returned')

    def action_confirm(self):
        self._review(True)

    def action_return(self):
        self._review(False)


class PersonnelCheck(models.Model):
    _name = 'cst.personnel.check'
    _description = 'Personnel security verification'
    _inherit = 'cst.personnel.workflow'
    _order = 'due_date, id'

    name = fields.Char(required=True)
    kind = fields.Selection([('onboarding', 'Onboarding'), ('periodic', 'Periodic'),
                             ('offboarding', 'Offboarding')], required=True, default='onboarding')
    policy_reference = fields.Char()
    scope = fields.Text()
    result = fields.Selection([('complete', 'Checks completed'), ('follow_up', 'Follow-up required')])
    follow_up = fields.Text()
    access_reviewed = fields.Boolean(string='Access review completed')
    validity_months = fields.Integer(default=12, required=True)
    _range = models.Constraint('CHECK(validity_months BETWEEN 1 AND 120)', 'Validity must be 1 to 120 months.')

    def _operator_group(self):
        return 'cst_personnel.group_operator'

    def _reviewer_group(self):
        return 'cst_personnel.group_reviewer'

    def _validity_months(self):
        return 0 if self.kind == 'offboarding' or self.result == 'follow_up' else self.validity_months

    @api.depends('state', 'expires_on', 'result')
    @api.depends_context('tz')
    def _compute_validity(self):
        super()._compute_validity()
        for record in self.filtered(lambda record: record.state == 'done' and record.result == 'follow_up'):
            record.validity = 'pending'

    def _validate_submission(self):
        super()._validate_submission()
        if self.evidence_version_id.classification != 'restricted':
            raise UserError(_('Personnel security evidence must be restricted.'))
        if not self.result or not (self.policy_reference or '').strip() or not (self.scope or '').strip():
            raise UserError(_('Record the applicable policy, scope and result.'))
        if self.result == 'follow_up' and not (self.follow_up or '').strip():
            raise UserError(_('Describe the follow-up required.'))
        if self.kind == 'offboarding' and not self.access_reviewed:
            raise UserError(_('Confirm the access review before submitting offboarding.'))
