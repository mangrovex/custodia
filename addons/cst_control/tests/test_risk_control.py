from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestRiskAndControl(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.author = new_test_user(cls.env, login='s3_author',
            groups='cst_risk.group_risk_reviewer,cst_evidence.group_reviewer')
        cls.reviewer = new_test_user(cls.env, login='s3_reviewer',
            groups='cst_risk.group_risk_reviewer,cst_evidence.group_reviewer')

    def test_risk_assessment_and_history(self):
        risks = self.env['cst.risk'].with_user(self.author)
        risk = risks.create({'name': 'Service interruption', 'code': 'R-1',
                             'likelihood': 4, 'impact': 5,
                             'residual_likelihood': 2, 'residual_impact': 4,
                             'rationale': 'Introduce a continuity control.',
                             'review_date': '2030-01-01'})
        self.assertEqual((risk.inherent_score, risk.residual_score), (20, 8))
        risk.action_submit()
        with self.assertRaises(AccessError):
            risk.action_approve()
        with self.assertRaises(AccessError):
            risk.write({'impact': 1})
        risk.with_user(self.reviewer).action_approve()
        successor = risks.browse(risk.action_reassess()['res_id'])
        successor.action_submit()
        successor.with_user(self.reviewer).action_approve()
        self.assertEqual(risk.state, 'superseded')
        self.assertEqual(successor.state, 'approved')

    def test_effectiveness_requires_evidence_and_independent_verification(self):
        evidence = self.env['cst.evidence'].with_user(self.author).create({'name': 'Test result'})
        version = self.env['cst.evidence.version'].with_user(self.author).create({
            'evidence_id': evidence.id, 'filename': 'result.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        version.action_submit()
        version.with_user(self.reviewer).action_approve()
        control = self.env['cst.control'].with_user(self.author).create({
            'name': 'Continuity exercise', 'code': 'C-1', 'description': 'Review restoration results.',
        })
        test = self.env['cst.control.test'].with_user(self.author).create({
            'name': 'Exercise result', 'control_id': control.id, 'outcome': 'partial',
            'observations': 'Recovery exceeded its target.', 'evidence_version_id': version.id,
        })
        with self.assertRaises(UserError):
            test.action_submit()
        test.corrective_action = 'Update the recovery checklist.'
        test.action_submit()
        with self.assertRaises(AccessError):
            test.action_verify()
        test.with_user(self.reviewer).action_verify()
        self.assertEqual(test.state, 'verified')
        with self.assertRaises(AccessError):
            test.write({'outcome': 'effective'})

    def test_other_company_risk_is_hidden(self):
        other = self.env['res.company'].create({'name': 'Independent test company'})
        risk = self.env['cst.risk'].sudo().create({
            'name': 'Other scope', 'code': 'OTHER', 'company_id': other.id,
            'owner_id': self.env.user.id,
        })
        with self.assertRaises(AccessError):
            risk.with_user(self.author).check_access('read')
