from datetime import datetime, timedelta

from odoo.tests.common import TransactionCase


class TestBookingLifecycleE2E(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang E2E Dago Pakar',
            'code': 'BR-E2E-01',
            'phone_number': '0812990011',
        })
        self.user_barber = self.env['res.users'].create({
            'name': 'Rian Master Barber',
            'login': 'rian.e2e@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber_rian = self.env['brocode.barber'].create({
            'user_id': self.user_barber.id,
            'name': 'Rian Barber',
            'specialization': 'all_round',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        self.service = self.env['brocode.service'].create({
            'name': 'Gentlemen Signature Grooming',
            'price': 100000.0,
        })
        self.customer_1 = self.env['brocode.customer'].create({
            'name': 'Bambang E2E',
            'phone_number': '081211112222',
        })
        self.customer_2 = self.env['brocode.customer'].create({
            'name': 'Cecep E2E',
            'phone_number': '081233334444',
        })

    def test_customer_booking_full_lifecycle_e2e(self):
        slot_1 = (datetime.now() + timedelta(days=2, hours=3)).replace(minute=0, second=0, microsecond=0)
        slot_2 = (datetime.now() + timedelta(days=2, hours=6)).replace(minute=0, second=0, microsecond=0)

        reservation_1 = self.env['brocode.reservation'].create({
            'customer_id': self.customer_1.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_rian.id,
            'service_id': self.service.id,
            'service_time': slot_1,
            'total_price': 100000.0,
            'reservation_status': 'SelectingSlot',
        })
        reservation_1.action_lock_slot()
        self.assertEqual(reservation_1.reservation_status, 'Locked')

        reservation_1.action_confirm()
        self.assertEqual(reservation_1.reservation_status, 'Confirmed')
        self.assertEqual(reservation_1.total_price, 100000.0)

        reservation_1.reschedule_by_customer(slot_2.strftime('%Y-%m-%d %H:%M:%S'))
        self.assertEqual(reservation_1.service_time, slot_2 - timedelta(hours=7))
        self.assertEqual(reservation_1.reschedule_count, 1)
        self.assertEqual(reservation_1.reservation_status, 'Rescheduled')

        reservation_2 = self.env['brocode.reservation'].create({
            'customer_id': self.customer_2.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_rian.id,
            'service_id': self.service.id,
            'service_time': slot_1,
            'total_price': 100000.0,
            'reservation_status': 'Confirmed',
        })
        self.assertEqual(reservation_2.reservation_status, 'Confirmed')

        reservation_1.cancel_by_customer(reason="Tiba-tiba harus keluar kota")
        self.assertEqual(reservation_1.reservation_status, 'Cancelled')
        self.assertEqual(reservation_1.cancellation_reason, "Tiba-tiba harus keluar kota")
