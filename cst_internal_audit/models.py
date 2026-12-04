from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class InternalAudit(models.Model):
    _name = 'cst.internal.audit'
    _description = 'Custodia internal audit'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _order = 'planned_start desc, id desc'

    name = fields.Char(required=True)
    program_id = fields.Many2one('cst.assessment.program', check_company=True, required=True, ondelete='restrict')
    lead_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    team_ids = fields.Many2many('res.users', string='Additional auditors')
    auditee_id = fields.Many2one('res.users', required=True)
    planned_start = fields.Date(required=True)
    planned_end = fields.Date(required=True)
    objective = fields.Text(required=True)
    sampling_method = fields.Text(required=True)
    line_ids = fields.One2many('cst.internal.audit.line', 'audit_id')
    conclusion = fields.Text()
    state = fields.Selection([('planned', 'Planned'), ('fieldwork', 'Fieldwork'),
                              ('review', 'Report review'), ('issued', 'Report issued'),
                              ('closed', 'Closed')], required=True, default='planned', readonly=True, copy=False)
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    issued_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    issued_at = fields.Datetime(readonly=True, copy=False)
    closed_at = fields.Datetime(readonly=True, copy=False)
    report_text = fields.Text(readonly=True, copy=False)
    sample_count = fields.Integer(compute='_compute_progress')
    evaluated_count = fields.Integer(compute='_compute_progress')
    open_findings = fields.Integer(compute='_compute_progress')
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Audit code must be unique per company.')
    _dates = models.Constraint('CHECK(planned_start <= planned_end)', 'End date must follow start date.')

    @api.depends('line_ids.assessment_id.state', 'line_ids.assessment_id.finding_ids.state')
    def _compute_progress(self):
        for audit in self:
            assessments = audit.line_ids.assessment_id
            audit.sample_count = len(audit.line_ids)
            audit.evaluated_count = len(assessments.filtered(lambda item: item.state == 'closed'))
            audit.open_findings = len(assessments.finding_ids.filtered(lambda item: item.state != 'closed'))

    @api.constrains('lead_id', 'team_ids', 'auditee_id', 'company_id', 'program_id')
    def _check_scope(self):
        for audit in self:
            audit.program_id.check_access('read')
            auditors = audit.lead_id | audit.team_ids
            conflicts = audit.auditee_id | audit.program_id.process_id.owner_id
            if auditors & conflicts:
                raise ValidationError(_('Auditors must be independent of the audited process.'))
            for person in auditors | audit.auditee_id:
                if audit.company_id not in person.company_ids:
                    raise ValidationError(_('Participants must belong to the audit company.'))
            for auditor in auditors:
                if not auditor.with_user(auditor).has_group('cst_internal_audit.group_auditor'):
                    raise ValidationError(_('Every auditor must have the Internal Auditor role.'))

    @api.model_create_multi
    def create(self, values):
        records = super().create([
            dict(vals, uuid=self._fields['uuid'].default(self), state='planned', submitted_by_id=False,
                 issued_by_id=False, issued_at=False, closed_at=False, report_text=False)
            for vals in values
        ])
        records._audit('planned')
        return records

    def _audit(self, suffix):
        for record in self:
            self.env['cst.audit.event']._record_event('internal_audit.' + suffix, record)

    def _lock(self):
        self.check_access('write')
        for audit in self.sorted('id'):
            serialize_update(audit)

    def write(self, vals):
        self._lock()
        if set(vals) & {'program_id', 'state', 'report_text', 'submitted_by_id',
                        'issued_by_id', 'issued_at', 'closed_at'}:
            raise AccessError(_('Audit scope and workflow metadata are protected.'))
        for audit in self:
            if self.env.user != audit.lead_id:
                raise AccessError(_('Only the lead auditor may edit the audit.'))
            if audit.state != 'planned' and (audit.state != 'fieldwork' or set(vals) != {'conclusion'}):
                raise AccessError(_('The audit plan is fixed once fieldwork starts.'))
        return super().write(vals)

    def _require_lead(self):
        if self.env.user != self.lead_id:
            raise AccessError(_('Only the lead auditor can perform this action.'))

    def _require_reviewer(self):
        excluded = (self.lead_id | self.team_ids | self.auditee_id | self.create_uid |
                    self.submitted_by_id | self.program_id.process_id.owner_id)
        if not self.env.user.has_group('cst_internal_audit.group_reviewer') or self.env.user in excluded:
            raise AccessError(_('An independent audit reviewer must perform this action.'))

    def action_start(self):
        self.ensure_one()
        self._lock()
        self._require_lead()
        self._check_scope()
        if self.state != 'planned' or not self.line_ids:
            raise UserError(_('A planned audit must have a defined sample.'))
        super().write({'state': 'fieldwork'})
        self._audit('fieldwork')

    def _report_rows(self):
        rows = []
        for line in self.line_ids.sorted(lambda item: (item.assessment_id.requirement_id.code, item.id)):
            assessment = line.assessment_id
            assessment.check_access('read')
            if assessment.state != 'closed':
                raise UserError(_('Every sampled assessment must be closed before report review.'))
            rows.append('%s | %s | %s | %s' % (
                assessment.requirement_id.code, assessment.outcome, line.sample_note,
                ', '.join(str(finding.id) for finding in assessment.finding_ids) or '—'))
        return rows

    def action_submit(self):
        self.ensure_one()
        self._lock()
        self._require_lead()
        if self.state != 'fieldwork' or not (self.conclusion or '').strip():
            raise UserError(_('Document the audit conclusion during fieldwork.'))
        self._report_rows()
        super().write({'state': 'review', 'submitted_by_id': self.env.uid})
        self._audit('submitted')

    def action_return(self):
        self.ensure_one()
        self._lock()
        self._require_reviewer()
        if self.state != 'review':
            raise UserError(_('The report must be in review.'))
        super().write({'state': 'fieldwork'})
        self._audit('returned')

    def action_issue(self):
        self.ensure_one()
        self._lock()
        self._require_reviewer()
        if self.state != 'review':
            raise UserError(_('The report must be in review.'))
        report = '\n'.join([self.code + ' | ' + self.name, self.objective, self.sampling_method,
                            _('Requirement | Outcome | Sample | Finding IDs'),
                            *self._report_rows(), '', self.conclusion])
        super().write({'state': 'issued', 'report_text': report, 'issued_by_id': self.env.uid,
                       'issued_at': fields.Datetime.now()})
        self._audit('issued')

    def action_close(self):
        self.ensure_one()
        self._lock()
        self._require_reviewer()
        if self.state != 'issued' or self.open_findings:
            raise UserError(_('Issue the report and close every linked finding first.'))
        super().write({'state': 'closed', 'closed_at': fields.Datetime.now()})
        self._audit('closed')


