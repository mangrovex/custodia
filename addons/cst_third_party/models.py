from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class ThirdParty(models.Model):
    _name = 'cst.third.party'
    _description = 'Custodia third party'
    _inherit = 'cst.mixin.company'
    _rec_name = 'partner_id'

    partner_id = fields.Many2one('res.partner', required=True, check_company=True, ondelete='restrict')
    role = fields.Selection([('supplier', 'Supplier'), ('customer', 'Customer'), ('agent', 'Agent'),
                             ('carrier', 'Carrier'), ('other', 'Other')], required=True, default='other')
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    review_ids = fields.One2many('cst.third.party.review', 'third_party_id')
    risk_ids = fields.Many2many('cst.risk', check_company=True)
    current_review_id = fields.Many2one('cst.third.party.review', readonly=True, copy=False, ondelete='restrict')
    next_review_date = fields.Date(related='current_review_id.next_review_date', store=True)
    qualification = fields.Selection([('pending', 'Pending'), ('approved', 'Approved'),
                                      ('restricted', 'Restricted'), ('expired', 'Expired')],
                                     compute='_compute_qualification')
    _partner_unique = models.Constraint('UNIQUE(partner_id, company_id)', 'Third party already exists in this company.')

    @api.depends('current_review_id.state', 'next_review_date')
    @api.depends_context('tz')
    def _compute_qualification(self):
        today = fields.Date.context_today(self)
        for party in self:
            status = party.current_review_id.state or 'pending'
            if status == 'approved' and party.next_review_date <= today:
                status = 'expired'
            party.qualification = status

    @api.constrains('company_id', 'partner_id', 'owner_id', 'risk_ids')
    def _check_scope(self):
        for party in self:
            party.partner_id.check_access('read')
            party.risk_ids.check_access('read')
            if party.company_id not in party.owner_id.company_ids:
                raise ValidationError(_('The owner must belong to the third-party company.'))

    @api.model_create_multi
    def create(self, values):
        records = super().create([dict(vals, current_review_id=False) for vals in values])
        records._audit('third_party.created')
        return records

    def write(self, vals):
        if set(vals) & {'company_id', 'partner_id', 'current_review_id'}:
            raise AccessError(_('The partner, company and current decision are protected.'))
        self.check_access('write')
        for party in self.sorted('id'):
            serialize_update(party)
            if 'owner_id' in vals and party.review_ids.filtered(lambda review: review.state in ('draft', 'review')):
                raise UserError(_('Close the open review before reassigning ownership.'))
        result = super().write(vals)
        self._audit('third_party.updated')
        return result

    def _audit(self, event):
        for record in self:
            self.env['cst.audit.event']._record_event(event, record)

    def _set_decision(self, review):
        super().write({'current_review_id': review.id})
        self._audit('third_party.decision.updated')


