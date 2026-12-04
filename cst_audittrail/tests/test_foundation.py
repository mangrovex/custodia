from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError

class TestAudit(TransactionCase):
    def test_event_protected(self):
        rec = self.env['cst.facility'].create({'name':'Demo','code':'AUD'})
        event = self.env['cst.audit.event']._record_event('test',rec)
        with self.assertRaises(AccessError):
            event.write({'event_type':'changed'})
