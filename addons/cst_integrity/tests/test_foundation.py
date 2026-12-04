import base64
from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError

class TestIntegrity(TransactionCase):
    def test_verify(self):
        rec = self.env['cst.integrity.check'].create({'name':'Demo','file_data':base64.b64encode(b'custodia')})
        rec.action_verify()
        self.assertEqual(rec.result,'match')
        with self.assertRaises(AccessError):
            rec.write({'digest':'changed'})
