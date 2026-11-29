import base64
from odoo.tests.common import TransactionCase


class TestExpenseBranchFinancialIntegration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Finance Integration',
            'code': 'BR-INT-02',
            'phone_number': '0812995522',
        })
        self.user_cashier = self.env['res.users'].create({
            'name': 'Kasir Finance Integration',
            'login': 'kasir.fin.int@brocode.test',
            'role': 'head_cashier',
            'branch_id': self.branch.id,
        })
        self.user_finance = self.env['res.users'].create({
            'name': 'Staff Finance Integration',
            'login': 'staff.fin.int@brocode.test',
            'role': 'finance',
        })

    def test_fr11_and_fr12_branch_expenses_consolidation(self):
        dummy_receipt = base64.b64encode(b"RECEIPT_INVOICE_IMAGE")

        claim_1 = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'stationery',
            'description': 'Kertas struk kasir 10 roll',
            'amount': 75000.0,
            'receipt_image': dummy_receipt,
        })
        claim_1.action_submit()

        claim_2 = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'cleaning',
            'description': 'Disinfektan dan sabun pembersih kursi',
            'amount': 125000.0,
            'receipt_image': dummy_receipt,
        })
        claim_2.action_submit()

        claim_1.action_approve()
        claim_1.action_reimburse()

        claim_2.action_approve()
        claim_2.action_reimburse()

        self.assertEqual(claim_1.claim_status, 'Reimbursed')
        self.assertEqual(claim_2.claim_status, 'Reimbursed')

        total_reimbursed_branch = sum(self.env['brocode.expense.claim'].search([
            ('branch_id', '=', self.branch.id),
            ('claim_status', '=', 'Reimbursed'),
        ]).mapped('amount'))

        expected_total = 75000.0 + 125000.0
        self.assertEqual(total_reimbursed_branch, expected_total)
