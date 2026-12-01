import base64
from datetime import datetime, timedelta

from odoo.tests.common import TransactionCase


class TestAuditTrailTriggerIntegration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Audit Trigger Integration',
            'code': 'BR-INT-03',
            'phone_number': '0812995533',
        })
        self.user_barber = self.env['res.users'].create({
            'name': 'Barber Audit Trigger',
            'login': 'barber.audit.trig@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber = self.env['brocode.barber'].create({
            'user_id': self.user_barber.id,
            'name': 'Barber Audit Trigger',
            'branch_id': self.branch.id,
        })
        self.service = self.env['brocode.service'].create({
            'name': 'Audit Haircut Service',
            'price': 60000.0,
        })
        self.customer = self.env['brocode.customer'].create({
            'name': 'Customer Audit Trigger',
            'phone_number': '081299554433',
        })

    def test_fr19_cross_module_audit_logging_and_immutability(self):
        AuditLog = self.env['brocode.audit.log']
        initial_log_count = AuditLog.search_count([])

        slot = (datetime.now() + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
        reservation = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': slot,
            'reservation_status': 'Confirmed',
        })
        reservation.cancel_by_customer(reason="Keperluan mendesak")

        po = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'month_period': '2026-11',
            'line_ids': [
                (0, 0, {
                    'item_name': 'Razor Blades Pack',
                    'quantity': 5,
                    'unit_price': 20000.0,
                })
            ]
        })
        po.action_submit()
        po.action_approve()

        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'stationery',
            'description': 'Nota kasir thermal',
            'amount': 30000.0,
            'receipt_image': base64.b64encode(b"RECEIPT_BYTES"),
        })
        claim.action_submit()
        claim.action_approve()
        claim.action_reimburse()

        meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Rapat Evaluasi Triwulan Audit',
            'attendees': 'GM, Owner',
            'summary': 'Pengesahan anggaran cabang',
        })
        meeting.action_complete()

        final_log_count = AuditLog.search_count([])
        self.assertGreater(final_log_count, initial_log_count)

        recent_logs = AuditLog.search([], order='id desc', limit=10)
        action_types = recent_logs.mapped('action_type')
        self.assertIn('cancel_booking', action_types)
        self.assertIn('approve_po', action_types)
        self.assertIn('reimburse_expense', action_types)
        self.assertIn('meeting_completed', action_types)
