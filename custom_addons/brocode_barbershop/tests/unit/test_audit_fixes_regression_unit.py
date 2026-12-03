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

    def test_p0_executive_report_respects_date_filter(self):
        in_range_dt = datetime(2026, 10, 15, 14, 0, 0)
        out_range_dt = datetime(2026, 9, 15, 14, 0, 0)
        self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': in_range_dt,
            'total_price': 100000.0,
            'reservation_status': 'Completed',
        })
        self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': out_range_dt,
            'total_price': 250000.0,
            'reservation_status': 'Completed',
        })
        self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'expense_date': date(2026, 10, 16),
            'category': 'cashier_operational',
            'amount': 20000.0,
            'claim_status': 'Reimbursed',
        })
        self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'expense_date': date(2026, 9, 16),
            'category': 'cashier_operational',
            'amount': 90000.0,
            'claim_status': 'Reimbursed',
        })
        report = self.user_barber.generate_executive_report('2026-10-01', '2026-10-31', branch_id=self.branch.id)
        self.assertEqual(report['gross_revenue'], 100000.0)
        self.assertEqual(report['reimbursement_expenses'], 20000.0)
        self.assertEqual(report['net_profit'], 80000.0)

    def test_p0_check_min_barber_quota_counts_distinct_barbers(self):
        target_day = date.today() + timedelta(days=5)
        self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber.id,
            'branch_id': self.branch.id,
            'schedule_date': target_day,
            'start_time': 10.0,
            'end_time': 14.0,
            'availability_status': 'available',
        })
        self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber.id,
            'branch_id': self.branch.id,
            'schedule_date': target_day,
            'start_time': 15.0,
            'end_time': 19.0,
            'availability_status': 'available',
        })
        result = self.branch.check_min_barber_quota(target_date=target_day)
        self.assertEqual(result['active_barbers_count'], 1)
        self.assertTrue(result['is_understaffed'])

    def test_p0_meeting_agenda_completed_status_change_blocked(self):
        meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Immutable Status Test',
            'meeting_date': date.today(),
            'attendees': 'Owner, GM',
            'summary': 'Finalized summary',
            'status': 'scheduled',
        })
        meeting.action_complete()
        self.assertEqual(meeting.status, 'completed')
        with self.assertRaises(UserError):
            meeting.write({'status': 'draft'})

    def test_p0_audit_log_stores_ip_and_before_after_values(self):
        log = self.env['brocode.audit.log'].log_event(
            action_type='approve_po',
            model_name='brocode.procurement.po',
            record_ref='PO-BC-TEST-0001',
            details='Approved PO in test',
            branch_id=self.branch.id,
            ip_address='10.20.30.40',
            old_value='po_status=Submitted',
            new_value='po_status=Approved',
        )
        self.assertEqual(log.ip_address, '10.20.30.40')
        self.assertEqual(log.old_value, 'po_status=Submitted')
        self.assertEqual(log.new_value, 'po_status=Approved')
        # Verify init() executes without error
        self.env['brocode.audit.log'].init()

    def test_p0_rbac_csv_and_groups_least_privilege(self):
        import csv
        import os
        addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        csv_path = os.path.join(addon_dir, 'security', 'ir.model.access.csv')
        restricted_models = {
            'model_brocode_expense_claim',
            'model_brocode_procurement_po',
            'model_brocode_procurement_line',
            'model_brocode_audit_log',
        }
        with open(csv_path, encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh))
        for row in rows:
            if row['model_id:id'] in restricted_models:
                self.assertNotEqual(
                    row['group_id:id'],
                    'base.group_user',
                    f"base.group_user must not have access to {row['model_id:id']}",
                )
        groups_path = os.path.join(addon_dir, 'security', 'security_groups.xml')
        with open(groups_path, encoding='utf-8') as fh:
            groups_xml = fh.read()
        self.assertIn('group_brocode_office_boy', groups_xml)
        self.assertIn('group_brocode_head_cashier', groups_xml)
