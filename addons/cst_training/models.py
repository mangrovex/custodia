from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError


class TrainingCourse(models.Model):
    _name = 'cst.training.course'
    _description = 'Custodia training course'
    _inherit = 'cst.mixin.company'

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    objective = fields.Text()
    validity_months = fields.Integer(default=12, required=True)
    active = fields.Boolean(default=True)
    _unique_code = models.Constraint('UNIQUE(company_id, code)', 'Course code must be unique per company.')
    _range = models.Constraint('CHECK(validity_months BETWEEN 1 AND 120)', 'Validity must be 1 to 120 months.')

    def write(self, vals):
        if 'company_id' in vals:
            raise AccessError(_('The course company is fixed.'))
        return super().write(vals)


class TrainingAssignment(models.Model):
    _name = 'cst.training.assignment'
    _description = 'Custodia training assignment and attainment'
    _inherit = 'cst.personnel.workflow'
    _rec_name = 'course_id'
    _order = 'due_date, id'

    course_id = fields.Many2one('cst.training.course', required=True, check_company=True, ondelete='restrict')
    course_title = fields.Char(readonly=True, copy=False)
    validity_months = fields.Integer(readonly=True, copy=False)
    completed_on = fields.Date()
    result = fields.Selection([('passed', 'Passed'), ('failed', 'Failed')])
    observations = fields.Text()

    @api.model_create_multi
    def create(self, values):
        default = self.default_get(['course_id']).get('course_id')
        prepared = []
        for vals in values:
            course = self.env['cst.training.course'].browse(vals.get('course_id', default))
            course.ensure_one()
            course.check_access('read')
            if not course.active:
                raise UserError(_('An active course is required.'))
            prepared.append(dict(vals, course_id=course.id, course_title=course.name,
                                 validity_months=course.validity_months))
        return super().create(prepared)

    def write(self, vals):
        if set(vals) & {'course_id', 'course_title', 'validity_months'}:
            raise AccessError(_('The assigned course and its validity at assignment are fixed.'))
        return super().write(vals)

    def _operator_group(self):
        return 'cst_training.group_operator'

    def _reviewer_group(self):
        return 'cst_training.group_reviewer'

    @api.depends('state', 'expires_on', 'result')
    @api.depends_context('tz')
    def _compute_validity(self):
        super()._compute_validity()
        for record in self.filtered(lambda record: record.state == 'done' and record.result == 'failed'):
            record.validity = 'pending'

    def _validity_months(self):
        return self.validity_months if self.result == 'passed' else 0

    def _validity_start(self, confirmation_date):
        return self.completed_on

    def _validate_submission(self):
        super()._validate_submission()
        today = fields.Date.context_today(self)
        if not self.completed_on or self.completed_on > today or not self.result:
            raise UserError(_('Record a result and a completion date no later than today.'))
