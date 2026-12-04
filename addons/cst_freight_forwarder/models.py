from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.cst_evidence.models import serialize_update


class ForwardingFile(models.Model):
    _name = 'cst.forwarding.file'
    _description = 'Freight forwarding control file'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _order = 'due_date, id desc'

    name = fields.Char(required=True)
    owner_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user)
    mode = fields.Selection([('air', 'Air'), ('sea', 'Sea'), ('road', 'Road'),
                             ('rail', 'Rail'), ('multimodal', 'Multimodal')],
                            required=True, default='sea')
    origin = fields.Char(required=True)
    destination = fields.Char(required=True)
    transport_reference = fields.Char()
    due_date = fields.Date(required=True)
    customer_id = fields.Many2one('cst.third.party', check_company=True, required=True, ondelete='restrict')
    carrier_id = fields.Many2one('cst.third.party', check_company=True, required=True, ondelete='restrict')
    booking_checked = fields.Boolean()
    instructions_checked = fields.Boolean()
    documents_checked = fields.Boolean()
    evidence_version_id = fields.Many2one('cst.evidence.version', check_company=True, ondelete='restrict')
    discrepancy = fields.Text()
    resolution = fields.Text()
    incident_id = fields.Many2one('cst.incident', check_company=True, ondelete='restrict',
                                 groups='cst_incident.group_handler')
    state = fields.Selection([('draft', 'Draft'), ('review', 'Document review'),
                              ('approved', 'Verified'), ('closed', 'Closed')],
                             required=True, default='draft', readonly=True, copy=False)
    submitted_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    verified_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    verified_at = fields.Datetime(readonly=True, copy=False)
    closed_at = fields.Datetime(readonly=True, copy=False)
    customer_review_id = fields.Many2one('cst.third.party.review', readonly=True, copy=False, ondelete='restrict')
    carrier_review_id = fields.Many2one('cst.third.party.review', readonly=True, copy=False, ondelete='restrict')
    _workflow_fields = frozenset({'state', 'submitted_by_id', 'verified_by_id', 'verified_at', 'closed_at',
                                  'customer_review_id', 'carrier_review_id'})
    _company_code = models.Constraint('UNIQUE(company_id, code)', 'The file code must be unique per company.')

    @api.constrains('owner_id', 'company_id', 'customer_id', 'carrier_id', 'evidence_version_id', 'incident_id')
    def _check_scope(self):
        for record in self:
            owner = record.owner_id
            if (record.company_id not in owner.company_ids
                    or not owner.with_user(owner).has_group('cst_freight_forwarder.group_operator')):
                raise ValidationError(_('The file owner must have forwarding access in this company.'))
            parties = record.customer_id | record.carrier_id
            parties.check_access('read')
            if record.customer_id.role != 'customer' or record.carrier_id.role not in ('carrier', 'agent'):
                raise ValidationError(_('Choose a customer and a carrier or agent with the corresponding roles.'))
            record.evidence_version_id.check_access('read')
            if self.env.user.has_group('cst_incident.group_handler'):
                record.incident_id.check_access('read')

    @api.model_create_multi
    def create(self, values):
        records = super().create([
            dict(dict(vals, **{key: False for key in self._workflow_fields}), state='draft',
                 uuid=self._fields['uuid'].default(self)) for vals in values
        ])
        records._audit('created')
        return records

    def _lock(self):
        self.check_access('write')
        for record in self.sorted('id'):
            serialize_update(record)

    def _audit(self, suffix):
        for record in self:
            self.env['cst.audit.event']._record_event('forwarding_file.' + suffix, record)

    def write(self, vals):
        self._lock()
        if set(vals) & self._workflow_fields:
            raise AccessError(_('Use the forwarding workflow for changes of state.'))
        for record in self:
            if record.state != 'draft' or record.owner_id != self.env.user:
                raise AccessError(_('Only the owner may edit a draft file.'))
        return super().write(vals)

    def _check_documents(self):
        parties = self.customer_id | self.carrier_id
        parties.check_access('read')
        for party in parties.sorted('id'):
            serialize_update(party)
            if party.qualification != 'approved':
                raise UserError(_('The customer and carrier or agent must have current approval.'))
        self.evidence_version_id.check_access('read')
        if (not all((self.booking_checked, self.instructions_checked, self.documents_checked))
                or not (self.transport_reference or '').strip()
                or self.evidence_version_id.state != 'approved'):
            raise UserError(_('Verify the booking, instructions and documents, and attach approved evidence.'))
        if (self.discrepancy or '').strip():
            if not (self.resolution or '').strip():
                raise UserError(_('Document the resolution before verification.'))
            self.incident_id.check_access('read')
            if self.incident_id.state != 'closed':
                raise UserError(_('Resolve the linked security incident before verifying this file.'))

    def action_submit(self):
        self.ensure_one()
        self._lock()
        if self.state != 'draft' or self.owner_id != self.env.user:
            raise AccessError(_('Only the owner may submit a draft file.'))
        self._check_documents()
        super().write({'state': 'review', 'submitted_by_id': self.env.uid})
        self._audit('submitted')

    def _review(self, approve):
        self.ensure_one()
        self._lock()
        if (not self.env.user.has_group('cst_freight_forwarder.group_reviewer')
                or self.env.user in (self.owner_id | self.create_uid | self.submitted_by_id)):
            raise AccessError(_('An independent forwarding reviewer must decide.'))
        if self.state != 'review':
            raise UserError(_('The file must be in document review.'))
        if approve:
            self._check_documents()
            super().write({'state': 'approved', 'verified_by_id': self.env.uid,
                           'verified_at': fields.Datetime.now(),
                           'customer_review_id': self.customer_id.current_review_id.id,
                           'carrier_review_id': self.carrier_id.current_review_id.id})
        else:
            super().write({'state': 'draft'})
        self._audit('verified' if approve else 'returned')

    def action_verify(self):
        self._review(True)

    def action_return(self):
        self._review(False)

    def action_close(self):
        self.ensure_one()
        self._lock()
        if self.owner_id != self.env.user or self.state != 'approved':
            raise AccessError(_('Only the owner may close a verified file.'))
        self._check_documents()
        super().write({'state': 'closed', 'closed_at': fields.Datetime.now()})
        self._audit('closed')
