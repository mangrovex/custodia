from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestSecurityIncident(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ('cst_incident.group_reviewer,cst_incident.group_restricted,'
                  'cst_evidence.group_reviewer')
        cls.owner = new_test_user(cls.env, login='s6_owner', groups=groups)
        cls.reviewer = new_test_user(cls.env, login='s6_reviewer', groups=groups)
        cls.handler = new_test_user(cls.env, login='s6_handler', groups='cst_incident.group_handler')

    def _incident(self, **values):
        return self.env['cst.incident'].with_user(self.owner).create(dict({
            'code': 'I-01', 'name': 'Synthetic disruption', 'summary': 'Synthetic report.',
        }, **values))

    def _treatment(self, incident):
        incident.action_start_analysis()
        incident.analysis = 'Scope and root cause documented.'
        incident.action_start_treatment()
        incident.write({'treatment': 'Restored operation.', 'lessons': 'Review the recovery procedure.'})

    def test_closure_and_audit(self):
        incident = self._incident()
        with self.assertRaises(UserError):
            incident.action_submit_closure()
        with self.assertRaises(AccessError):
            incident.with_user(self.reviewer).action_start_analysis()
        self._treatment(incident)
        with self.assertRaises(UserError):
            incident.action_submit_closure()
        incident.write({'notification': 'not_required', 'notification_reason': 'Synthetic internal exercise.'})
        incident.action_submit_closure()
        with self.assertRaises(AccessError):
            incident.action_close()
        incident.with_user(self.reviewer).action_return()
        incident.action_submit_closure()
        incident.with_user(self.reviewer).action_close()
        self.assertEqual(incident.state, 'closed')
        with self.assertRaises(AccessError):
            incident.write({'analysis': 'Replacement'})
        self.assertTrue(self.env['cst.audit.event'].search_count([
            ('resource_model', '=', 'cst.incident'), ('resource_id', '=', incident.id),
            ('event_type', '=', 'incident.closed'), ('actor_id', '=', self.reviewer.id),
        ]))

    def test_high_severity_requires_approved_evidence(self):
        incident = self._incident(severity='high')
        self._treatment(incident)
        incident.write({'notification': 'sent', 'notification_reason': 'Internal escalation.',
                        'notification_recipient': 'Exercise coordinator'})
        with self.assertRaisesRegex(UserError, 'timestamp'):
            incident.action_submit_closure()
        incident.notification_at = incident.occurred_at
        with self.assertRaisesRegex(UserError, 'approved evidence'):
            incident.action_submit_closure()
        evidence = self.env['cst.evidence'].with_user(self.owner).create({'name': 'Synthetic evidence'})
        version = self.env['cst.evidence.version'].with_user(self.owner).create({
            'evidence_id': evidence.id, 'filename': 'incident.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        version.action_submit()
        version.with_user(self.reviewer).action_approve()
        incident.evidence_version_id = version
        incident.action_submit_closure()
        incident.with_user(self.reviewer).action_close()
        self.assertEqual(incident.closed_by_id, self.reviewer)

    def test_restricted_access(self):
        incident = self._incident()
        with self.assertRaises(AccessError):
            incident.with_user(self.handler).check_access('read')
        with self.assertRaises(AccessError):
            incident.write({'restricted': False})
        ordinary = self._incident(code='I-02', restricted=False)
        ordinary.with_user(self.handler).check_access('read')
