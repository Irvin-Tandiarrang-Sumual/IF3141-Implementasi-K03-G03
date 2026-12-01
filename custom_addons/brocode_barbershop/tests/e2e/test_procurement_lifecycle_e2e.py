from odoo.tests.common import TransactionCase


class TestProcurementLifecycleE2E(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang E2E Procurement',
            'code': 'BR-E2E-02',
            'phone_number': '0812992233',
        })
        self.shampoo = self.env['brocode.inventory.item'].create({
            'name': 'Professional Anti-Dandruff Shampoo 1L',
            'sku': 'SKU-E2E-SHAMPOO',
            'branch_id': self.branch.id,
            'current_stock': 5,
            'unit_price': 120000.0,
        })
        self.cape = self.env['brocode.inventory.item'].create({
            'name': 'Waterproof Barber Cape Gold Logo',
            'sku': 'SKU-E2E-CAPE',
            'branch_id': self.branch.id,
            'current_stock': 8,
            'unit_price': 45000.0,
        })

    def test_procurement_full_lifecycle_e2e(self):
        initial_shampoo_stock = self.shampoo.current_stock
        initial_cape_stock = self.cape.current_stock

        shampoo_order_qty = 10
        cape_order_qty = 15

        po = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'month_period': '2026-11',
            'is_urgent': False,
            'line_ids': [
                (0, 0, {
                    'item_id': self.shampoo.id,
                    'quantity': shampoo_order_qty,
                    'unit_price': 120000.0,
                }),
                (0, 0, {
                    'item_id': self.cape.id,
                    'quantity': cape_order_qty,
                    'unit_price': 45000.0,
                }),
            ]
        })
        self.assertEqual(po.po_status, 'DraftRequest')

        shampoo_subtotal = shampoo_order_qty * 120000.0
        cape_subtotal = cape_order_qty * 45000.0
        expected_budget = shampoo_subtotal + cape_subtotal
        self.assertEqual(po.total_budget, expected_budget)

        po.action_submit()
        self.assertEqual(po.po_status, 'Submitted')

        po.action_approve()
        self.assertEqual(po.po_status, 'Approved')

        po.action_receive()
        self.assertEqual(po.po_status, 'Received')

        self.shampoo.invalidate_recordset(['current_stock'])
        self.cape.invalidate_recordset(['current_stock'])
        self.assertEqual(self.shampoo.current_stock, initial_shampoo_stock + shampoo_order_qty)
        self.assertEqual(self.cape.current_stock, initial_cape_stock + cape_order_qty)