class ThirdPartyReview(models.Model):
    _name = 'cst.third.party.review'
    _description = 'Third-party due diligence review'
    _check_company_auto = True
    _order = 'number desc, id desc'

    third_party_id = fields.Many2one('cst.third.party', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='third_party_id.company_id', store=True)
    number = fields.Integer(readonly=True)
    name = fields.Char(compute='_compute_name')
    criticality = fields.Selection([('low', 'Low'), ('medium', 'Medium'), ('high', 'High')],
                                  required=True, default='medium')
    legal_verified = fields.Boolean()
    beneficial_owner_verified = fields.Boolean()
    screening_completed = fields.Boolean()
    screening_reference = fields.Char()
    screening_date = fields.Date()
    security_certification = fields.Selection([('none', 'None'), ('documented', 'Documented')],
                                              required=True, default='none')
    certification_reference = fields.Char()
    security_agreement = fields.Boolean()
    red_flag = fields.Boolean()
    red_flag_note = fields.Text()
    next_review_date = fields.Date()
    evidence_version_id = fields.Many2one('cst.evidence.version', check_company=True, ondelete='restrict')
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    reviewer_id = fields.Many2one('res.users', readonly=True, copy=False)
    decision_at = fields.Datetime(readonly=True, copy=False)
    decision_note = fields.Text()
    state = fields.Selection([('draft', 'Draft'), ('review', 'In review'), ('approved', 'Approved'),
                              ('restricted', 'Restricted')], required=True, default='draft', readonly=True)
    _unique_number = models.Constraint('UNIQUE(third_party_id, number)', 'Duplicate third-party review number.')

    @api.depends('number')
    def _compute_name(self):
        for review in self:
            review.name = _('Review %s', review.number or '')

    @api.model_create_multi
    def create(self, values):
        records = self.browse()
        for vals in values:
            party = self.env['cst.third.party'].browse(vals.get('third_party_id'))
            party.ensure_one()
            party.check_access('write')
            serialize_update(party)
            if self.search_count([('third_party_id', '=', party.id), ('state', 'in', ['draft', 'review'])]):
                raise UserError(_('Finish the existing review before starting another.'))
            latest = self.search([('third_party_id', '=', party.id)], limit=1)
            review = super().create(dict(vals, number=latest.number + 1, state='draft',
                                         submitted_by_id=False, reviewer_id=False, decision_at=False))
            review.evidence_version_id.check_access('read')
            review._audit('created')
            records |= review
        return records

    def _audit(self, event):
        self.env['cst.audit.event']._record_event('third_party.review.' + event, self)

    def write(self, vals):
        self.check_access('write')
        if set(vals) & {'third_party_id', 'number', 'state', 'submitted_by_id', 'reviewer_id', 'decision_at'}:
            raise AccessError(_('Use the due diligence workflow.'))
        for review in self.sorted('id'):
            serialize_update(review)
            if review.state != 'draft' or self.env.user not in (review.create_uid | review.third_party_id.owner_id):
                raise AccessError(_('Only the author or owner may edit a draft.'))
        result = super().write(vals)
        self.evidence_version_id.check_access('read')
        return result

    def _validate_approval(self):
        today = fields.Date.context_today(self)
        if not all((self.legal_verified, self.beneficial_owner_verified, self.screening_completed)):
            raise UserError(_('Complete legal, beneficial ownership and screening checks.'))
        if not (self.screening_reference or '').strip() or not self.screening_date or self.screening_date > today:
            raise UserError(_('Provide a screening reference and a date no later than today.'))
        if self.security_certification == 'none' and not self.security_agreement:
            raise UserError(_('A third party without a certificate requires a security agreement.'))
        if self.security_certification != 'none' and not (self.certification_reference or '').strip():
            raise UserError(_('Record the certificate reference.'))
        if self.red_flag:
            raise UserError(_('A review with a red flag cannot be approved.'))
        self.evidence_version_id.check_access('read')
        if self.evidence_version_id.state != 'approved':
            raise UserError(_('Approval requires approved evidence.'))
        if not self.next_review_date or self.next_review_date <= today:
            raise UserError(_('Set a future date for reassessment.'))

    def action_submit(self):
        self.ensure_one()
        self.check_access('write')
        serialize_update(self)
        if self.state != 'draft' or self.env.user not in (self.create_uid | self.third_party_id.owner_id):
            raise AccessError(_('Only the author or owner may submit a draft.'))
        if self.red_flag and not (self.red_flag_note or '').strip():
            raise UserError(_('Document the red flag before submitting.'))
        super().write({'state': 'review', 'submitted_by_id': self.env.uid})
        self._audit('submitted')

    def _decide(self, target):
        self.ensure_one()
        self.check_access('write')
        party = self.third_party_id
        party.check_access('write')
        serialize_update(party)
        serialize_update(self)
        if self.state != 'review':
            raise UserError(_('The review must be submitted.'))
        if (not self.env.user.has_group('cst_third_party.group_reviewer')
                or self.env.user in (self.create_uid | self.submitted_by_id | party.owner_id)):
            raise AccessError(_('An independent due diligence reviewer must decide.'))
        if target == 'approved':
            self._validate_approval()
        if target == 'restricted' and not ((self.red_flag_note or '').strip() or (self.decision_note or '').strip()):
            raise UserError(_('Provide a reason for restriction before submitting the draft.'))
        values = {'state': target, 'reviewer_id': self.env.uid}
        if target != 'draft':
            values['decision_at'] = fields.Datetime.now()
        super().write(values)
        if target != 'draft':
            party._set_decision(self)
        self._audit('returned' if target == 'draft' else target)

    def action_approve(self):
        self._decide('approved')

    def action_restrict(self):
        self._decide('restricted')

    def action_return(self):
        self._decide('draft')
