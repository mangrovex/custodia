from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestManagement(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.chair = new_test_user(cls.env, login='s9_chair', groups=(
            'cst_management.group_approver,cst_third_party.group_analyst,'
            'cst_incident.group_restricted,cst_internal_audit.group_auditor,cst_capa.group_operator'))
        cls.approver = new_test_user(cls.env, login='s9_approver', groups='cst_management.group_approver')
        cls.today = fields.Date.today()

    def _review(self, user):
        return self.env['cst.management.review'].with_user(user).create({
            'code': 'M-9', 'name': 'Synthetic review', 'meeting_date': self.today,
            'period_start': fields.Date.subtract(self.today, months=1), 'period_end': self.today,
            'attendees': 'Synthetic attendees', 'inputs': 'Current program indicators',
            'conclusions': 'Track overdue improvements.',
        })

    def _overdue_action(self, code, company=None):
        return self.env['cst.capa'].with_user(self.chair).with_company(company or self.env.company).create({
            'name': 'Synthetic improvement', 'code': code, 'kind': 'improvement',
            'due_date': fields.Date.subtract(self.today, days=1), 'problem': 'Practice exercise.',
        })

    def test_dashboard_company_and_access(self):
        self._overdue_action('KPI')
        other = self.env['res.company'].create({'name': 'Synthetic other company'})
        self.chair.sudo().write({'company_ids': [fields.Command.link(other.id)]})
        self._overdue_action('KPI', other)
        dashboard = self.env['cst.management.dashboard'].with_user(self.chair).create({
            'company_id': self.env.company.id,
        })
        self.assertEqual(dashboard.capa_count, '1')
        self.assertIn(('company_id', '=', self.env.company.id),
                      dashboard.with_context(indicator='capa').action_open_indicator()['domain'])
        limited = self.env['cst.management.dashboard'].with_user(self.approver).create({})
        self.assertEqual(limited.capa_count, 'Unavailable')
        with self.assertRaises(AccessError):
            limited.with_context(indicator='capa').action_open_indicator()

    def test_snapshot_and_followup(self):
        self._overdue_action('FIRST')
        review = self._review(self.chair)
        decision = self.env['cst.management.decision'].with_user(self.chair).create({
            'review_id': review.id, 'name': 'Review improvement owners',
            'owner_id': self.chair.id, 'due_date': self.today,
        })
        review.action_submit()
        self.assertEqual(review.snapshot_data['capa']['count'], 1)
        self._overdue_action('SECOND')
        self.assertEqual(review.snapshot_data['capa']['count'], 1)
        with self.assertRaises(AccessError):
            review.action_approve()
        review.with_user(self.approver).action_approve()
        with self.assertRaises(UserError):
            review.with_user(self.approver).action_close()
        with self.assertRaises(AccessError):
            decision.with_user(self.approver).action_complete()
        decision.completion_note = 'The team confirmed ownership.'
        decision.action_complete()
        review.with_user(self.approver).action_close()
        self.assertEqual(review.state, 'closed')
        with self.assertRaises(AccessError):
            review.write({'conclusions': 'Changed'})

    def test_official_snapshot_needs_source_permissions(self):
        review = self._review(self.approver)
        with self.assertRaises(AccessError):
            review.action_submit()
