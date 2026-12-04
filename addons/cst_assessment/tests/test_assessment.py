from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestAssessment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = 'cst_assessment.group_assessment_reviewer,cst_evidence.group_reviewer'
        cls.author = new_test_user(cls.env, login='s4_author', groups=groups)
        cls.reviewer = new_test_user(cls.env, login='s4_reviewer', groups=groups)
        publisher = new_test_user(cls.env, login='s4_publisher', groups='cst_core.group_cst_admin')
        standard = cls.env['cst.standard'].create({'name': 'Synthetic framework', 'code': 'S4'})
        cls.versions = cls.env['cst.standard.version'].create([
            {'name': name, 'standard_id': standard.id} for name in ('One', 'Two')
        ])
        cls.requirements = cls.env['cst.requirement'].create([
            {'name': 'Demonstrate recovery', 'code': 'SYN-1', 'version_id': version.id}
            for version in cls.versions
        ])
        for version in cls.versions:
            version.with_user(publisher).action_publish()
        cls.program = cls.env['cst.assessment.program'].with_user(cls.author).create({
            'name': 'Synthetic assessment', 'version_id': cls.versions[0].id,
        })

    def _assessment(self, outcome):
        return self.env['cst.assessment'].with_user(self.author).create({
            'program_id': self.program.id, 'requirement_id': self.requirements[0].id,
            'outcome': outcome, 'rationale': 'Observed during a synthetic exercise.',
        })

    def _evidence(self):
        evidence = self.env['cst.evidence'].with_user(self.author).create({'name': 'Exercise evidence'})
        version = self.env['cst.evidence.version'].with_user(self.author).create({
            'evidence_id': evidence.id, 'filename': 'exercise.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        version.action_submit()
        version.with_user(self.reviewer).action_approve()
        return version

    def test_scope_version(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env['cst.assessment'].with_user(self.author).create({
                'program_id': self.program.id, 'requirement_id': self.requirements[1].id,
            })

    def test_conformity_needs_evidence_and_independent_review(self):
        assessment = self._assessment('conform')
        with self.assertRaises(UserError):
            assessment.action_submit()
        assessment.evidence_ids = self._evidence()
        self.assertEqual(assessment.evidence_count, 1)
        assessment.action_submit()
        with self.assertRaises(AccessError):
            assessment.action_close()
        assessment.with_user(self.reviewer).action_close()
        self.assertEqual(self.program.closed_count, 1)
        with self.assertRaises(AccessError):
            assessment.write({'outcome': 'gap'})

    def test_finding_corrective_action(self):
        assessment = self._assessment('gap')
        with self.assertRaises(UserError):
            assessment.action_submit()
        finding = self.env['cst.assessment.finding'].with_user(self.author).create({
            'assessment_id': assessment.id, 'name': 'Recovery discrepancy', 'due_date': '2030-01-15',
        })
        assessment.action_submit()
        assessment.with_user(self.reviewer).action_close()
        with self.assertRaises(UserError):
            finding.action_submit()
        finding.write({'cause': 'Outdated procedure', 'corrective_action': 'Update the procedure',
                       'effectiveness': 'Recovery exercise met the target.',
                       'evidence_version_id': self._evidence().id})
        finding.action_submit()
        finding.with_user(self.reviewer).action_close()
        self.assertEqual(finding.state, 'closed')
