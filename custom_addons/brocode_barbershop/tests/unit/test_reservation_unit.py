from datetime import datetime, timedelta

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestReservationUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Unit Test Dipatiukur',
            'code': 'BR-UNIT-01',
            'address': 'Jl. Dipati Ukur No. 88, Bandung',
            'phone_number': '0811223344',
            'seating_capacity': 4,
            'min_barber_quota': 4,
            'operating_hours': '10:00 - 21:00 WIB',
        })
        self.user_budi = self.env['res.users'].create({
            'name': 'Budi Santoso Barber',
            'login': 'budi.unit@brocode.test',
            'email': 'budi.unit@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber_budi = self.env['brocode.barber'].create({
            'user_id': self.user_budi.id,
            'name': 'Budi Santoso',
            'specialization': 'classic',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        self.service_haircut = self.env['brocode.service'].create({
            'name': 'Gentlemen Haircut & Wash',
            'duration_minutes': 45,
            'price': 50000.0,
        })
        self.customer_dimas = self.env['brocode.customer'].create({
            'name': 'Dimas Prasetyo',
            'phone_number': '081234567890',
            'email': 'dimas.unit@example.test',
        })

    def test_fr01_collision_detection_rejects_duplicate_slot(self):
        future_slot = (datetime.now() + timedelta(days=2, hours=4)).replace(minute=0, second=0, microsecond=0)
        self.env['brocode.reservation'].create({
            'customer_id': self.customer_dimas.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_budi.id,
            'service_id': self.service_haircut.id,
            'service_time': future_slot,
            'reservation_status': 'Confirmed',
        })
        customer_eko = self.env['brocode.customer'].create({
            'name': 'Eko Nugroho',
            'phone_number': '081298765432',
        })

        with self.assertRaises(ValidationError):
            self.env['brocode.reservation'].create({
                'customer_id': customer_eko.id,
                'branch_id': self.branch.id,
                'barber_id': self.barber_budi.id,
                'service_id': self.service_haircut.id,
                'service_time': future_slot,
                'reservation_status': 'SelectingSlot',
            })

    def test_fr02_reschedule_limit_exceeded_rejected(self):
        slot_1 = (datetime.now() + timedelta(days=2, hours=2)).replace(minute=0, second=0, microsecond=0)
        slot_2 = (datetime.now() + timedelta(days=2, hours=4)).replace(minute=0, second=0, microsecond=0)
        slot_3 = (datetime.now() + timedelta(days=2, hours=6)).replace(minute=0, second=0, microsecond=0)

        reservation = self.env['brocode.reservation'].create({
            'customer_id': self.customer_dimas.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_budi.id,
            'service_id': self.service_haircut.id,
            'service_time': slot_1,
            'reservation_status': 'Confirmed',
        })
        reservation.reschedule_by_customer(slot_2.strftime('%Y-%m-%d %H:%M:%S'))
        self.assertEqual(reservation.reschedule_count, 1)

        with self.assertRaises(ValidationError):
            reservation.reschedule_by_customer(slot_3.strftime('%Y-%m-%d %H:%M:%S'))

    def test_fr04_customer_phone_format_validation(self):
        non_conforming_phone = '12345'
        with self.assertRaises(ValidationError):
            self.env['brocode.customer'].create({
                'name': 'Customer Invalid Phone',
                'phone_number': non_conforming_phone,
            })

    def test_fr01_booking_advance_hours_constraint(self):
        too_soon_slot = (datetime.now() + timedelta(minutes=30)).strftime('%Y-%m-%d %H:%M:%S')
        with self.assertRaises(ValidationError):
            self.env['brocode.reservation'].api_lock_slot(
                customer_name="Rafi Ahmad",
                phone_number="081234567811",
                barber_id=self.barber_budi.id,
                branch_id=self.branch.id,
                service_id=self.service_haircut.id,
                service_time_str=too_soon_slot,
            )

    def test_fr03_cancellation_releases_slot_for_rebooking(self):
        slot = (datetime.now() + timedelta(days=3, hours=2)).replace(minute=0, second=0, microsecond=0)
        res = self.env['brocode.reservation'].create({
            'customer_id': self.customer_dimas.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_budi.id,
            'service_id': self.service_haircut.id,
            'service_time': slot,
            'reservation_status': 'Confirmed',
        })
        res.cancel_by_customer(reason="Rescheduled via external calendar")
        self.assertEqual(res.reservation_status, 'Cancelled')

        customer_new = self.env['brocode.customer'].create({
            'name': 'Gita Permana',
            'phone_number': '081288776655',
        })
        new_res = self.env['brocode.reservation'].create({
            'customer_id': customer_new.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_budi.id,
            'service_id': self.service_haircut.id,
            'service_time': slot,
            'reservation_status': 'Confirmed',
        })
        self.assertEqual(new_res.reservation_status, 'Confirmed')

    def test_fr03_cancellation_too_close_to_service_rejected(self):
        too_close_slot = datetime.now() + timedelta(hours=1)
        res = self.env['brocode.reservation'].create({
            'customer_id': self.customer_dimas.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_budi.id,
            'service_id': self.service_haircut.id,
            'service_time': too_close_slot,
            'reservation_status': 'Confirmed',
        })
        with self.assertRaises(ValidationError):
            res.cancel_by_customer(reason="Membatalkan mendadak")

    def test_fr01_service_price_assignment_and_positive_validation(self):
        slot = (datetime.now() + timedelta(days=2, hours=5)).replace(minute=0, second=0, microsecond=0)
        res = self.env['brocode.reservation'].create({
            'customer_id': self.customer_dimas.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_budi.id,
            'service_id': self.service_haircut.id,
            'service_time': slot,
            'reservation_status': 'Confirmed',
        })
        res._compute_total_price()
        self.assertEqual(res.total_price, 50000.0)
        with self.assertRaises(ValidationError):
            res.write({'total_price': -1000.0})
