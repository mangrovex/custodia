from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class Indicators(models.AbstractModel):
    _name = 'cst.management.indicators'
    _description = 'Custodia indicator definitions'

    @api.model
    def _definitions(self, today):
        return {
            'risk': (_('High residual risks'), 'cst.risk',
                     [('state', '=', 'approved'), ('residual_score', '>=', 15)]),
            'control': (_('Control tests awaiting verification'), 'cst.control.test',
                        [('state', '=', 'review')]),
            'assessment': (_('Overdue assessments'), 'cst.assessment',
                           [('state', '!=', 'closed'), ('due_date', '<', today)]),
            'third': (_('Third-party renewals due'), 'cst.third.party',
                      [('current_review_id.state', '=', 'approved'), ('next_review_date', '<=', today)]),
            'incident': (_('Open high or critical incidents'), 'cst.incident',
                         [('state', '!=', 'closed'), ('severity', 'in', ['high', 'critical'])]),
            'audit': (_('Internal audits in follow-up'), 'cst.internal.audit',
                      [('state', '=', 'issued')]),
            'capa': (_('Overdue CAPA actions'), 'cst.capa',
                     [('state', '!=', 'closed'), ('due_date', '<', today)]),
        }

    @api.model
    def _company(self, company):
        company.ensure_one()
        if company not in self.env.companies:
            raise AccessError(_('The company must be enabled in this session.'))
        return self.with_context(allowed_company_ids=[company.id])

    @api.model
    def _metrics(self, company):
        scoped = self._company(company)
        metrics = {}
        for key, (label, model, condition) in scoped._definitions(fields.Date.context_today(scoped)).items():
            records = scoped.env[model]
            try:
                count = records.search_count([('company_id', '=', company.id), *condition])
            except AccessError:
                count = None
            metrics[key] = {'label': label, 'count': count}
        return metrics

    @api.model
    def _drilldown(self, company, key):
        scoped = self._company(company)
        label, model, condition = scoped._definitions(fields.Date.context_today(scoped))[key]
        scoped.env[model].check_access('read')
        return {'type': 'ir.actions.act_window', 'name': label, 'res_model': model,
                'view_mode': 'list,form', 'domain': [('company_id', '=', company.id), *condition],
                'context': {'allowed_company_ids': [company.id]}}

    @api.model
    def _snapshot(self, company):
        required = ('cst_third_party.group_analyst', 'cst_incident.group_restricted',
                    'cst_internal_audit.group_auditor', 'cst_capa.group_operator')
        if any(not self.env.user.has_group(group) for group in required):
            raise AccessError(_('Taking an official snapshot requires access to all monitored areas.'))
        metrics = self._metrics(company)
        if any(metric['count'] is None for metric in metrics.values()):
            raise AccessError(_('A monitored area is inaccessible.'))
        return metrics


class Dashboard(models.TransientModel):
    _name = 'cst.management.dashboard'
    _description = 'Custodia management dashboard'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    risk_count = fields.Char(compute='_compute_counts')
    control_count = fields.Char(compute='_compute_counts')
    assessment_count = fields.Char(compute='_compute_counts')
    third_count = fields.Char(compute='_compute_counts')
    incident_count = fields.Char(compute='_compute_counts')
    audit_count = fields.Char(compute='_compute_counts')
    capa_count = fields.Char(compute='_compute_counts')

    @api.depends('company_id')
    @api.depends_context('uid', 'tz')
    def _compute_counts(self):
        service = self.env['cst.management.indicators']
        for dashboard in self:
            metrics = service._metrics(dashboard.company_id) if dashboard.company_id else {}
            for key in service._definitions(fields.Date.context_today(self)):
                value = metrics.get(key, {}).get('count')
                dashboard[key + '_count'] = str(value) if value is not None else _('Unavailable')

    def action_open_indicator(self):
        self.ensure_one()
        key = self.env.context.get('indicator')
        service = self.env['cst.management.indicators']
        if key not in service._definitions(fields.Date.context_today(self)):
            raise UserError(_('Choose a valid indicator.'))
        return service._drilldown(self.company_id, key)


