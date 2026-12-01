import base64
from odoo.tests.common import TransactionCase


class TestExpenseReimbursementLifecycleE2E(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang E2E Expense Lifecycle',
            'code': 'BR-E2E-EXP-01',
            'phone_number': '0812998811',
        })
        self.user_cashier = self.env['res.users'].create({
            'name': 'Kasir Toko E2E',
            'login': 'kasir.e2e.exp@brocode.test',
            'role': 'head_cashier',
            'branch_id': self.branch.id,
        })
        self.user_finance = self.env['res.users'].create({
            'name': 'Auditor Finance E2E',
            'login': 'finance.e2e.exp@brocode.test',
            'role': 'finance',
        })

    def test_expense_reimbursement_full_lifecycle_e2e(self):
        receipt_v1 = base64.b64encode(b"BLURRY_RECEIPT_V1")
        receipt_v2 = base64.b64encode(b"CLEAR_READABLE_RECEIPT_V2")

        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'facility_repair',
            'description': 'Penggantian lampu spotlight pangkas',
            'amount': 85000.0,
            'receipt_image': receipt_v1,
        })
        self.assertEqual(claim.claim_status, 'ExpenseDraft')

        claim.action_submit()
        self.assertEqual(claim.claim_status, 'Submitted')

        claim.write({'revision_notes': 'Foto nota buram, mohon upload ulang yang lebih tajam'})
        claim.action_request_revision()
        self.assertEqual(claim.claim_status, 'RevisionNeeded')

        claim.write({'receipt_image': receipt_v2})
        claim.action_submit()
        self.assertEqual(claim.claim_status, 'Submitted')

        claim.action_approve()
        self.assertEqual(claim.claim_status, 'Approved')

        claim.action_reimburse()
        self.assertEqual(claim.claim_status, 'Reimbursed')
