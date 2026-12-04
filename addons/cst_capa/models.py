from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class CorrectiveAction(models.Model):
    _name = 'cst.capa'
    _description = 'Corrective, preventive or improvement action'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _order = 'due_date, id'

    name = fields.Char(required=True)
    kind = fields.Selection([('corrective', 'Corrective'), ('preventive', 'Preventive'),
                             ('improvement', 'Improvement')], required=True, default='corrective')
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    due_date = fields.Date(required=True)
    finding_id = fields.Many2one('cst.assessment.finding', check_company=True, ondelete='restrict')
    incident_id = fields.Many2one('cst.incident', check_company=True, ondelete='restrict')
    control_test_id = fields.Many2one('cst.control.test', check_company=True, ondelete='restrict')
    risk_id = fields.Many2one('cst.risk', check_company=True, ondelete='restrict')
    incident_linked = fields.Boolean(compute='_compute_incident_linked', store=True)
    problem = fields.Text(required=True)
    root_cause = fields.Text()
    plan = fields.Text()
    success_criteria = fields.Text()
    implementation = fields.Text()
    lessons = fields.Text()
    evidence_version_id = fields.Many2one('cst.evidence.version', check_company=True, ondelete='restrict')
    state = fields.Selection([('draft', 'Draft'), ('in_progress', 'In progress'),
                              ('review', 'Effectiveness review'), ('closed', 'Closed')],
                             required=True, default='draft', readonly=True, copy=False)
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    completed_at = fields.Datetime(readonly=True, copy=False)
    verification_note = fields.Text(copy=False)
    verification_ids = fields.One2many('cst.capa.verification', 'action_id', readonly=True)
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Action code must be unique per company.')

    @api.depends('incident_id')
    def _compute_incident_linked(self):
        for action in self:
            action.incident_linked = bool(action.incident_id)

    @api.constrains('kind', 'finding_id', 'incident_id', 'control_test_id', 'risk_id',
                    'evidence_version_id', 'company_id', 'owner_id')
    def _check_scope(self):
        for action in self:
            sources = [action.finding_id, action.incident_id, action.control_test_id]
            if sum(bool(source) for source in sources) > 1:
                raise ValidationError(_('Choose one primary source. A risk link is optional.'))
            for source in [*sources, action.risk_id, action.evidence_version_id]:
                source.check_access('read')
            if action.incident_id and not self.env.user.has_group('cst_incident.group_restricted'):
                raise AccessError(_('Incident-linked actions require restricted incident access.'))
            owner = action.owner_id
            owner_session = owner.with_user(owner)
            if (action.company_id not in owner.company_ids
                    or not owner_session.has_group('cst_capa.group_operator')
                    or (action.incident_id and not owner_session.has_group('cst_incident.group_restricted'))):
                raise ValidationError(_('The owner must be authorized for the action and its company.'))

    @api.model_create_multi
    def create(self, values):
        records = self.browse()
        for incoming in values:
            vals = dict(incoming)
            vals.pop('incident_linked', None)
            vals.setdefault('finding_id', self.default_get(['finding_id']).get('finding_id'))
            finding = self.env['cst.assessment.finding'].browse(vals['finding_id'])
            if finding:
                finding.check_access('read')
                serialize_update(finding)
                if finding.state != 'draft':
                    raise UserError(_('Link corrective actions while the finding is in draft.'))
            action = super().create(dict(vals, uuid=self._fields['uuid'].default(self), state='draft',
                                         submitted_by_id=False, completed_at=False))
            action._audit('created')
            records |= action
        return records

    def _audit(self, suffix):
        for action in self:
            self.env['cst.audit.event']._record_event('capa.' + suffix, action)

    def _lock(self):
        self.check_access('write')
        for action in self.sorted('id'):
            serialize_update(action)

    def write(self, vals):
        self._lock()
        if set(vals) & {'state', 'submitted_by_id', 'completed_at', 'finding_id',
                        'incident_id', 'incident_linked', 'control_test_id'}:
            raise AccessError(_('Workflow metadata and primary sources are protected.'))
        for action in self:
            if action.state == 'review':
                if set(vals) - {'verification_note'}:
                    raise AccessError(_('Only verification observations can be edited in review.'))
                action._require_reviewer()
            elif action.state == 'closed' or self.env.user != action.owner_id:
                raise AccessError(_('Only the owner can update an open action outside review.'))
            elif 'verification_note' in vals or (action.state != 'draft' and set(vals) & {'owner_id', 'kind', 'success_criteria'}):
                raise AccessError(_('The owner, type and verification criteria are fixed after planning.'))
        return super().write(vals)

    def _require_reviewer(self):
        if (not self.env.user.has_group('cst_capa.group_reviewer')
                or self.env.user in (self.owner_id | self.submitted_by_id | self.create_uid)):
            raise AccessError(_('An independent effectiveness reviewer must decide.'))

    def action_start(self):
        self.ensure_one()
        self._lock()
        if self.env.user != self.owner_id:
            raise AccessError(_('Only the action owner can start implementation.'))
        if self.state != 'draft' or not all((value or '').strip() for value in
                                           (self.root_cause, self.plan, self.success_criteria)):
            raise UserError(_('Document root cause, plan and measurable success criteria in draft.'))
        if self.kind == 'corrective' and not (self.finding_id or self.incident_id or self.control_test_id):
            raise UserError(_('A corrective action requires a source.'))
        super().write({'state': 'in_progress'})
        self._audit('started')

    def action_submit(self):
        self.ensure_one()
        self._lock()
        if self.env.user != self.owner_id:
            raise AccessError(_('Only the action owner can submit implementation.'))
        self.evidence_version_id.check_access('read')
        if (self.state != 'in_progress' or not (self.implementation or '').strip()
                or self.evidence_version_id.state != 'approved'):
            raise UserError(_('Record implementation and link approved evidence.'))
        if self.verification_ids[:1].evidence_version_id == self.evidence_version_id:
            raise UserError(_('Attach new evidence after an ineffective verification.'))
        super().write({'state': 'review', 'submitted_by_id': self.env.uid, 'verification_note': False})
        self._audit('submitted')

    def _verify(self, effective):
        self.ensure_one()
        self._lock()
        self._require_reviewer()
        self.evidence_version_id.check_access('read')
        if self.state != 'review' or not (self.verification_note or '').strip():
            raise UserError(_('Record an effectiveness observation during review.'))
        self.env['cst.capa.verification'].sudo().create({
            'action_id': self.id, 'reviewer_id': self.env.uid, 'note': self.verification_note,
            'effective': effective, 'evidence_version_id': self.evidence_version_id.id,
        })
        super().write({'state': 'closed' if effective else 'in_progress',
                       'completed_at': fields.Datetime.now() if effective else False,
                       'verification_note': False})
        self._audit('effective' if effective else 'ineffective')

    def action_effective(self):
        self._verify(True)

    def action_ineffective(self):
        self._verify(False)


class Verification(models.Model):
    _name = 'cst.capa.verification'
    _description = 'CAPA effectiveness verification'
    _order = 'id desc'

    action_id = fields.Many2one('cst.capa', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='action_id.company_id', store=True)
    incident_linked = fields.Boolean(related='action_id.incident_linked', store=True)
    reviewer_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    note = fields.Text(required=True)
    effective = fields.Boolean()
    evidence_version_id = fields.Many2one('cst.evidence.version', required=True, ondelete='restrict')


class Finding(models.Model):
    _inherit = 'cst.assessment.finding'

    def _validate_submission(self):
        super()._validate_submission()
        if self.env['cst.capa'].sudo().search_count([
            ('finding_id', '=', self.id), ('state', '!=', 'closed'),
        ], limit=1):
            raise UserError(_('Verify the effectiveness of all linked CAPA actions first.'))
