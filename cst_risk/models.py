from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class Risk(models.Model):
    _name = 'cst.risk'
    _description = 'Custodia risk'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _order = 'residual_score desc, id desc'

    name = fields.Char(required=True)
    process_id = fields.Many2one('cst.process', check_company=True, ondelete='restrict')
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    description = fields.Text()
    likelihood = fields.Integer(required=True, default=1)
    impact = fields.Integer(required=True, default=1)
    residual_likelihood = fields.Integer(required=True, default=1)
    residual_impact = fields.Integer(required=True, default=1)
    inherent_score = fields.Integer(compute='_compute_scores', store=True)
    residual_score = fields.Integer(compute='_compute_scores', store=True)
    response = fields.Selection([('mitigate', 'Mitigate'), ('avoid', 'Avoid'),
                                 ('transfer', 'Transfer'), ('accept', 'Accept')], required=True, default='mitigate')
    rationale = fields.Text()
    review_date = fields.Date()
    state = fields.Selection([('draft', 'Draft'), ('review', 'In review'), ('approved', 'Approved'),
                              ('superseded', 'Superseded')], default='draft', required=True, readonly=True)
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    reviewed_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    prior_id = fields.Many2one('cst.risk', check_company=True, readonly=True, copy=False, ondelete='restrict')
    _code = models.Constraint('UNIQUE(company_id, code)', 'Risk code must be unique per company.')
    _prior = models.Constraint('UNIQUE(prior_id)', 'This risk already has a successor.')
    _range = models.Constraint(
        'CHECK (likelihood BETWEEN 1 AND 5 AND impact BETWEEN 1 AND 5 '
        'AND residual_likelihood BETWEEN 1 AND 5 AND residual_impact BETWEEN 1 AND 5)',
        'Risk ratings must be between 1 and 5.')

    @api.depends('likelihood', 'impact', 'residual_likelihood', 'residual_impact')
    def _compute_scores(self):
        for risk in self:
            risk.inherent_score = risk.likelihood * risk.impact
            risk.residual_score = risk.residual_likelihood * risk.residual_impact

    @api.constrains('owner_id', 'company_id', 'process_id')
    def _check_scope(self):
        for risk in self:
            if risk.company_id not in risk.owner_id.company_ids:
                raise ValidationError(_('The owner must belong to the risk company.'))
            risk.process_id.check_access('read')

    @api.model_create_multi
    def create(self, values):
        records = super().create([dict(vals, state='draft', uuid=self._fields['uuid'].default(self),
                                       submitted_by_id=False, reviewed_by_id=False, prior_id=False)
                                  for vals in values])
        records._audit('risk.created')
        return records

    def _audit(self, event):
        for risk in self:
            self.env['cst.audit.event']._record_event(event, risk)

    def write(self, vals):
        self.check_access('write')
        if set(vals) & {'state', 'submitted_by_id', 'reviewed_by_id', 'prior_id'}:
            raise AccessError(_('Use the risk workflow.'))
        for risk in self.sorted('id'):
            serialize_update(risk)
            if risk.state != 'draft':
                raise AccessError(_('Only draft assessments can be edited.'))
        return super().write(vals)

    def action_submit(self):
        self.ensure_one()
        self.check_access('write')
        serialize_update(self)
        if self.state != 'draft' or not (self.rationale or '').strip() or not self.review_date:
            raise UserError(_('Provide a treatment rationale and a review date in draft.'))
        super().write({'state': 'review', 'submitted_by_id': self.env.uid})
        self._audit('risk.submitted')

    def _decide(self, approved):
        self.ensure_one()
        self.check_access('write')
        serialize_update(self)
        if self.state != 'review':
            raise UserError(_('The risk must be in review.'))
        if (not self.env.user.has_group('cst_risk.group_risk_reviewer')
                or self.env.user in (self.create_uid | self.submitted_by_id | self.owner_id)):
            raise AccessError(_('An independent risk reviewer must decide.'))
        if approved and self.prior_id:
            self.prior_id.check_access('write')
            serialize_update(self.prior_id)
            super(Risk, self.prior_id).write({'state': 'superseded'})
            self.prior_id._audit('risk.superseded')
        super().write({'state': 'approved' if approved else 'draft', 'reviewed_by_id': self.env.uid})
        self._audit('risk.approved' if approved else 'risk.returned')

    def action_approve(self):
        self._decide(True)

    def action_return(self):
        self._decide(False)

    def action_reassess(self):
        self.ensure_one()
        self.check_access('write')
        serialize_update(self)
        if self.state != 'approved' or self.search_count([('prior_id', '=', self.id)], limit=1):
            raise UserError(_('Only an approved risk without a successor can be reassessed.'))
        successor = self.copy({'code': self.code + '-R'})
        super(Risk, successor).write({'prior_id': self.id})
        successor._audit('risk.reassessment.created')
        return {'type': 'ir.actions.act_window', 'res_model': self._name,
                'res_id': successor.id, 'view_mode': 'form'}
