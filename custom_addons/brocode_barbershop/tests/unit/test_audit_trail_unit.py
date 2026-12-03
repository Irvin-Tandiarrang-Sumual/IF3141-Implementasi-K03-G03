from datetime import datetime, timedelta

from odoo.exceptions import AccessDenied, UserError
from odoo.tests.common import TransactionCase


class TestAuditTrailUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Audit Unit',
            'code': 'BR-UNIT-06',
            'phone_number': '0812776655',
        })

    def test_fr19_audit_log_creation_and_immutability(self):
        AuditLog = self.env['brocode.audit.log']
        log_entry = AuditLog.log_event(
            action_type='approve_po',
            model_name='brocode.procurement.po',
            record_ref='PO-UNIT-TEST-001',
            details='Approval of PO by GM Unit',
            branch_id=self.branch.id,
        )

        self.assertEqual(log_entry.action_type, 'approve_po')
        self.assertEqual(log_entry.record_ref, 'PO-UNIT-TEST-001')

        with self.assertRaises(UserError):
            log_entry.write({'details': 'Tampered log content'})

        with self.assertRaises(UserError):
            log_entry.unlink()

    def test_fr18_role_based_integrity_blocks_active_reservation_deletion(self):
        user_barber = self.env['res.users'].create({
            'name': 'Barber FR18',
            'login': 'barber.fr18@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        barber = self.env['brocode.barber'].create({
            'user_id': user_barber.id,
            'name': 'Barber FR18',
            'branch_id': self.branch.id,
        })
        service = self.env['brocode.service'].create({
            'name': 'Service FR18',
            'price': 50000.0,
        })
        customer = self.env['brocode.customer'].create({
            'name': 'Customer FR18',
            'phone_number': '081234567899',
        })
        active_res = self.env['brocode.reservation'].create({
            'customer_id': customer.id,
            'branch_id': self.branch.id,
            'barber_id': barber.id,
            'service_id': service.id,
            'service_time': datetime.now() + timedelta(days=2),
            'reservation_status': 'Confirmed',
        })

        with self.assertRaises(UserError):
            active_res.unlink()

    def test_fr18_account_lockout_after_consecutive_failed_logins(self):
        user = self.env['res.users'].create({
            'name': 'Test Login User',
            'login': 'test.login@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.assertFalse(user.is_locked)
        self.assertEqual(user.failed_login_attempts, 0)

        for _ in range(5):
            user.increment_failed_attempts()

        self.assertEqual(user.failed_login_attempts, 5)
        self.assertTrue(user.is_locked)
        self.assertTrue(user.lock_until)

        user.unlock_account()
        self.assertFalse(user.is_locked)
        self.assertFalse(user.lock_until)
        self.assertEqual(user.failed_login_attempts, 0)

    def test_fr18_automatic_lockout_on_check_credentials(self):
        user = self.env['res.users'].create({
            'name': 'Auto Lockout User',
            'login': 'autolock@brocode.test',
            'password': 'CorrectPassword123!',
            'role': 'cashier',
            'branch_id': self.branch.id,
        })

        # 2 failed attempts followed by a valid login should reset counter
        for _ in range(2):
            with self.assertRaises(AccessDenied):
                user._check_credentials({'type': 'password', 'password': 'wrong'}, {'interactive': True})
        self.assertEqual(user.failed_login_attempts, 2)
        self.assertFalse(user.is_locked)

        res = user._check_credentials({'type': 'password', 'password': 'CorrectPassword123!'}, {'interactive': True})
        self.assertEqual(res['uid'], user.id)
        self.assertEqual(user.failed_login_attempts, 0)

        # 5 consecutive failed attempts trigger 15-minute lockout + audit log
        for _ in range(5):
            with self.assertRaises(AccessDenied):
                user._check_credentials({'type': 'password', 'password': 'wrong'}, {'interactive': True})

        self.assertEqual(user.failed_login_attempts, 5)
        self.assertTrue(user.is_locked)
        self.assertTrue(user.lock_until)

        logs = self.env['brocode.audit.log'].search([
            ('action_type', '=', 'security_event'),
            ('record_ref', '=', 'autolock@brocode.test'),
        ])
        self.assertTrue(len(logs) >= 1)

        # 6th attempt even with CORRECT password must be blocked while locked
        with self.assertRaises(AccessDenied):
            user._check_credentials({'type': 'password', 'password': 'CorrectPassword123!'}, {'interactive': True})

        # Once lock_until expires, valid login succeeds and auto-unlocks
        user.write({'lock_until': datetime.now() - timedelta(minutes=1)})
        res_after_expiry = user._check_credentials({'type': 'password', 'password': 'CorrectPassword123!'}, {'interactive': True})
        self.assertEqual(res_after_expiry['uid'], user.id)
        self.assertFalse(user.is_locked)
        self.assertEqual(user.failed_login_attempts, 0)

    def test_fr18_role_based_access_verification(self):
        user_finance = self.env['res.users'].create({
            'name': 'Staff Finance FR18',
            'login': 'staff.finance@brocode.test',
            'role': 'finance',
            'branch_id': self.branch.id,
        })
        user_barber = self.env['res.users'].create({
            'name': 'Barber Access FR18',
            'login': 'barber.access@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })

        self.assertTrue(user_finance.verify_role_access('finance'))
        self.assertFalse(user_barber.verify_role_access('finance'))
        self.assertTrue(user_barber.verify_role_access('operations'))
