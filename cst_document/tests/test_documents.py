from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestCustodiaDocuments(TransactionCase):
    def test_review_and_publish(self):
        maker = new_test_user(self.env, login='cst_sprint2_maker',
                              groups='cst_evidence.group_reviewer')
        reviewer = new_test_user(self.env, login='cst_sprint2_reviewer',
                                 groups='cst_evidence.group_reviewer')
        evidence = self.env['cst.evidence'].with_user(maker).create({'name': 'Sample'})
        document = self.env['cst.document'].with_user(maker).create(
            {'name': 'Sample', 'code': 'DOC-1', 'evidence_id': evidence.id})
        for number in (1, 2):
            version = self.env['cst.evidence.version'].with_user(maker).create({
                'evidence_id': evidence.id, 'filename': 'sample.pdf', 'file_data': 'JVBERi0xLjQK',
            })
            self.assertEqual(version.number, number)
            version.action_submit()
            with self.assertRaises(AccessError):
                version.action_approve()
            version.with_user(reviewer).action_approve()
            with self.assertRaises(AccessError):
                version.write({'filename': 'replacement.pdf'})
            revision = self.env['cst.document.version'].with_user(maker).create({
                'document_id': document.id, 'evidence_version_id': version.id, 'name': str(number),
            })
            revision.with_user(reviewer).action_publish()
            self.assertEqual(document.current_version_id.id, revision.id)
        distribution = self.env['cst.document.distribution'].with_user(reviewer).create({
            'version_id': revision.id, 'recipient_id': maker.id,
        })
        with self.assertRaises(AccessError):
            distribution.action_acknowledge()
        distribution.with_user(maker).action_acknowledge()
        self.assertTrue(distribution.acknowledged_at)

    def test_restricted_evidence_is_not_readable_by_general_user(self):
        reader = new_test_user(self.env, login='cst_sprint2_reader', groups='cst_core.group_cst_user')
        restricted = self.env['cst.evidence'].sudo().create({
            'name': 'Restricted', 'classification': 'restricted',
        })
        with self.assertRaises(AccessError):
            restricted.with_user(reader).check_access('read')

    def test_file_validation_and_retention(self):
        administrator = new_test_user(self.env, login='cst_sprint2_admin',
            groups='cst_core.group_cst_admin,cst_evidence.group_reviewer')
        evidence = self.env['cst.evidence'].with_user(administrator).create({
            'name': 'Retained', 'retain_until': fields.Date.subtract(fields.Date.today(), days=1),
        })
        versions = self.env['cst.evidence.version'].with_user(administrator)
        with self.assertRaises(ValidationError):
            versions.create({'evidence_id': evidence.id, 'filename': 'bad.pdf', 'file_data': 'YmFk'})
        version = versions.create({
            'evidence_id': evidence.id, 'filename': 'good.pdf', 'file_data': 'JVBERi0xLjQK',
        })
        self.assertEqual(version.action_verify()['params']['type'], 'success')
        with self.assertRaises(AccessError):
            self.env['cst.evidence.payload'].with_user(administrator).search([])
        evidence.action_toggle_hold()
        with self.assertRaises(UserError):
            evidence.action_purge()
        evidence.action_toggle_hold()
        evidence.action_purge()
        self.assertFalse(evidence.exists())


@tagged('post_install', '-at_install')
class TestCustodiaDownload(HttpCase):
    def test_authorized_download_and_audit(self):
        login = 'cst_sprint2_download'
        password = 'sprint2-test-download'
        reader = new_test_user(self.env, login=login, password=password,
                               groups='cst_core.group_cst_user')
        accessible = self.env['cst.evidence'].with_user(reader).create({'name': 'Readable'})
        restricted = self.env['cst.evidence'].create({
            'name': 'Restricted', 'classification': 'restricted',
        })
        versions = self.env['cst.evidence.version']
        readable_version, restricted_version = versions.create([
            {'evidence_id': evidence.id, 'filename': 'sample.pdf', 'file_data': 'JVBERi0xLjQK'}
            for evidence in (accessible, restricted)
        ])
        self.authenticate(login, password)
        response = self.url_open('/custodia/evidence/%d/file' % readable_version.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'%PDF-1.4\n')
        self.assertEqual(self.url_open('/custodia/evidence/%d/file' % restricted_version.id).status_code, 404)
        self.assertEqual(self.url_open('/web/content/cst.evidence.payload/%d/data' %
                         versions.env['cst.evidence.payload'].search([
                             ('version_id', '=', readable_version.id)], limit=1).id).status_code, 404)
        event = self.env['cst.audit.event'].search([
            ('event_type', '=', 'evidence.file.downloaded'), ('actor_id', '=', reader.id),
            ('resource_id', '=', readable_version.id),
        ])
        self.assertEqual(len(event), 1)
