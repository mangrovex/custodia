from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestCapa(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ('cst_capa.group_reviewer,cst_assessment.group_assessment_reviewer,'
                  'cst_evidence.group_reviewer')
        cls.owner = new_test_user(cls.env, login='s8_owner', groups=groups)
        cls.reviewer = new_test_user(cls.env, login='s8_reviewer', groups=groups)
        publisher = new_test_user(cls.env, login='s8_publisher', groups='cst_core.group_cst_admin')
        framework = cls.env['cst.standard'].create({'name': 'Synthetic improvement framework', 'code': 'S8'})
        version = cls.env['cst.standard.version'].create({'standard_id': framework.id, 'name': '1'})
        requirement = cls.env['cst.requirement'].create({
            'version_id': version.id, 'code': 'SYN-8', 'name': 'Review recovery',
        })
        version.with_user(publisher).action_publish()
        program = cls.env['cst.assessment.program'].create({'name': 'Review program', 'version_id': version.id})
        assessment = cls.env['cst.assessment'].with_user(cls.owner).create({
            'program_id': program.id, 'requirement_id': requirement.id,
        })
        cls.finding = cls.env['cst.assessment.finding'].with_user(cls.owner).create({
            'assessment_id': assessment.id, 'name': 'Recovery discrepancy', 'due_date': '2030-03-01',
        })

    def _action(self, **values):
        return self.env['cst.capa'].with_user(self.owner).create(dict({
            'name': 'Improve recovery', 'code': 'CAPA-8', 'problem': 'Recovery target missed.',
            'due_date': '2030-03-01', 'finding_id': self.finding.id,
        }, **values))

    def _evidence(self):
        evidence = self.env['cst.evidence'].with_user(self.owner).create({'name': 'Recovery retest'})
        version = self.env['cst.evidence.version'].with_user(self.owner).create({
            'evidence_id': evidence.id, 'filename': 'retest.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        version.action_submit()
        version.with_user(self.reviewer).action_approve()
        return version

    def test_ineffective_cycle_and_finding_gate(self):
        action = self._action()
        with self.assertRaises(UserError):
            action.action_start()
        action.write({'root_cause': 'Unclear steps.', 'plan': 'Revise and rehearse the checklist.',
                      'success_criteria': 'Restore within the defined target.'})
        action.action_start()
        with self.assertRaises(UserError):
            action.action_submit()
        version = self._evidence()
        action.write({'implementation': 'Rehearsed the revised checklist.', 'evidence_version_id': version.id})
        action.action_submit()
        with self.assertRaises(AccessError):
            action.action_effective()
        action.with_user(self.reviewer).verification_note = 'The first retest exceeded the target.'
        action.with_user(self.reviewer).action_ineffective()
        self.assertEqual(action.state, 'in_progress')
        self.finding.write({'cause': 'Unclear steps.', 'corrective_action': 'Revise the checklist.',
                            'effectiveness': 'Retest required.', 'evidence_version_id': version.id})
        with self.assertRaisesRegex(UserError, 'linked CAPA'):
            self.finding.action_submit()
        action.implementation = 'Rehearsed the updated checklist again.'
        action.evidence_version_id = self._evidence()
        action.action_submit()
        action.with_user(self.reviewer).verification_note = 'The second retest met the target.'
        action.with_user(self.reviewer).action_effective()
        self.assertEqual(action.verification_ids.mapped('effective'), [True, False])
        self.assertEqual(action.state, 'closed')
        with self.assertRaises(AccessError):
            action.write({'plan': 'Replacement'})
        self.finding.action_submit()
        self.finding.with_user(self.reviewer).action_close()
        with self.assertRaises(UserError):
            self._action(code='LATE')

    def test_preventive_action_and_role_scope(self):
        action = self._action(kind='preventive', finding_id=False)
        outsider = new_test_user(self.env, login='s8_outsider', groups='cst_core.group_cst_user')
        with self.assertRaises(AccessError):
            action.with_user(outsider).check_access('read')
        with self.assertRaises(AccessError):
            self.env['cst.capa.verification'].with_user(self.reviewer).create({
                'action_id': action.id, 'reviewer_id': self.reviewer.id, 'note': 'Synthetic attempt.',
            })
