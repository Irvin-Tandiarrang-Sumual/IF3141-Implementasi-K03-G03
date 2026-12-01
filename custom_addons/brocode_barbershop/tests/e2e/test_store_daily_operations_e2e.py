from datetime import date, datetime, timedelta

from odoo.tests.common import TransactionCase


class TestStoreDailyOperationsE2E(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang E2E Daily Ops',
            'code': 'BR-E2E-03',
            'phone_number': '0812994455',
        })
        self.user_barber = self.env['res.users'].create({
            'name': 'Dani Senior Barber',
            'login': 'dani.e2e@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber_dani = self.env['brocode.barber'].create({
            'user_id': self.user_barber.id,
            'name': 'Dani Barber',
            'specialization': 'beard',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        self.service = self.env['brocode.service'].create({
            'name': 'Beard Grooming & Hot Towel',
            'price': 45000.0,
        })
        self.customer = self.env['brocode.customer'].create({
            'name': 'Fajar Hidayat',
            'phone_number': '081255556666',
        })

    def test_daily_store_operations_full_lifecycle_e2e(self):
        today = date.today()

        opening = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': today,
            'checklist_cleanliness': True,
            'checklist_sterilization': True,
            'checklist_cash_register': True,
        })
        opening.action_open_store()
        self.assertEqual(opening.opening_status, 'StoreOpen')

        reservation = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_dani.id,
            'service_id': self.service.id,
            'service_time': datetime.now() - timedelta(hours=1),
            'total_price': 45000.0,
            'reservation_status': 'Confirmed',
        })
        reservation.action_start_service()
        self.assertEqual(reservation.reservation_status, 'InService')
        reservation.action_complete()
        self.assertEqual(reservation.reservation_status, 'Completed')

        standard_on_time_closing_hour = 21.0
        closing = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': today,
            'checklist_cleanliness': True,
            'checklist_sterilization': True,
            'checklist_cash_register': True,
            'closing_time': standard_on_time_closing_hour,
            'opening_status': 'StoreOpen',
        })
        closing.action_close_store()
        self.assertEqual(closing.closing_status, 'ClosedOnTime')
