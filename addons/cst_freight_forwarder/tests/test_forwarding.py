from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestForwardingFile(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ('cst_freight_forwarder.group_reviewer,cst_third_party.group_reviewer,'
                  'cst_evidence.group_reviewer,cst_incident.group_handler')
        cls.owner = new_test_user(cls.env, login='s11_owner', groups=groups)
        cls.reviewer = new_test_user(cls.env, login='s11_reviewer', groups=groups)
        cls.today = fields.Date.today()
        env = cls.env
        evidence = env['cst.evidence'].with_user(cls.owner).create({'name': 'Synthetic transport record'})
        cls.version = env['cst.evidence.version'].with_user(cls.owner).create({
            'evidence_id': evidence.id, 'filename': 'transport.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        cls.version.action_submit()
        cls.version.with_user(cls.reviewer).action_approve()
        parties = env['cst.third.party'].with_user(cls.owner)
        cls.customer, cls.carrier = parties.create([
            {'partner_id': env['res.partner'].create({'name': 'Synthetic ' + role}).id, 'role': role}
            for role in ('customer', 'carrier')
        ])

    def _qualify(self, party):
        review = self.env['cst.third.party.review'].with_user(self.owner).create({
            'third_party_id': party.id, 'legal_verified': True, 'beneficial_owner_verified': True,
            'screening_completed': True, 'screening_reference': 'Synthetic reference',
            'screening_date': self.today, 'next_review_date': fields.Date.add(self.today, days=30),
            'security_agreement': True, 'evidence_version_id': self.version.id,
        })
        review.action_submit()
        review.with_user(self.reviewer).action_approve()
        return review

    def _file(self, **values):
        return self.env['cst.forwarding.file'].with_user(self.owner).create(dict({
            'name': 'Synthetic shipment', 'code': 'FF-1', 'origin': 'Test origin',
            'destination': 'Test destination', 'due_date': self.today,
            'customer_id': self.customer.id, 'carrier_id': self.carrier.id,
            'transport_reference': 'SYN-11', 'booking_checked': True, 'instructions_checked': True,
            'documents_checked': True, 'evidence_version_id': self.version.id,
        }, **values))

    def test_qualification_review_and_closure(self):
        file = self._file()
        with self.assertRaisesRegex(UserError, 'current approval'):
            file.action_submit()
        customer_review = self._qualify(self.customer)
        carrier_review = self._qualify(self.carrier)
        file.documents_checked = False
        with self.assertRaisesRegex(UserError, 'Verify the booking'):
            file.action_submit()
        file.documents_checked = True
        file.action_submit()
        with self.assertRaises(AccessError):
            file.action_verify()
        file.with_user(self.reviewer).action_verify()
        self.assertEqual(file.customer_review_id.id, customer_review.id)
        self.assertEqual(file.carrier_review_id.id, carrier_review.id)
        file.action_close()
        self.assertEqual(file.state, 'closed')
        with self.assertRaises(AccessError):
            file.write({'transport_reference': 'Changed'})

    def test_discrepancy_requires_resolution_and_closed_incident(self):
        self._qualify(self.customer)
        self._qualify(self.carrier)
        file = self._file(discrepancy='Synthetic document discrepancy.')
        with self.assertRaisesRegex(UserError, 'Document the resolution'):
            file.action_submit()
        file.resolution = 'Corrected and recorded.'
        with self.assertRaisesRegex(UserError, 'linked security incident'):
            file.action_submit()

    def test_general_custodia_user_cannot_read_files(self):
        file = self._file()
        user = new_test_user(self.env, login='s11_general', groups='cst_core.group_cst_user')
        with self.assertRaises(AccessError):
            file.with_user(user).check_access('read')
