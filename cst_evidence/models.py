from uuid import uuid4
import base64
import hmac

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL


def serialize_update(record):
    """Force concurrent transactions on this row to retry at repeatable read."""
    record.ensure_one()
    record.flush_recordset()
    record.env.cr.execute(SQL(
        'UPDATE %s SET write_date = write_date WHERE id = %s',
        SQL.identifier(record._table), record.id,
    ))
    record.invalidate_recordset()


class Evidence(models.Model):
    _name = 'cst.evidence'
    _description = 'Custodia evidence'
    _check_company_auto = True

    name = fields.Char(required=True)
    uuid = fields.Char(required=True, readonly=True, copy=False)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    classification = fields.Selection(
        [('internal', 'Internal'), ('restricted', 'Restricted')], required=True, default='internal')
    process_id = fields.Many2one('cst.process', check_company=True, ondelete='restrict')
    requirement_id = fields.Many2one('cst.requirement', check_company=True, ondelete='restrict')
    legal_hold = fields.Boolean(readonly=True, copy=False)
    retain_until = fields.Date()
    version_ids = fields.One2many('cst.evidence.version', 'evidence_id')
    category_id = fields.Many2one('cst.evidence.category', check_company=True, ondelete='restrict')
    link_ids = fields.One2many('cst.evidence.link', 'evidence_id')
    _unique_uuid = models.Constraint('UNIQUE(uuid)', 'Evidence UUID must be unique.')

    @api.model_create_multi
    def create(self, values):
        records = super().create([dict(vals, uuid=str(uuid4()), legal_hold=False) for vals in values])
        for record in records:
            record.process_id.check_access('read')
            record.requirement_id.check_access('read')
            record._audit('evidence.created')
        return records

    def write(self, vals):
        if vals.keys() & {'uuid', 'company_id', 'classification', 'legal_hold', 'retain_until'}:
            raise AccessError(_('Evidence identity and retention settings are protected.'))
        result = super().write(vals)
        for record in self:
            record.process_id.check_access('read')
            record.requirement_id.check_access('read')
        return result

    def _audit(self, event):
        self.env['cst.audit.event']._record_event(event, self)

    def action_purge(self):
        self.ensure_one()
        self.check_access('write')
        if not self.env.user.has_group('cst_core.group_cst_admin'):
            raise AccessError(_('Only Custodia administrators can purge evidence.'))
        serialize_update(self)
        if self.legal_hold or not self.retain_until or self.retain_until >= fields.Date.context_today(self):
            raise UserError(_('A past retention deadline and absence of legal hold are required.'))
        self._audit('evidence.purged')
        self.version_ids.sudo().unlink()
        self.link_ids.sudo().unlink()
        self.sudo().unlink()
        return {'type': 'ir.actions.act_window_close'}

    def action_toggle_hold(self):
        self.ensure_one()
        self.check_access('write')
        if not self.env.user.has_group('cst_evidence.group_reviewer'):
            raise AccessError(_('A reviewer must manage legal holds.'))
        serialize_update(self)
        super().write({'legal_hold': not self.legal_hold})
        self._audit('evidence.hold.set' if self.legal_hold else 'evidence.hold.released')


