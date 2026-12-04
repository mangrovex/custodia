from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestThirdParty(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = 'cst_third_party.group_reviewer,cst_evidence.group_reviewer'
        cls.author = new_test_user(cls.env, login='s5_author', groups=groups)
        cls.reviewer = new_test_user(cls.env, login='s5_reviewer', groups=groups)
        cls.party = cls.env['cst.third.party'].with_user(cls.author).create({
            'partner_id': cls.env['res.partner'].create({'name': 'Synthetic supplier'}).id,
            'role': 'supplier',
        })

    def _review(self, **values):
        return self.env['cst.third.party.review'].with_user(self.author).create(
            dict(values, third_party_id=self.party.id))

    def _evidence(self):
        evidence = self.env['cst.evidence'].with_user(self.author).create({'name': 'Synthetic report'})
        version = self.env['cst.evidence.version'].with_user(self.author).create({
            'evidence_id': evidence.id, 'filename': 'report.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        version.action_submit()
        version.with_user(self.reviewer).action_approve()
        return version

    def test_approval_expiry_and_reevaluation(self):
        today = fields.Date.today()
        review = self._review(legal_verified=True, beneficial_owner_verified=True,
                              screening_completed=True, screening_reference='SYN-1',
                              screening_date=today, next_review_date=fields.Date.add(today, days=1))
        with self.assertRaises(UserError):
            self._review()
        review.action_submit()
        with self.assertRaises(AccessError):
            review.action_approve()
        with self.assertRaises(UserError):
            review.with_user(self.reviewer).action_approve()
        review.with_user(self.reviewer).action_return()
        review.write({'security_agreement': True, 'evidence_version_id': self._evidence().id})
        review.action_submit()
        review.with_user(self.reviewer).action_approve()
        self.assertEqual(self.party.qualification, 'approved')
        with patch.object(fields.Date, 'context_today', return_value=review.next_review_date):
            self.party.invalidate_recordset(['qualification'])
            self.assertEqual(self.party.qualification, 'expired')
        with self.assertRaises(AccessError):
            review.write({'screening_reference': 'replacement'})
        followup = self._review(red_flag=True, red_flag_note='Review discrepancy.')
        self.assertEqual(followup.number, 2)
        self.assertEqual(self.party.current_review_id, review)
        followup.action_submit()
        followup.with_user(self.reviewer).action_restrict()
        self.assertEqual(self.party.qualification, 'restricted')
        self.assertEqual(review.state, 'approved')

    def test_red_flag_requires_analysis(self):
        review = self._review(red_flag=True)
        with self.assertRaises(UserError):
            review.action_submit()
        review.red_flag_note = 'Synthetic flag.'
        review.action_submit()
        with self.assertRaises(UserError):
            review.with_user(self.reviewer).action_approve()

    def test_access_requires_due_diligence_role(self):
        user = new_test_user(self.env, login='s5_general', groups='cst_core.group_cst_user')
        with self.assertRaises(AccessError):
            self.party.with_user(user).check_access('read')
