from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class AssessmentWorkflow(models.AbstractModel):
    _name = 'cst.assessment.workflow'
    _description = 'Assessment workflow protections'
    _inherit = 'cst.mixin.company'

    state = fields.Selection([('draft', 'Draft'), ('review', 'In review'), ('closed', 'Closed')],
                             required=True, default='draft', readonly=True)
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    reviewer_id = fields.Many2one('res.users', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, values):
        records = super().create([dict(vals, state='draft', submitted_by_id=False, reviewer_id=False)
                                  for vals in values])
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
        if (set(vals) & {'company_id', 'state', 'submitted_by_id', 'reviewer_id'}
                or any(record.state != 'draft' for record in self)):
            raise AccessError(_('Only draft details can be edited. Use the workflow for transitions.'))
        return super().write(vals)

    def action_submit(self):
        self.ensure_one()
        self._lock()
        if self.state != 'draft':
            raise UserError(_('Only a draft can be submitted.'))
        self._validate_submission()
        super().write({'state': 'review', 'submitted_by_id': self.env.uid})
        self._audit('submitted')

    def _review(self, close):
        self.ensure_one()
        self._lock()
        if self.state != 'review':
            raise UserError(_('The record must be in review.'))
        if (not self.env.user.has_group('cst_assessment.group_assessment_reviewer')
                or self.env.user in (self.create_uid | self.submitted_by_id | self._responsible_user())):
            raise AccessError(_('An independent assessor must review this record.'))
        if close:
            self._validate_submission()
        super().write({'state': 'closed' if close else 'draft', 'reviewer_id': self.env.uid})
        self._audit('closed' if close else 'returned')

    def action_close(self):
        self._review(True)

    def action_return(self):
        self._review(False)


class AssessmentProgram(models.Model):
    _name = 'cst.assessment.program'
    _description = 'Compliance assessment program'
    _inherit = 'cst.mixin.company'

    name = fields.Char(required=True)
    version_id = fields.Many2one('cst.standard.version', check_company=True, required=True, ondelete='restrict')
    process_id = fields.Many2one('cst.process', check_company=True, ondelete='restrict')
    due_date = fields.Date()
    assessment_ids = fields.One2many('cst.assessment', 'program_id')
    closed_count = fields.Integer(compute='_compute_progress')

    @api.depends('assessment_ids.state')
    def _compute_progress(self):
        for program in self:
            program.closed_count = len(program.assessment_ids.filtered(lambda record: record.state == 'closed'))

    @api.constrains('version_id', 'process_id')
    def _check_scope(self):
        for program in self:
            program.version_id.check_access('read')
            program.process_id.check_access('read')
            if program.version_id.state != 'published':
                raise ValidationError(_('Choose a published framework version.'))

    def write(self, vals):
        if set(vals) & {'company_id', 'version_id', 'process_id'}:
            raise AccessError(_('The program scope is fixed at creation.'))
        return super().write(vals)


class Assessment(models.Model):
    _name = 'cst.assessment'
    _description = 'Requirement assessment'
    _inherit = 'cst.assessment.workflow'

    program_id = fields.Many2one('cst.assessment.program', required=True, check_company=True, ondelete='restrict')
    requirement_id = fields.Many2one('cst.requirement', required=True, check_company=True, ondelete='restrict')
    responsible_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    name = fields.Char(related='requirement_id.name')
    due_date = fields.Date()
    outcome = fields.Selection([('conform', 'Conform'), ('gap', 'Nonconformity'),
                                ('excluded', 'Not applicable')])
    rationale = fields.Text()
    sample = fields.Text()
    evidence_ids = fields.Many2many('cst.evidence.version', check_company=True)
    evidence_count = fields.Integer(compute='_compute_evidence_count')
    finding_ids = fields.One2many('cst.assessment.finding', 'assessment_id')
    _unique_requirement = models.Constraint('UNIQUE(program_id, requirement_id)', 'Assess once per program.')

    @api.depends('evidence_ids')
    def _compute_evidence_count(self):
        for assessment in self:
            assessment.evidence_count = len(assessment.evidence_ids)

    @api.constrains('company_id', 'program_id', 'requirement_id', 'responsible_id', 'evidence_ids')
    def _check_scope(self):
        for assessment in self:
            assessment.program_id.check_access('read')
            assessment.requirement_id.check_access('read')
            assessment.evidence_ids.check_access('read')
            if assessment.program_id.version_id != assessment.requirement_id.version_id:
                raise ValidationError(_('The requirement must belong to the program framework version.'))
            if assessment.company_id not in assessment.responsible_id.company_ids:
                raise ValidationError(_('The responsible user must belong to the company.'))

    def write(self, vals):
        if set(vals) & {'program_id', 'requirement_id'}:
            raise AccessError(_('The requirement and program are fixed.'))
        return super().write(vals)

    def _responsible_user(self):
        return self.responsible_id

    def _validate_submission(self):
        self.evidence_ids.check_access('read')
        if not self.outcome or not (self.rationale or '').strip():
            raise UserError(_('Record an outcome and rationale.'))
        if self.outcome == 'conform' and not self.evidence_ids:
            raise UserError(_('Conformity requires approved evidence.'))
        if any(version.state != 'approved' for version in self.evidence_ids):
            raise UserError(_('All referenced evidence must be approved.'))
        if self.outcome == 'gap' and not self.finding_ids:
            raise UserError(_('Record at least one finding for a nonconformity.'))
        if self.outcome == 'excluded':
            applicability = self.env['cst.applicability'].search([
                ('company_id', '=', self.company_id.id), ('requirement_id', '=', self.requirement_id.id),
                ('status', '=', 'excluded'),
            ], limit=1)
            if (self.requirement_id.mandatory or not applicability
                    or (applicability.process_id and applicability.process_id != self.program_id.process_id)):
                raise UserError(_('Exclusion requires an applicable approved-scope exclusion record.'))


class Finding(models.Model):
    _name = 'cst.assessment.finding'
    _description = 'Assessment finding and corrective action'
    _inherit = 'cst.assessment.workflow'

    assessment_id = fields.Many2one('cst.assessment', required=True, check_company=True, ondelete='restrict')
    name = fields.Char(required=True)
    severity = fields.Selection([('minor', 'Minor'), ('major', 'Major'), ('critical', 'Critical')],
                                default='minor', required=True)
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    due_date = fields.Date(required=True)
    control_id = fields.Many2one('cst.control', check_company=True, ondelete='restrict')
    cause = fields.Text()
    corrective_action = fields.Text()
    effectiveness = fields.Text()
    evidence_version_id = fields.Many2one('cst.evidence.version', check_company=True, ondelete='restrict')

    @api.constrains('company_id', 'assessment_id', 'owner_id', 'control_id', 'evidence_version_id')
    def _check_scope(self):
        for finding in self:
            finding.assessment_id.check_access('read')
            finding.control_id.check_access('read')
            finding.evidence_version_id.check_access('read')
            if finding.company_id not in finding.owner_id.company_ids:
                raise ValidationError(_('The finding owner must belong to the company.'))

    def write(self, vals):
        if 'assessment_id' in vals:
            raise AccessError(_('The source assessment is fixed.'))
        return super().write(vals)

    def _responsible_user(self):
        return self.owner_id

    def _validate_submission(self):
        self.evidence_version_id.check_access('read')
        if (not all((value or '').strip() for value in (self.cause, self.corrective_action, self.effectiveness))
                or self.evidence_version_id.state != 'approved'):
            raise UserError(_('Record root cause, corrective action, effectiveness and approved evidence.'))
