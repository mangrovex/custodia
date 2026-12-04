from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.addons.cst_evidence.models import serialize_update


class Document(models.Model):
    _name = 'cst.document'
    _description = 'Custodia controlled document'
    _check_company_auto = True

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    evidence_id = fields.Many2one('cst.evidence', required=True, check_company=True, ondelete='restrict')
    classification = fields.Selection(related='evidence_id.classification', store=True)
    current_version_id = fields.Many2one('cst.document.version', readonly=True, copy=False, ondelete='restrict')
    version_ids = fields.One2many('cst.document.version', 'document_id')
    category_id = fields.Many2one('cst.document.category', check_company=True, ondelete='restrict')
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Document code already exists.')
    _unique_evidence = models.Constraint('UNIQUE(evidence_id)', 'Evidence already belongs to a document.')

    @api.model_create_multi
    def create(self, values):
        for vals in values:
            self.env['cst.evidence'].browse(vals.get('evidence_id')).check_access('read')
        return super().create([dict(vals, current_version_id=False) for vals in values])

    def write(self, vals):
        if vals.keys() & {'company_id', 'evidence_id', 'current_version_id'}:
            raise AccessError(_('Document ownership and publication are protected.'))
        return super().write(vals)

    def _publish(self, version):
        super().write({'current_version_id': version.id})


class DocumentVersion(models.Model):
    _name = 'cst.document.version'
    _description = 'Custodia controlled document version'

    document_id = fields.Many2one('cst.document', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='document_id.company_id', store=True)
    classification = fields.Selection(related='document_id.classification', store=True)
    evidence_version_id = fields.Many2one('cst.evidence.version', required=True, ondelete='restrict')
    name = fields.Char(required=True)
    expires_on = fields.Date()
    distribution_ids = fields.One2many('cst.document.distribution', 'version_id')
    published_at = fields.Datetime(readonly=True)
    published_by_id = fields.Many2one('res.users', readonly=True)
    status = fields.Selection([('draft', 'Draft'), ('current', 'Current'),
                               ('expired', 'Expired'), ('obsolete', 'Obsolete')],
                              compute='_compute_status')
    _unique_version = models.Constraint('UNIQUE(document_id, evidence_version_id)', 'Version already linked.')

    @api.depends('published_at', 'expires_on', 'document_id.current_version_id')
    def _compute_status(self):
        today = fields.Date.context_today(self)
        for version in self:
            if not version.published_at:
                version.status = 'draft'
            elif version.document_id.current_version_id != version:
                version.status = 'obsolete'
            elif version.expires_on and version.expires_on < today:
                version.status = 'expired'
            else:
                version.status = 'current'

    @api.model_create_multi
    def create(self, values):
        for vals in values:
            document = self.env['cst.document'].browse(vals.get('document_id'))
            evidence_version = self.env['cst.evidence.version'].browse(vals.get('evidence_version_id'))
            document.ensure_one()
            evidence_version.ensure_one()
            document.check_access('write')
            evidence_version.check_access('read')
            if document.evidence_id != evidence_version.evidence_id:
                raise AccessError(_('The version must belong to the document evidence.'))
        return super().create([dict(vals, published_at=False, published_by_id=False) for vals in values])

    def write(self, vals):
        if set(vals) == {'distribution_ids'}:
            if any(command[0] != fields.Command.CREATE for command in vals['distribution_ids']):
                raise AccessError(_('Distribution entries cannot be changed.'))
            return super().write(vals)
        raise AccessError(_('Document versions are immutable.'))

    def action_publish(self):
        self.ensure_one()
        self.check_access('write')
        document = self.document_id
        document.check_access('write')
        serialize_update(document)
        if (not self.env.user.has_group('cst_evidence.group_reviewer')
                or self.create_uid == self.env.user or self.evidence_version_id.create_uid == self.env.user):
            raise AccessError(_('Publication requires an independent reviewer.'))
        current = document.current_version_id
        if (self.published_at or self.evidence_version_id.state != 'approved'
                or (self.expires_on and self.expires_on < fields.Date.context_today(self))
                or (current and current.evidence_version_id.number >= self.evidence_version_id.number)):
            raise UserError(_('Publish a newer approved version within its validity period.'))
        super().write({'published_at': fields.Datetime.now(), 'published_by_id': self.env.uid})
        document._publish(self)
        self.env['cst.audit.event']._record_event('document.version.published', self)


class DocumentCategory(models.Model):
    _name = 'cst.document.category'
    _description = 'Controlled document category'

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    def write(self, vals):
        if 'company_id' in vals:
            raise AccessError(_('The category company is immutable.'))
        return super().write(vals)


class DocumentDistribution(models.Model):
    _name = 'cst.document.distribution'
    _description = 'Controlled document distribution'

    version_id = fields.Many2one('cst.document.version', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='version_id.company_id', store=True)
    classification = fields.Selection(related='version_id.classification', store=True)
    recipient_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    acknowledged_at = fields.Datetime(readonly=True)
    _unique_recipient = models.Constraint('UNIQUE(version_id, recipient_id)', 'Recipient already assigned.')

    @api.model_create_multi
    def create(self, values):
        if not self.env.user.has_group('cst_evidence.group_reviewer'):
            raise AccessError(_('Only reviewers can distribute a document.'))
        records = super().create([dict(vals, acknowledged_at=False) for vals in values])
        for record in records:
            version = record.version_id
            version.check_access('read')
            if version.status != 'current':
                raise UserError(_('Only the current, valid revision can be distributed.'))
            version.with_user(record.recipient_id).with_context(
                allowed_company_ids=[record.company_id.id]).check_access('read')
            self.env['cst.audit.event']._record_event('document.distributed', record)
        return records

    def write(self, vals):
        raise AccessError(_('Distribution entries are immutable.'))

    def action_acknowledge(self):
        self.ensure_one()
        self.check_access('read')
        if self.recipient_id != self.env.user:
            raise AccessError(_('Only the recipient can acknowledge the document.'))
        serialize_update(self)
        if not self.acknowledged_at:
            super(DocumentDistribution, self.sudo()).write({'acknowledged_at': fields.Datetime.now()})
            self.env['cst.audit.event']._record_event('document.acknowledged', self)
