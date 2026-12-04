from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError

class TestCore(TransactionCase):
    def test_identity_protected(self):
        rec = self.env['cst.facility'].create({'name':'Demo','code':'DEMO'})
        with self.assertRaises(AccessError):
            rec.write({'uuid':'changed'})
