from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class SecurityIncident(models.Model):
    _name = 'cst.incident'
    _description = 'Custodia security incident'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _order = 'occurred_at desc, id desc'

    name = fields.Char(required=True)
    occurred_at = fields.Datetime(required=True, default=fields.Datetime.now)
    kind = fields.Selection([('physical', 'Physical security'), ('information', 'Information security'),
                             ('operational', 'Operational security'), ('other', 'Other')],
                            required=True, default='other')
    severity = fields.Selection([('low', 'Low'), ('medium', 'Medium'),
                                 ('high', 'High'), ('critical', 'Critical')],
                                required=True, default='medium')
    restricted = fields.Boolean(default=True)
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    due_date = fields.Date()
    process_id = fields.Many2one('cst.process', check_company=True, ondelete='restrict')
    risk_id = fields.Many2one('cst.risk', check_company=True, ondelete='restrict')
    control_id = fields.Many2one('cst.control', check_company=True, ondelete='restrict')
    third_party_id = fields.Many2one('cst.third.party', check_company=True, ondelete='restrict')
    finding_id = fields.Many2one('cst.assessment.finding', check_company=True, ondelete='restrict')
    evidence_version_id = fields.Many2one('cst.evidence.version', check_company=True, ondelete='restrict')
    summary = fields.Text(required=True)
    analysis = fields.Text()
    treatment = fields.Text()
    lessons = fields.Text()
    notification = fields.Selection([('pending', 'Pending assessment'), ('not_required', 'Not required'),
                                     ('sent', 'Communication recorded')], required=True, default='pending')
    notification_reason = fields.Text()
    notification_recipient = fields.Char()
    notification_at = fields.Datetime()
    state = fields.Selection([('reported', 'Reported'), ('analysis', 'In analysis'),
                              ('treatment', 'In treatment'), ('review', 'Closure review'),
                              ('closed', 'Closed')], required=True, default='reported', readonly=True)
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    closed_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    closed_at = fields.Datetime(readonly=True, copy=False)
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Incident code must be unique per company.')

    @api.constrains('company_id', 'owner_id', 'restricted', 'process_id', 'risk_id', 'control_id',
                    'third_party_id', 'finding_id', 'evidence_version_id')
    def _check_scope(self):
        for incident in self:
            owner = incident.owner_id
            owner_session = owner.with_user(owner)
            if (incident.company_id not in owner.company_ids
                    or not owner_session.has_group('cst_incident.group_handler')
                    or (incident.restricted and not owner_session.has_group('cst_incident.group_restricted'))):
                raise ValidationError(_('The owner must be authorized for the company and classification.'))
            for field in ('process_id', 'risk_id', 'control_id', 'third_party_id', 'finding_id', 'evidence_version_id'):
                incident[field].check_access('read')

    @api.model_create_multi
    def create(self, values):
        records = super().create([
            dict(vals, state='reported', uuid=self._fields['uuid'].default(self),
                 submitted_by_id=False, closed_by_id=False, closed_at=False) for vals in values
        ])
        records._audit('reported')
        return records

    def _audit(self, suffix):
        for incident in self:
            self.env['cst.audit.event']._record_event('incident.' + suffix, incident)

    def _lock(self):
        self.check_access('write')
        for incident in self.sorted('id'):
            serialize_update(incident)

    def write(self, vals):
        self._lock()
        if set(vals) & {'state', 'submitted_by_id', 'closed_by_id', 'closed_at', 'restricted'}:
            raise AccessError(_('Incident classification and workflow fields are protected.'))
        for incident in self:
            if incident.state in ('review', 'closed') or incident.owner_id != self.env.user:
                raise AccessError(_('Only the owner may edit an incident before closure review.'))
            if 'owner_id' in vals and incident.state != 'reported':
                raise AccessError(_('Assign the owner before investigation starts.'))
        result = super().write(vals)
        self._audit('updated')
        return result

    def _progress(self, expected, target):
        self.ensure_one()
        self._lock()
        if self.owner_id != self.env.user:
            raise AccessError(_('Only the incident owner may advance the investigation.'))
        if self.state != expected:
            raise UserError(_('The incident is in a different workflow stage.'))
        if target == 'treatment' and not (self.analysis or '').strip():
            raise UserError(_('Document the investigation first.'))
        values = {'state': target}
        if target == 'review':
            self._check_closure_requirements()
            values['submitted_by_id'] = self.env.uid
        super().write(values)
        self._audit(target)

    def _check_closure_requirements(self):
        if not all((value or '').strip() for value in (self.analysis, self.treatment, self.lessons)):
            raise UserError(_('Record investigation, treatment and lessons learned.'))
        if self.notification == 'pending' or not (self.notification_reason or '').strip():
            raise UserError(_('Record and justify the communication decision.'))
        if self.notification == 'sent' and (
                not (self.notification_recipient or '').strip() or not self.notification_at
                or self.notification_at < self.occurred_at or self.notification_at > fields.Datetime.now()):
            raise UserError(_('Record the recipient and a valid communication timestamp.'))
        self.evidence_version_id.check_access('read')
        if (self.evidence_version_id and self.evidence_version_id.state != 'approved'
                or self.severity in ('high', 'critical') and not self.evidence_version_id):
            raise UserError(_('High and critical incidents require approved evidence.'))

    def action_start_analysis(self):
        self._progress('reported', 'analysis')

    def action_start_treatment(self):
        self._progress('analysis', 'treatment')

    def action_submit_closure(self):
        self._progress('treatment', 'review')

    def _review(self, close):
        self.ensure_one()
        self._lock()
        if self.state != 'review':
            raise UserError(_('The incident must be in closure review.'))
        if (not self.env.user.has_group('cst_incident.group_reviewer')
                or self.env.user in (self.create_uid | self.owner_id | self.submitted_by_id)):
            raise AccessError(_('An independent incident reviewer must decide.'))
        if close:
            self._check_closure_requirements()
            super().write({'state': 'closed', 'closed_by_id': self.env.uid, 'closed_at': fields.Datetime.now()})
        else:
            super().write({'state': 'treatment'})
        self._audit('closed' if close else 'returned')

    def action_close(self):
        self._review(True)

    def action_return(self):
        self._review(False)
