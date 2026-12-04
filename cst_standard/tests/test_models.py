from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError

class TestStandard(TransactionCase):
    def test_draft_guard(self):
        standard = self.env['cst.standard'].create({'name':'Demo','code':'DEMO'})
        version = self.env['cst.standard.version'].create({'standard_id':standard.id,'name':'1'})
        with self.assertRaises(AccessError):
            version.write({'state':'published'})
