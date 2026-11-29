from odoo.tests.common import TransactionCase


class TestProcurementInventoryIntegration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Integrasi Dipatiukur',
            'code': 'BR-INT-02',
            'phone_number': '0812993344',
        })
        self.tonic = self.env['brocode.inventory.item'].create({
            'name': 'Premium Hair Tonic 250ml',
            'sku': 'SKU-INT-TONIC',
            'branch_id': self.branch.id,
            'current_stock': 15,
            'unit_price': 60000.0,
        })

    def test_fr10_goods_receipt_updates_inventory_stock(self):
        initial_stock = self.tonic.current_stock
        order_qty = 25

        po = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'month_period': '2026-11',
            'line_ids': [
                (0, 0, {
                    'item_id': self.tonic.id,
                    'quantity': order_qty,
                    'unit_price': 60000.0,
                })
            ]
        })
        po.action_submit()
        po.action_approve()
        self.assertEqual(po.po_status, 'Approved')

        po.action_receive()

        self.assertEqual(po.po_status, 'Received')
        self.tonic.invalidate_recordset(['current_stock'])
        self.assertEqual(self.tonic.current_stock, initial_stock + order_qty)
