from datetime import date, datetime, timedelta

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestSystemConfigUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.config = self.env['brocode.system.config'].create({
            'name': 'Brocode Barbershop System Policy',
            'company_name': 'BROCODE BARBERSHOP',
        })
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Config Test',
            'code': 'BR-CFG-01',
            'address': 'Jl. Config No. 1',
            'phone_number': '081100112233',
        })
        self.user_barber = self.env['res.users'].create({
            'name': 'Barber Config',
            'login': 'barber.cfg@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber = self.env['brocode.barber'].create({
            'user_id': self.user_barber.id,
            'name': 'Barber Config',
            'specialization': 'classic',
            'branch_id': self.branch.id,
        })
        self.service = self.env['brocode.service'].create({
            'name': 'Config Haircut',
            'duration_minutes': 45,
            'price': 55000.0,
        })
        self.customer = self.env['brocode.customer'].create({
            'name': 'Pelanggan Config',
            'phone_number': '081233445566',
        })

    def test_config_dynamic_reschedule_limit(self):
        self.config.write({'max_reschedule_allowed': 2})
        slot_1 = (datetime.now() + timedelta(days=2, hours=2)).replace(minute=0, second=0, microsecond=0)
        slot_2 = (datetime.now() + timedelta(days=2, hours=4)).replace(minute=0, second=0, microsecond=0)
        slot_3 = (datetime.now() + timedelta(days=2, hours=6)).replace(minute=0, second=0, microsecond=0)
        slot_4 = (datetime.now() + timedelta(days=2, hours=8)).replace(minute=0, second=0, microsecond=0)

        res = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber.id,
            'service_id': self.service.id,
            'service_time': slot_1,
            'reservation_status': 'Confirmed',
        })
        res.reschedule_by_customer(slot_2.strftime('%Y-%m-%d %H:%M:%S'))
        res.reschedule_by_customer(slot_3.strftime('%Y-%m-%d %H:%M:%S'))
        self.assertEqual(res.reschedule_count, 2)
        with self.assertRaises(ValidationError):
            res.reschedule_by_customer(slot_4.strftime('%Y-%m-%d %H:%M:%S'))

    def test_config_dynamic_overtime_threshold(self):
        self.config.write({'closing_overtime_hour': 22.0})
        rd = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': date.today(),
            'closing_time': 21.75,
        })
        rd.action_close_store()
        self.assertEqual(rd.closing_status, 'ClosedOnTime')

    def test_config_dynamic_procurement_cutoff_and_petty_cash_limit(self):
        self.config.write({
            'procurement_cutoff_day': 20,
            'petty_cash_max_limit': 500000.0,
        })
        po = self.env['brocode.procurement.po'].create({
            'branch_id': self.branch.id,
            'submission_date': date(2026, 11, 21),
        })
        po._compute_is_after_cutoff()
        self.assertTrue(po.is_after_cutoff)

        claim = self.env['brocode.expense.claim'].create({
            'branch_id': self.branch.id,
            'category': 'facility_repair',
            'amount': 650000.0,
        })
        claim._compute_exceeds_petty_cash_limit()
        self.assertTrue(claim.exceeds_petty_cash_limit)

    def test_config_dynamic_security_lockout_threshold(self):
        self.config.write({'max_failed_login_attempts': 3, 'account_lock_duration_minutes': 30})
        for _ in range(3):
            self.user_barber.increment_failed_attempts()
        self.assertTrue(self.user_barber.is_locked)

    def test_config_audit_delete_protection_and_reset(self):
        with self.assertRaises(UserError):
            self.config.unlink()

        self.config.write({'company_name': 'BROCODE EXECUTIVE'})
        self.assertEqual(self.branch.get_company_brand_name(), 'BROCODE EXECUTIVE')
        logs = self.env['brocode.audit.log'].search([('model_name', '=', 'brocode.system.config')])
        self.assertTrue(len(logs) >= 1)

        self.config.action_reset_defaults()
        self.assertEqual(self.config.company_name, 'BROCODE BARBERSHOP')
        self.assertEqual(self.config.procurement_cutoff_day, 25)

    def test_config_validation_rejects_invalid_values(self):
        with self.assertRaises(ValidationError):
            self.config.write({'procurement_cutoff_day': 35})
        with self.assertRaises(ValidationError):
            self.config.write({'slot_duration_minutes': 5})
