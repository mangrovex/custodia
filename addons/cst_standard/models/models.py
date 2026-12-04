from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError

class Standard(models.Model):
    _name = 'cst.standard'
    _description = 'Compliance framework'
    _inherit = ['cst.mixin.company', 'cst.mixin.identity']
    _check_company_auto = True
    name = fields.Char(required=True)
    source_url = fields.Char()
    license_notes = fields.Text()
    version_ids = fields.One2many('cst.standard.version', 'standard_id')
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Duplicate framework code.')
    _unique_uuid = models.Constraint('UNIQUE(uuid)', 'Duplicate UUID.')

class StandardVersion(models.Model):
    _name = 'cst.standard.version'
    _description = 'Framework version'
    _check_company_auto = True
    standard_id = fields.Many2one('cst.standard', required=True, ondelete='restrict', check_company=True)
    company_id = fields.Many2one(related='standard_id.company_id', store=True, index=True)
    name = fields.Char(required=True)
    effective_date = fields.Date()
    state = fields.Selection([('draft','Draft'),('published','Published')], default='draft', required=True, copy=False)
    requirement_ids = fields.One2many('cst.requirement','version_id')
    _unique = models.Constraint('UNIQUE(standard_id, name)', 'Duplicate version.')

    @api.model_create_multi
    def create(self, vals_list):
        if any(v.get('state','draft') != 'draft' for v in vals_list):
            raise AccessError(_('Create versions in draft.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'state' in vals or any(r.state != 'draft' for r in self):
            raise AccessError(_('Published versions are protected.'))
        return super().write(vals)

    def action_publish(self):
        self.check_access('write')
        if not self.env.user.has_group('cst_core.group_cst_admin'):
            raise AccessError(_('Publication requires authorization.'))
        for rec in self:
            if rec.state != 'draft' or not rec.requirement_ids:
                raise ValidationError(_('A draft with requirements is required.'))
            super(StandardVersion, rec).write({'state':'published'})
            self.env['cst.audit.event']._record_event('standard.published', rec)

    @api.ondelete(at_uninstall=False)
    def _protect_published(self):
        if any(r.state != 'draft' for r in self):
            raise AccessError(_('Published versions cannot be deleted.'))

class Requirement(models.Model):
    _name = 'cst.requirement'
    _description = 'Framework requirement'
    _check_company_auto = True
    version_id = fields.Many2one('cst.standard.version', required=True, ondelete='restrict', check_company=True)
    company_id = fields.Many2one(related='version_id.company_id', store=True, index=True)
    code = fields.Char(required=True)
    name = fields.Char(required=True)
    description = fields.Text()
    mandatory = fields.Boolean(default=True)
    weight = fields.Float(default=1, required=True)
    _unique = models.Constraint('UNIQUE(version_id, code)', 'Duplicate requirement.')
    _weight = models.Constraint('CHECK(weight > 0)', 'Weight must be positive.')

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._check_draft()
        return records

    def _check_draft(self):
        if any(r.version_id.state != 'draft' for r in self):
            raise AccessError(_('Requirements of published versions are protected.'))

    def write(self, vals):
        self._check_draft()
        if 'version_id' in vals:
            raise AccessError(_('Version cannot be reassigned.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _protect_requirement(self):
        self._check_draft()

class Applicability(models.Model):
    _name = 'cst.applicability'
    _description = 'Requirement applicability'
    _inherit = ['cst.mixin.company']
    _check_company_auto = True
    requirement_id = fields.Many2one('cst.requirement', required=True, check_company=True, ondelete='restrict')
    process_id = fields.Many2one('cst.process', check_company=True, ondelete='restrict')
    status = fields.Selection([('pending','Pending'),('applicable','Applicable'),('excluded','Excluded')], default='pending', required=True)
    justification = fields.Text()
    _unique = models.Constraint('UNIQUE(company_id, requirement_id)', 'Duplicate applicability.')

    @api.constrains('status','justification','requirement_id')
    def _validate_applicability(self):
        for rec in self:
            if rec.requirement_id.version_id.state != 'published':
                raise ValidationError(_('Use a published framework version.'))
            if rec.status == 'excluded' and (rec.requirement_id.mandatory or not (rec.justification or '').strip()):
                raise ValidationError(_('Exclusion requires a nonmandatory requirement and justification.'))
