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
        slot_dt = datetime.combine(target_day, datetime.min.time()).replace(hour=7)  # 14:00 WIB in UTC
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

    def test_p1_duration_overlap_capacity_14_day_limit_and_auto_noshow(self):
        long_service = self.env['brocode.service'].create({
            'name': 'Full Treatment 75m',
            'duration_minutes': 75,
            'price': 95000.0,
        })
        base_slot = (datetime.now() + timedelta(days=3)).replace(hour=14, minute=0, second=0, microsecond=0)
        self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': long_service.id,
            'service_time': base_slot,
            'reservation_status': 'Confirmed',
        })
        # 14:45 overlaps with 14:00 - 15:15
        with self.assertRaises(ValidationError):
            self.env['brocode.reservation'].create({
                'customer_id': self.customer.id,
                'branch_id': self.branch.id,
                'barber_id': self.barber.id,
                'service_id': self.service.id,
                'service_time': base_slot + timedelta(minutes=45),
                'reservation_status': 'Confirmed',
            })

        # Max advance 14 days
        too_far = (datetime.now() + timedelta(days=20)).strftime('%Y-%m-%d %H:%M:%S')
        with self.assertRaises(ValidationError):
            self.env['brocode.reservation'].api_lock_slot(
                customer_name='Far Customer',
                phone_number='081234560000',
                barber_id=self.barber.id,
                branch_id=self.branch.id,
                service_id=self.service.id,
                service_time_str=too_far,
            )

        # Auto NoShow after 15 minutes
        past_slot = datetime.now() - timedelta(minutes=25)
        overdue_res = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': past_slot,
            'reservation_status': 'Confirmed',
        })
        count = self.env['brocode.reservation'].action_mark_overdue_no_show()
        self.assertGreaterEqual(count, 1)
        self.assertEqual(overdue_res.reservation_status, 'NoShow')

    def test_p1_cancel_requires_reason_and_staff_reassign(self):
        target_day = date.today() + timedelta(days=4)
        slot_dt = datetime.combine(target_day, datetime.min.time()).replace(hour=13)
        res = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': slot_dt,
            'reservation_status': 'Confirmed',
            'is_impacted': True,
            'impact_reason': 'Original barber on leave',
        })
        with self.assertRaises(ValidationError):
            res.action_cancel()
        with self.assertRaises(ValidationError):
            res.cancel_by_customer('')

        backup_user = self.env['res.users'].create({
            'name': 'Backup Barber',
            'login': 'backup.barber@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        backup_barber = self.env['brocode.barber'].create({
            'user_id': backup_user.id,
            'name': 'Backup Barber',
            'specialization': 'classic',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        res.action_reschedule_or_reassign(new_barber_id=backup_barber.id, notes='Reassigned to backup barber')
        self.assertEqual(res.barber_id.id, backup_barber.id)
        self.assertFalse(res.is_impacted)

    def test_p1_petty_cash_balance_deduction_and_receipt_validation(self):
        import base64
        self.branch.write({'petty_cash_balance': 1500000.0})
        # Forbidden extension
        with self.assertRaises(ValidationError):
            self.env['brocode.expense.claim'].create({
                'branch_id': self.branch.id,
                'category': 'store_sanitation',
                'description': 'Invalid exe receipt',
                'amount': 50000.0,
                'receipt_filename': 'malware.exe',
                'receipt_image': base64.b64encode(b'DATA'),
            })
        # Valid PDF receipt & balance deduction
        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'store_sanitation',
            'description': 'Cleaning supplies',
            'amount': 185000.0,
            'receipt_filename': 'struk.pdf',
            'receipt_image': base64.b64encode(b'%PDF-1.4 sample receipt'),
        })
        claim.action_submit()
        claim.action_approve()
        claim.action_reimburse()
        self.assertEqual(claim.claim_status, 'Reimbursed')
        self.assertEqual(self.branch.petty_cash_balance, 1315000.0)
        self.assertTrue(claim.reimbursed_at)

        # Insufficient petty cash balance
        self.branch.write({'petty_cash_balance': 100000.0})
        big_claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'cashier_operational',
            'description': 'Exceeds balance',
            'amount': 185000.0,
            'receipt_filename': 'nota.jpg',
            'receipt_image': base64.b64encode(b'\xff\xd8\xff\xe0jpgdata'),
        })
        big_claim.action_submit()
        big_claim.action_approve()
        with self.assertRaises(UserError):
            big_claim.action_reimburse()

    def test_p1_barber_absence_validation_reason_proof_and_past_date(self):
        import base64
        # Past date rejected
        with self.assertRaises(ValidationError):
            self.env['brocode.barber.schedule'].create({
                'barber_id': self.barber.id,
                'branch_id': self.branch.id,
                'schedule_date': date.today() - timedelta(days=2),
                'start_time': 10.0,
                'end_time': 18.0,
                'availability_status': 'on_leave',
                'absence_reason': 'Backdated sick leave',
            })
        # action_mark_on_leave requires reason AND proof
        sched = self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber.id,
            'branch_id': self.branch.id,
            'schedule_date': date.today() + timedelta(days=6),
            'start_time': 10.0,
            'end_time': 18.0,
            'availability_status': 'available',
        })
        with self.assertRaises(ValidationError):
            sched.action_mark_on_leave()
        sched.write({'absence_reason': 'Demam tinggi'})
        with self.assertRaises(ValidationError):
            sched.action_mark_on_leave()
        sched.write({
            'absence_proof': base64.b64encode(b'%PDF-1.4 surat dokter'),
            'absence_proof_filename': 'surat_dokter.pdf',
        })
        sched.action_mark_on_leave()
        self.assertEqual(sched.availability_status, 'on_leave')

    def test_p2_executive_report_wizard_and_xlsx_export(self):
        import base64
        import io
        import zipfile
        # Inverted dates rejected
        with self.assertRaises(ValidationError):
            self.env['brocode.executive.report.wizard'].create({
                'start_date': date(2026, 10, 31),
                'end_date': date(2026, 10, 1),
            })

        # Valid period + XLSX generation
        self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': datetime(2026, 11, 10, 14, 0, 0),
            'total_price': 120000.0,
            'reservation_status': 'Completed',
        })
        wizard = self.env['brocode.executive.report.wizard'].create({
            'start_date': date(2026, 11, 1),
            'end_date': date(2026, 11, 30),
            'branch_id': self.branch.id,
        })
        data = wizard.get_report_data()
        self.assertEqual(data['gross_revenue'], 120000.0)
        self.assertEqual(data['completed_visits'], 1)

        action = wizard.action_export_xlsx()
        self.assertEqual(action['type'], 'ir.actions.act_url')
        self.assertTrue(wizard.report_filename.endswith('.xlsx'))
        raw_xlsx = base64.b64decode(wizard.report_file)
        with zipfile.ZipFile(io.BytesIO(raw_xlsx), 'r') as zf:
            self.assertIn('xl/worksheets/sheet1.xml', zf.namelist())

    def test_p2_operational_dashboard_and_store_readiness_checklist(self):
        import json
        rd = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': date.today(),
            'opening_time': 9.5,
            'checklist_cleanliness': True,
            'checklist_sterilization': True,
            'checklist_cash_register': True,
            'checklist_ac_lights': True,
            'checklist_towels': True,
            'facility_notes': 'All equipment normal',
        })
        rd._compute_opening_punctuality()
        rd._compute_checklist_data_json()
        self.assertEqual(rd.opening_punctuality, 'OnTime')
        snapshot = json.loads(rd.checklist_data_json)
        self.assertTrue(snapshot['ac_lights_audio'])
        self.assertTrue(snapshot['clean_towels'])

        rd.action_open_store()
        dash = self.branch.getBranchDashboard()
        self.assertEqual(dash['today_readiness_status'], 'StoreOpen')
        self.assertIn('chair_occupancy_rate', dash)

    def test_p2_meeting_sla_and_action_item_enhancements(self):
        past_meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Past SLA Meeting',
            'meeting_date': date.today() - timedelta(days=2),
            'attendees': 'Owner, GM',
            'summary': 'Pending lock',
            'status': 'scheduled',
        })
        sla_count = self.env['brocode.meeting.agenda'].action_check_minutes_sla_24h()
        self.assertGreaterEqual(sla_count, 1)

        meeting = self.env['brocode.meeting.agenda'].createAgenda(
            title='Monthly Eval P2',
            meeting_date=date.today(),
            attendees='Owner, GM, Finance',
            summary='Strategic decisions',
        )
        self.assertTrue(meeting.code)
        meeting.action_start_meeting()
        self.assertEqual(meeting.status, 'in_progress')
        meeting.action_complete()
        self.assertTrue(meeting.locked_at)

        task = self.env['brocode.action.item'].create({
            'meeting_id': meeting.id,
            'assigned_to': self.user_barber.id,
            'task_description': 'Prepare branch report',
            'deadline': date.today() + timedelta(days=1),
            'priority': 'high',
        })
        self.assertTrue(task.code)
        rem_count = self.env['brocode.action.item'].action_send_deadline_reminders()
        self.assertGreaterEqual(rem_count, 1)

    def test_p3_class_diagram_contracts_and_quarterly_rbac_audit(self):
        cust = self.env['brocode.customer'].registerCustomer('Andi Saputra', '081299001122')
        self.assertEqual(cust.phone_number, '081299001122')
        details = self.service.getServiceDetails()
        self.assertEqual(details['duration_minutes'], 45)
        self.assertEqual(self.service.calculateServicePrice(2), 120000.0)

        item = self.env['brocode.inventory.item'].create({
            'name': 'Pomade P3 Test',
            'category': 'hair_care',
            'unit': 'can',
            'min_stock': 10,
            'current_stock': 5,
            'estimated_price': 45000.0,
        })
        alerts = item.checkLowStockAlert()
        self.assertTrue(len(alerts) == 1)
        item.updateStock(10)
        self.assertEqual(item.current_stock, 15)

        log = self.env['brocode.audit.log'].action_quarterly_rbac_audit_reminder()
        self.assertEqual(log.record_ref, 'CR4-QUARTERLY-RBAC-AUDIT')

    def test_create_reservation_with_string_service_time(self):
        future_str = (datetime.now() + timedelta(days=2)).strftime('%Y-%m-%d 14:00:00')
        res = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': future_str,
            'reservation_status': 'Confirmed',
        })
        res._compute_service_end_time()
        self.assertTrue(res.service_end_time)

    def test_action_security_blocks_barber_without_info_disclosure(self):
        import csv
        import os
        import xml.etree.ElementTree as ET
        from types import SimpleNamespace
        from odoo.exceptions import AccessError
        from brocode_barbershop.models.action_security import _check_action_groups

        addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

        # 1. Verify action_item and system_config do not grant base.group_user in CSV
        csv_path = os.path.join(addon_dir, 'security', 'ir.model.access.csv')
        with open(csv_path, encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh))
        for row in rows:
            if row['model_id:id'] in ('model_brocode_action_item', 'model_brocode_system_config'):
                self.assertNotEqual(row['group_id:id'], 'base.group_user')

        # 2. Verify restricted act_window XML actions declare groups_id and exclude barber
        restricted_actions = {
            'views/dashboard_reporting_views.xml': [
                'brocode_operational_dashboard_action',
                'brocode_executive_report_wizard_action',
                'brocode_reservation_report_action',
                'brocode_procurement_report_action',
                'brocode_expense_report_action',
            ],
            'views/system_config_views.xml': ['brocode_system_config_action'],
            'views/meeting_views.xml': ['brocode_meeting_agenda_action', 'brocode_action_item_action'],
            'views/audit_log_views.xml': ['brocode_audit_log_action'],
            'views/store_readiness_views.xml': ['brocode_store_readiness_action'],
            'views/expense_views.xml': ['brocode_expense_claim_action'],
            'views/procurement_views.xml': ['brocode_procurement_po_action'],
            'views/inventory_item_views.xml': ['brocode_inventory_item_action'],
        }
        for rel_path, action_ids in restricted_actions.items():
            tree = ET.parse(os.path.join(addon_dir, rel_path))
            root = tree.getroot()
            for act_id in action_ids:
                rec = root.find(f".//record[@id='{act_id}']")
                self.assertIsNotNone(rec, f"Missing action {act_id} in {rel_path}")
                grp_field = rec.find("./field[@name='groups_id']")
                self.assertIsNotNone(grp_field, f"Action {act_id} must declare groups_id")
                eval_attr = grp_field.attrib.get('eval', '')
                self.assertNotIn('group_brocode_barber', eval_attr)

        # 3. Verify _check_action_groups blocks unauthorized users with generic message (no info leak)
        barber_user = SimpleNamespace(
            groups_id={'group_brocode_barber'},
            has_group=lambda g: g == 'brocode_barbershop.group_brocode_barber',
            _is_superuser=lambda: False,
        )
        barber_env = SimpleNamespace(uid=20, user=barber_user)
        with self.assertRaises(AccessError) as ctx:
            _check_action_groups(barber_env, {'group_brocode_gm', 'group_brocode_owner'})
        self.assertEqual(str(ctx.exception), 'Access denied.')

        # 4. Verify authorized user & system admin are allowed
        gm_user = SimpleNamespace(
            groups_id={'group_brocode_gm'},
            has_group=lambda g: g == 'brocode_barbershop.group_brocode_gm',
            _is_superuser=lambda: False,
        )
        _check_action_groups(SimpleNamespace(uid=10, user=gm_user), {'group_brocode_gm'})

        admin_user = SimpleNamespace(
            groups_id={'base.group_system'},
            has_group=lambda g: g == 'base.group_system',
            _is_superuser=lambda: False,
        )
        _check_action_groups(SimpleNamespace(uid=2, user=admin_user), {'group_brocode_gm'})
