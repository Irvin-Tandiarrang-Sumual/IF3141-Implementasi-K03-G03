from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestProcurementUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Procurement Unit Test',
            'code': 'BR-UNIT-03',
            'phone_number': '0811002233',
        })
        self.pomade = self.env['brocode.inventory.item'].create({
            'name': 'Oil-based Classic Pomade Unit',
            'sku': 'SKU-UNIT-POMADE',
            'branch_id': self.branch.id,
            'current_stock': 10,
            'unit_price': 85000.0,
        })
        self.blade = self.env['brocode.inventory.item'].create({
            'name': 'Razor Blades Unit Pack',
            'sku': 'SKU-UNIT-BLADE',
            'branch_id': self.branch.id,
            'current_stock': 50,
            'unit_price': 15000.0,
        })

    def test_fr08_procurement_po_creation_and_budget_calculation(self):
        po = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'month_period': '2026-11',
            'is_urgent': False,
            'line_ids': [
                (0, 0, {
                    'inventory_item_id': self.pomade.id,
                    'item_name': self.pomade.name,
                    'quantity': 10,
                    'unit_price': 85000.0,
                }),
                (0, 0, {
                    'inventory_item_id': self.blade.id,
                    'item_name': self.blade.name,
                    'quantity': 20,
                    'unit_price': 15000.0,
                }),
            ]
        })

        pomade_subtotal = 10 * 85000.0
        blade_subtotal = 20 * 15000.0
        expected_total = pomade_subtotal + blade_subtotal
        self.assertEqual(po.total_budget, expected_total)
        self.assertEqual(po.po_status, 'DraftRequest')

    def test_fr09_po_rejection_requires_rejection_reason(self):
        po = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'month_period': '2026-11',
            'line_ids': [
                (0, 0, {
                    'inventory_item_id': self.pomade.id,
                    'item_name': self.pomade.name,
                    'quantity': 5,
                    'unit_price': 85000.0,
                })
            ]
        })
        po.action_submit()

        with self.assertRaises(UserError):
            po.action_reject(reason="   ")

    def test_fr09_submitted_or_approved_po_cannot_be_deleted(self):
        po = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'month_period': '2026-11',
            'line_ids': [
                (0, 0, {
                    'inventory_item_id': self.pomade.id,
                    'item_name': self.pomade.name,
                    'quantity': 2,
                    'unit_price': 85000.0,
                })
            ]
        })
        po.action_submit()
        with self.assertRaises(UserError):
            po.unlink()

    def test_fr08_line_quantity_and_price_validation(self):
        with self.assertRaises(ValidationError):
            self.env['brocode.procurement.po'].create({
                'branch_id': self.branch.id,
                'month_period': '2026-11',
                'line_ids': [
                    (0, 0, {
                        'inventory_item_id': self.pomade.id,
                        'item_name': self.pomade.name,
                        'quantity': 0,
                        'unit_price': 85000.0,
                    })
                ]
            })

    def test_fr09_sequence_aliases_workflow(self):
        po = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'month_period': '2026-11',
            'is_urgent': True,
            'line_ids': [
                (0, 0, {
                    'inventory_item_id': self.pomade.id,
                    'item_name': self.pomade.name,
                    'quantity': 3,
                    'unit_price': 85000.0,
                })
            ]
        })
        po.submitRequest()
        self.assertEqual(po.po_status, 'Submitted')
        po.approvePO()
        self.assertEqual(po.po_status, 'Approved')
        po.confirmGoodsReceived()
        self.assertEqual(po.po_status, 'Received')
