from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError

class TestGovernance(TransactionCase):
    def test_approval_guard(self):
        policy = self.env['cst.policy'].create({'name':'Demo','code':'DEMO'})
        version = self.env['cst.policy.version'].create({'policy_id':policy.id,'name':'1','content':'Synthetic policy'})
        with self.assertRaises(AccessError):
            version.write({'state':'approved'})