class EvidenceVersion(models.Model):
    _name = 'cst.evidence.version'
    _description = 'Custodia evidence version'
    _rec_name = 'filename'
    _order = 'number desc'

    evidence_id = fields.Many2one('cst.evidence', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='evidence_id.company_id', store=True)
    classification = fields.Selection(related='evidence_id.classification', store=True)
    number = fields.Integer(readonly=True)
    filename = fields.Char(required=True)
    file_data = fields.Binary(attachment=False, store=False)
    digest = fields.Char(readonly=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('review', 'In review'), ('approved', 'Approved'), ('rejected', 'Rejected')],
        default='draft', required=True, readonly=True)
    reviewer_id = fields.Many2one('res.users', readonly=True)
    reviewed_at = fields.Datetime(readonly=True)
    _unique_number = models.Constraint('UNIQUE(evidence_id, number)', 'Version number already exists.')

    @api.model_create_multi
    def create(self, values):
        result = self.browse()
        for incoming in values:
            vals = dict(incoming)
            evidence = self.env['cst.evidence'].browse(vals.get('evidence_id'))
            evidence.ensure_one()
            evidence.check_access('write')
            serialize_update(evidence)
            latest = self.search([('evidence_id', '=', evidence.id)], limit=1)
            data = vals.get('file_data')
            if not isinstance(data, (str, bytes)) or len(data) > 13981016:
                raise ValidationError(_('Upload a PDF or PNG of up to 10 MiB.'))
            digest = self.env['cst.integrity.check']._digest(data)
            raw = base64.b64decode(data)
            filename = vals.get('filename') or ''
            allowed = ((filename.lower().endswith('.pdf') and raw.startswith(b'%PDF-'))
                       or (filename.lower().endswith('.png') and raw.startswith(b'\\x89PNG\\r\\n\\x1a\\n')))
            if not allowed:
                raise ValidationError(_('The filename and file signature must identify a PDF or PNG.'))
            vals.pop('file_data')
            version = super().create(dict(vals, number=latest.number + 1, digest=digest,
                                            state='draft', reviewer_id=False, reviewed_at=False))
            self.env['cst.evidence.payload'].sudo().create({'version_id': version.id, 'data': data})
            version._audit('evidence.version.created')
            result |= version
        return result

    def write(self, vals):
        raise AccessError(_('Create a new version to change the file or metadata.'))

    def _audit(self, event):
        self.env['cst.audit.event']._record_event(event, self)

    def _transition(self, expected, target, review=False):
        self.ensure_one()
        self.check_access('write')
        serialize_update(self)
        if self.state != expected:
            raise UserError(_('This version is in a different state.'))
        vals = {'state': target}
        if review:
            if self.create_uid == self.env.user or not self.env.user.has_group('cst_evidence.group_reviewer'):
                raise AccessError(_('An independent reviewer must decide.'))
            vals.update(reviewer_id=self.env.uid, reviewed_at=fields.Datetime.now())
        super().write(vals)
        self._audit('evidence.version.' + target)

    def action_submit(self):
        self._transition('draft', 'review')

    def action_approve(self):
        self._transition('review', 'approved', review=True)

    def action_reject(self):
        self._transition('review', 'rejected', review=True)

    def action_verify(self):
        self.ensure_one()
        self.check_access('read')
        actual = self.env['cst.integrity.check']._digest(self._payload())
        matched = hmac.compare_digest(actual, self.digest)
        self._audit('evidence.integrity.match' if matched else 'evidence.integrity.mismatch')
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': _('Integrity verified.') if matched else _('Integrity mismatch.'),
                           'type': 'success' if matched else 'danger'}}

    def action_export_manifest(self):
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_url', 'target': 'download',
                'url': '/custodia/evidence/%d/manifest' % self.id}

    def _payload(self):
        self.ensure_one()
        self.check_access('read')
        return self.env['cst.evidence.payload'].sudo().with_context(bin_size=False).search(
            [('version_id', '=', self.id)], limit=1).data

    def action_download(self):
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_url', 'target': 'download',
                'url': '/custodia/evidence/%d/file' % self.id}


class EvidencePayload(models.Model):
    _name = 'cst.evidence.payload'
    _description = 'Private evidence payload'

    version_id = fields.Many2one('cst.evidence.version', required=True, ondelete='cascade')
    data = fields.Binary(required=True, attachment=False)
    _unique_version = models.Constraint('UNIQUE(version_id)', 'Payload already exists.')


class EvidenceCategory(models.Model):
    _name = 'cst.evidence.category'
    _description = 'Evidence category'

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    def write(self, vals):
        if 'company_id' in vals:
            raise AccessError(_('The category company is immutable.'))
        return super().write(vals)


class EvidenceLink(models.Model):
    _name = 'cst.evidence.link'
    _description = 'Evidence business reference'
    _check_company_auto = True

    evidence_id = fields.Many2one('cst.evidence', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='evidence_id.company_id', store=True)
    classification = fields.Selection(related='evidence_id.classification', store=True)
    process_id = fields.Many2one('cst.process', check_company=True, ondelete='restrict')
    requirement_id = fields.Many2one('cst.requirement', check_company=True, ondelete='restrict')
    _target = models.Constraint(
        'CHECK ((process_id IS NULL) <> (requirement_id IS NULL))', 'Select exactly one target.')

    @api.model_create_multi
    def create(self, values):
        links = super().create(values)
        links.evidence_id.check_access('write')
        links.process_id.check_access('read')
        links.requirement_id.check_access('read')
        return links
