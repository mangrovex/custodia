from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestPersonnelTraining(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ('hr.group_hr_user,cst_personnel.group_reviewer,cst_training.group_reviewer,'
                  'cst_evidence.group_reviewer,cst_evidence.group_restricted')
        cls.owner = new_test_user(cls.env, login='s10_owner', groups=groups)
        cls.reviewer = new_test_user(cls.env, login='s10_reviewer', groups=groups)
        cls.employee = cls.env['hr.employee'].create({'name': 'Synthetic Employee'})
        cls.today = fields.Date.today()

    def _evidence(self, classification):
        evidence = self.env['cst.evidence'].with_user(self.owner).create({
            'name': 'Synthetic attestation', 'classification': classification,
        })
        version = self.env['cst.evidence.version'].with_user(self.owner).create({
            'evidence_id': evidence.id, 'filename': 'attestation.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        version.action_submit()
        version.with_user(self.reviewer).action_approve()
        return version

    def test_offboarding_requires_access_review_and_independent_confirmation(self):
        check = self.env['cst.personnel.check'].with_user(self.owner).create({
            'name': 'Offboarding', 'employee_id': self.employee.id, 'kind': 'offboarding',
            'due_date': self.today, 'policy_reference': 'SYN-POL', 'scope': 'Review access.',
            'result': 'complete', 'evidence_version_id': self._evidence('restricted').id,
        })
        with self.assertRaises(UserError):
            check.action_submit()
        check.access_reviewed = True
        check.action_submit()
        with self.assertRaises(AccessError):
            check.action_confirm()
        check.with_user(self.reviewer).action_confirm()
        self.assertEqual(check.state, 'done')
        self.assertFalse(check.expires_on)
        outsider = new_test_user(self.env, login='s10_hr_only', groups='hr.group_hr_user')
        with self.assertRaises(AccessError):
            check.with_user(outsider).check_access('read')

    def test_training_validity_uses_fixed_course_term_and_completion_date(self):
        course = self.env['cst.training.course'].with_user(self.owner).create({
            'name': 'Security awareness', 'code': 'SYN-10', 'validity_months': 6,
        })
        completion = fields.Date.subtract(self.today, days=10)
        assignment = self.env['cst.training.assignment'].with_user(self.owner).create({
            'employee_id': self.employee.id, 'course_id': course.id, 'due_date': self.today,
            'completed_on': completion, 'result': 'passed',
            'evidence_version_id': self._evidence('internal').id,
        })
        course.validity_months = 12
        assignment.action_submit()
        assignment.with_user(self.reviewer).action_confirm()
        self.assertEqual(assignment.expires_on, fields.Date.add(completion, months=6))
        with self.assertRaises(AccessError):
            assignment.write({'result': 'failed'})
