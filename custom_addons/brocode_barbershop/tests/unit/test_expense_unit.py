import base64

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestExpenseUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Expense Unit',
            'code': 'BR-UNIT-04',
            'phone_number': '0812334455',
        })

    def test_fr11_expense_claim_amount_validation(self):
        with self.assertRaises(ValidationError):
            self.env['brocode.expense.claim'].create({
                'branch_id': self.branch.id,
                'category': 'cleaning',
                'description': 'Zero amount cleaning supply',
                'amount': 0.0,
            })

    def test_fr11_submission_requires_receipt_proof(self):
        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'stationery',
            'description': 'Thermal paper roll',
            'amount': 45000.0,
            'receipt_proof': False,
        })

        with self.assertRaises(UserError):
            claim.action_submit()

    def test_fr11_submitted_claim_cannot_be_deleted(self):
        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'facility_repair',
            'description': 'Lampu LED kasir',
            'amount': 35000.0,
            'receipt_image': base64.b64encode(b"RECEIPT_BYTES"),
        })
        claim.action_submit()
        with self.assertRaises(UserError):
            claim.unlink()

    def test_fr12_revision_request_requires_audit_notes(self):
        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'logistics',
            'description': 'Ongkir perlengkapan cabang',
            'amount': 50000.0,
            'receipt_image': base64.b64encode(b"RECEIPT_BYTES"),
        })
        claim.action_submit()
        with self.assertRaises(UserError):
            claim.action_request_revision()

    def test_fr11_and_fr12_sequence_aliases_workflow(self):
        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'stationery',
            'description': 'Kertas struk kasir roll',
            'amount': 60000.0,
        })
        claim.uploadReceipt(base64.b64encode(b"RECEIPT_IMAGE_DATA"))
        self.assertTrue(claim.receipt_image)
        claim.submitExpenseClaim()
        self.assertEqual(claim.claim_status, 'Submitted')
        claim.auditClaim(approved=True)
        self.assertEqual(claim.claim_status, 'Approved')
        claim.processReimbursement()
        self.assertEqual(claim.claim_status, 'Reimbursed')