class InternalAuditLine(models.Model):
    _name = 'cst.internal.audit.line'
    _description = 'Internal audit sample item'
    _check_company_auto = True

    audit_id = fields.Many2one('cst.internal.audit', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='audit_id.company_id', store=True)
    assessment_id = fields.Many2one('cst.assessment', required=True, check_company=True, ondelete='restrict')
    sample_note = fields.Text(required=True)
    assessment_state = fields.Selection(related='assessment_id.state')
    _unique_assessment = models.Constraint('UNIQUE(audit_id, assessment_id)', 'Assessment is already sampled.')

    def _check_parent_plan(self):
        for audit in self.audit_id.sorted('id'):
            audit._lock()
            audit._require_lead()
            if audit.state != 'planned':
                raise AccessError(_('The audit sample is fixed once fieldwork starts.'))

    @api.constrains('audit_id', 'assessment_id')
    def _check_program(self):
        for line in self:
            line.assessment_id.check_access('read')
            if line.assessment_id.program_id != line.audit_id.program_id:
                raise ValidationError(_('The sample must come from the audit program.'))

    @api.model_create_multi
    def create(self, values):
        records = super().create(values)
        records._check_parent_plan()
        return records

    def write(self, vals):
        if 'audit_id' in vals:
            raise AccessError(_('A sample item cannot move to another audit.'))
        self._check_parent_plan()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _check_delete_plan(self):
        self._check_parent_plan()
