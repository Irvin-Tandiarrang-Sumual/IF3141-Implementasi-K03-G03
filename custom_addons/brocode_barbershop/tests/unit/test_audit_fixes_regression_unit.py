from datetime import date, datetime, timedelta

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestAuditFixesRegressionUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Regression Test',
            'code': 'BR-REG-01',
            'address': 'Jl. Regression No. 1, Bandung',
            'phone_number': '081199887766',
            'seating_capacity': 4,
            'min_barber_quota': 4,
            'operating_hours': '10:00 - 21:00 WIB',
        })
        self.user_barber = self.env['res.users'].create({
            'name': 'Barber Regression',
            'login': 'barber.reg@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber = self.env['brocode.barber'].create({
            'user_id': self.user_barber.id,
            'name': 'Barber Regression',
            'specialization': 'fade',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        self.service = self.env['brocode.service'].create({
            'name': 'Regression Cut',
            'duration_minutes': 45,
            'price': 60000.0,
        })
        self.customer = self.env['brocode.customer'].create({
            'name': 'Pelanggan Regression',
            'phone_number': '081277665544',
        })

    def test_fr06_create_schedule_directly_on_leave_flags_impacted_reservation(self):
        target_day = date.today() + timedelta(days=2)
        slot_dt = datetime.combine(target_day, datetime.min.time()).replace(hour=14)
        res = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': slot_dt,
            'reservation_status': 'Confirmed',
        })
        self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber.id,
            'schedule_date': target_day,
            'start_time': 10.0,
            'end_time': 18.0,
            'availability_status': 'on_leave',
            'absence_reason': 'Sakit mendadak (FR-06 create hook)',
        })
        self.assertTrue(res.is_impacted)

    def test_fr07_ui_quota_audit_returns_notification_action(self):
        action = self.branch.action_audit_staffing_quota_ui()
        self.assertEqual(action['type'], 'ir.actions.client')
        self.assertEqual(action['tag'], 'display_notification')
        self.assertEqual(action['params']['type'], 'danger')

    def test_fr08_procurement_after_cutoff_flag(self):
        po_late = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'submission_date': date(2026, 10, 26),
        })
        po_late._compute_is_after_cutoff()
        self.assertTrue(po_late.is_after_cutoff)

        po_normal = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'submission_date': date(2026, 10, 20),
        })
        po_normal._compute_is_after_cutoff()
        self.assertFalse(po_normal.is_after_cutoff)

    def test_fr13_store_readiness_operational_transition(self):
        rd = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': date.today(),
            'checklist_cleanliness': True,
            'checklist_sterilization': True,
            'checklist_cash_register': True,
        })
        rd.action_open_store()
        self.assertEqual(rd.opening_status, 'StoreOpen')
        rd.action_mark_operational()
        self.assertEqual(rd.opening_status, 'Operational')

    def test_fr15_action_item_request_revision_from_under_review(self):
        meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Monthly Evaluation Regression',
            'meeting_date': date.today(),
            'attendees': 'Owner, GM',
            'summary': 'Evaluasi bulanan.',
            'status': 'scheduled',
        })
        item = self.env['brocode.action.item'].create({
            'meeting_id': meeting.id,
            'assigned_to': self.user_barber.id,
            'task_description': 'Siapkan laporan operasional cabang',
            'deadline': date.today() + timedelta(days=3),
        })
        item.action_start()
        item.submit_task_result(notes='Draft v1 selesai')
        self.assertEqual(item.status, 'UnderReview')
        item.action_request_revision()
        self.assertEqual(item.status, 'InProgress')

    def test_fr17_branch_net_profit_and_margin(self):
        slot_dt = datetime.now() + timedelta(days=3)
        self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': slot_dt,
            'total_price': 100000.0,
            'reservation_status': 'Completed',
        })
        self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'cashier_operational',
            'amount': 25000.0,
            'claim_status': 'Reimbursed',
        })
        self.assertEqual(self.branch.get_net_profit(), 75000.0)
        self.assertAlmostEqual(self.branch.get_net_profit_margin(), 75.0)

    def test_fr03_ui_cancel_writes_audit_log(self):
        slot_dt = datetime.now() + timedelta(days=4)
        res = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': slot_dt,
            'reservation_status': 'Confirmed',
            'cancellation_reason': 'Customer called front office',
        })
        res.action_cancel()
        self.assertEqual(res.reservation_status, 'Cancelled')
        logs = self.env['brocode.audit.log'].search([('action_type', '=', 'cancel_booking'), ('res_id', '=', res.id)])
        self.assertTrue(len(logs) >= 1)
