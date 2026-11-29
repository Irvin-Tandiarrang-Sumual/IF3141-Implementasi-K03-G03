import base64

from odoo.tests.common import TransactionCase


class TestExpenseReimbursementIntegration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Integrasi Expense',
            'code': 'BR-INT-04',
            'phone_number': '0812997788',
        })

    def test_fr12_expense_audit_approve_and_reimburse(self):
        dummy_receipt = base64.b64encode(b"DUMMY_RECEIPT_CONTENT_BYTES")
        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'cashier_operational',
            'description': 'Kertas struk kasir 10 roll',
            'amount': 85000.0,
            'receipt_image': dummy_receipt,
        })
        self.assertEqual(claim.claim_status, 'ExpenseDraft')

        claim.action_submit()
        self.assertEqual(claim.claim_status, 'Submitted')

        claim.action_approve()
        self.assertEqual(claim.claim_status, 'Approved')

        claim.action_reimburse()
        self.assertEqual(claim.claim_status, 'Reimbursed')