class ManagementReview(models.Model):
    _name = 'cst.management.review'
    _description = 'Management review minutes'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _order = 'meeting_date desc, id desc'

    name = fields.Char(required=True)
    meeting_date = fields.Date(required=True)
    period_start = fields.Date(required=True)
    period_end = fields.Date(required=True)
    chair_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    attendees = fields.Text()
    inputs = fields.Text()
    conclusions = fields.Text()
    decision_ids = fields.One2many('cst.management.decision', 'review_id')
    snapshot_data = fields.Json(readonly=True, copy=False)
    snapshot_text = fields.Text(readonly=True, copy=False)
    snapshot_at = fields.Datetime(readonly=True, copy=False)
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    approved_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    state = fields.Selection([('draft', 'Draft'), ('review', 'For approval'), ('approved', 'Approved'),
                              ('closed', 'Follow-up closed')], default='draft', required=True,
                             readonly=True, copy=False)
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Review code must be unique by company.')
    _period = models.Constraint('CHECK(period_start <= period_end AND period_end <= meeting_date)',
                               'The review period must end by the meeting date.')
    _protected = frozenset({'state', 'snapshot_data', 'snapshot_text', 'snapshot_at', 'submitted_by_id',
                            'approved_by_id', 'approved_at'})

    @api.constrains('chair_id', 'company_id')
    def _check_chair(self):
        for review in self:
            if (review.company_id not in review.chair_id.company_ids
                    or not review.chair_id.with_user(review.chair_id).has_group('cst_management.group_manager')):
                raise ValidationError(_('The chair must be a management coordinator in this company.'))

    @api.model_create_multi
    def create(self, values):
        records = super().create([
            dict(dict(vals, **{key: False for key in self._protected}), state='draft',
                 uuid=self._fields['uuid'].default(self)) for vals in values
        ])
        records._audit('created')
        return records

    def _lock(self):
        self.check_access('write')
        for review in self.sorted('id'):
            serialize_update(review)

    def _audit(self, event):
        for review in self:
            self.env['cst.audit.event']._record_event('management_review.' + event, review)

    def write(self, vals):
        self._lock()
        if set(vals) & self._protected:
            raise AccessError(_('Use the management review workflow.'))
        for review in self:
            if review.state != 'draft' or self.env.user != review.chair_id:
                raise AccessError(_('Only the chair may edit draft minutes.'))
        return super().write(vals)

    def action_submit(self):
        self.ensure_one()
        self._lock()
        if self.env.user != self.chair_id:
            raise AccessError(_('Only the chair can submit the minutes.'))
        if self.state != 'draft' or not all((value or '').strip() for value in
                                             (self.attendees, self.inputs, self.conclusions)):
            raise UserError(_('Record attendees, inputs and conclusions in the draft minutes.'))
        snapshot = self.env['cst.management.indicators']._snapshot(self.company_id)
        text = '\n'.join('%s: %s' % (metric['label'], metric['count']) for metric in snapshot.values())
        super().write({'state': 'review', 'snapshot_data': snapshot, 'snapshot_text': text,
                       'snapshot_at': fields.Datetime.now(), 'submitted_by_id': self.env.uid})
        self._audit('submitted')

    def _require_approver(self):
        excluded = self.chair_id | self.create_uid | self.submitted_by_id
        if not self.env.user.has_group('cst_management.group_approver') or self.env.user in excluded:
            raise AccessError(_('An independent management approver is required.'))

    def action_approve(self):
        self.ensure_one()
        self._lock()
        self._require_approver()
        if self.state != 'review':
            raise UserError(_('The minutes must be awaiting approval.'))
        super().write({'state': 'approved', 'approved_by_id': self.env.uid,
                       'approved_at': fields.Datetime.now()})
        self._audit('approved')

    def action_return(self):
        self.ensure_one()
        self._lock()
        self._require_approver()
        if self.state != 'review':
            raise UserError(_('The minutes must be awaiting approval.'))
        super().write({'state': 'draft', 'snapshot_data': False, 'snapshot_text': False, 'snapshot_at': False})
        self._audit('returned')

    def action_close(self):
        self.ensure_one()
        self._lock()
        self._require_approver()
        if self.state != 'approved' or any(decision.state != 'done' for decision in self.decision_ids):
            raise UserError(_('Complete all decisions before closing follow-up.'))
        super().write({'state': 'closed'})
        self._audit('closed')


class Decision(models.Model):
    _name = 'cst.management.decision'
    _description = 'Management review decision'
    _check_company_auto = True

    review_id = fields.Many2one('cst.management.review', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='review_id.company_id', store=True)
    name = fields.Char(required=True)
    owner_id = fields.Many2one('res.users', required=True)
    due_date = fields.Date(required=True)
    capa_id = fields.Many2one('cst.capa', check_company=True, ondelete='restrict')
    completion_note = fields.Text()
    completed_at = fields.Datetime(readonly=True, copy=False)
    state = fields.Selection([('open', 'Open'), ('done', 'Done')], default='open', required=True, readonly=True)

    @api.constrains('owner_id', 'company_id', 'capa_id')
    def _check_scope(self):
        for decision in self:
            decision.capa_id.check_access('read')
            if (decision.company_id not in decision.owner_id.company_ids
                    or not decision.owner_id.with_user(decision.owner_id).has_group('cst_management.group_manager')):
                raise ValidationError(_('The owner needs the management role in this company.'))

    def _check_draft(self):
        for review in self.review_id.sorted('id'):
            review._lock()
            if review.state != 'draft' or review.chair_id != self.env.user:
                raise AccessError(_('Only the chair can edit decisions in draft minutes.'))

    @api.model_create_multi
    def create(self, values):
        records = super().create([dict(vals, state='open', completed_at=False) for vals in values])
        records._check_draft()
        return records

    def write(self, vals):
        self.check_access('write')
        if set(vals) & {'review_id', 'state', 'completed_at'}:
            raise AccessError(_('Decision identity and completion fields are protected.'))
        if set(vals) == {'completion_note'}:
            for decision in self.sorted('id'):
                decision.review_id._lock()
                if (decision.review_id.state != 'approved' or decision.state != 'open'
                        or decision.owner_id != self.env.user):
                    raise AccessError(_('Only the owner may record follow-up on an approved decision.'))
        else:
            self._check_draft()
        return super().write(vals)

    def action_complete(self):
        self.ensure_one()
        self.check_access('write')
        self.review_id._lock()
        if self.owner_id != self.env.user:
            raise AccessError(_('Only the decision owner may report completion.'))
        self.capa_id.check_access('read')
        if (self.review_id.state != 'approved' or self.state != 'open' or not (self.completion_note or '').strip()
                or (self.capa_id and self.capa_id.state != 'closed')):
            raise UserError(_('Record completion and close any linked CAPA first.'))
        super().write({'state': 'done', 'completed_at': fields.Datetime.now()})
        self.env['cst.audit.event']._record_event('management_decision.completed', self)

    @api.ondelete(at_uninstall=False)
    def _delete_draft(self):
        self._check_draft()
