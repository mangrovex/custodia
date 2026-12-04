from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestInternalAudit(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ('cst_internal_audit.group_reviewer,cst_assessment.group_assessment_reviewer,'
                  'cst_evidence.group_reviewer')
        cls.lead = new_test_user(cls.env, login='s7_lead', groups=groups)
        cls.reviewer = new_test_user(cls.env, login='s7_reviewer', groups=groups)
        cls.auditee = new_test_user(cls.env, login='s7_auditee', groups='cst_core.group_cst_user')
        publisher = new_test_user(cls.env, login='s7_publisher', groups='cst_core.group_cst_admin')
        framework = cls.env['cst.standard'].create({'name': 'Synthetic audit framework', 'code': 'S7'})
        version = cls.env['cst.standard.version'].create({'standard_id': framework.id, 'name': '1'})
        cls.requirement = cls.env['cst.requirement'].create({
            'version_id': version.id, 'code': 'SYN-7', 'name': 'Test the recovery plan',
        })
        version.with_user(publisher).action_publish()
        cls.program = cls.env['cst.assessment.program'].create({'name': 'Review program', 'version_id': version.id})

    def _audit(self, **values):
        return self.env['cst.internal.audit'].with_user(self.lead).create(dict({
            'name': 'Internal review', 'code': 'A-7', 'program_id': self.program.id,
            'auditee_id': self.auditee.id, 'planned_start': '2030-02-01', 'planned_end': '2030-02-05',
            'objective': 'Assess recovery controls', 'sampling_method': 'Select a representative exercise.',
        }, **values))

    def _assessment(self, program):
        return self.env['cst.assessment'].with_user(self.lead).create({
            'program_id': program.id, 'requirement_id': self.requirement.id,
            'outcome': 'gap', 'rationale': 'Recovery target not reached.',
        })

    def test_audit_lifecycle_and_followup(self):
        audit = self._audit()
        with self.assertRaises(UserError):
            audit.action_start()
        assessment = self._assessment(self.program)
        line = self.env['cst.internal.audit.line'].with_user(self.lead).create({
            'audit_id': audit.id, 'assessment_id': assessment.id, 'sample_note': 'Synthetic exercise.',
        })
        audit.action_start()
        with self.assertRaises(AccessError):
            line.sample_note = 'Changed scope'
        audit.conclusion = 'One nonconformity was recorded.'
        with self.assertRaises(UserError):
            audit.action_submit()
        finding = self.env['cst.assessment.finding'].with_user(self.lead).create({
            'assessment_id': assessment.id, 'name': 'Recovery delay', 'due_date': '2030-02-10',
        })
        assessment.action_submit()
        assessment.with_user(self.reviewer).action_close()
        audit.action_submit()
        with self.assertRaises(AccessError):
            audit.action_issue()
        audit.with_user(self.reviewer).action_return()
        audit.action_submit()
        audit.with_user(self.reviewer).action_issue()
        self.assertIn('SYN-7 | gap', audit.report_text)
        with self.assertRaises(UserError):
            audit.with_user(self.reviewer).action_close()
        evidence = self.env['cst.evidence'].with_user(self.lead).create({'name': 'Recovery retest'})
        evidence_version = self.env['cst.evidence.version'].with_user(self.lead).create({
            'evidence_id': evidence.id, 'filename': 'retest.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        evidence_version.action_submit()
        evidence_version.with_user(self.reviewer).action_approve()
        finding.write({'cause': 'Outdated recovery steps', 'corrective_action': 'Revise the checklist',
                       'effectiveness': 'Recovery test reached the target.',
                       'evidence_version_id': evidence_version.id})
        finding.action_submit()
        finding.with_user(self.reviewer).action_close()
        audit.with_user(self.reviewer).action_close()
        self.assertEqual(audit.state, 'closed')
        self.assertIn('SYN-7 | gap', audit.report_text)

    def test_independence_and_audit_roles(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._audit(auditee_id=self.lead.id)
        audit = self._audit()
        with self.assertRaises(AccessError):
            audit.with_user(self.auditee).check_access('read')

    def test_sample_must_belong_to_program(self):
        audit = self._audit()
        other = self.env['cst.assessment.program'].create({
            'name': 'Other program', 'version_id': self.program.version_id.id,
        })
        assessment = self._assessment(other)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env['cst.internal.audit.line'].with_user(self.lead).create({
                'audit_id': audit.id, 'assessment_id': assessment.id, 'sample_note': 'Outside program.',
            })
