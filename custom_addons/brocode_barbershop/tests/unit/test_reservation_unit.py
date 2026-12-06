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

    def test_fr02_reschedule_status_timezone_and_slot_availability(self):
        from brocode_barbershop.models.reservation import utc_to_wib
        target_day = (datetime.now() + timedelta(days=3)).date()
        self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber_budi.id,
            'branch_id': self.branch.id,
            'schedule_date': target_day,
            'start_time': 10.0,
            'end_time': 18.0,
            'availability_status': 'available',
        })

        # Book 10:00 WIB via api_lock_slot -> stored as 03:00 UTC
        res = self.env['brocode.reservation'].api_lock_slot(
            customer_name='Dimas Prasetyo',
            phone_number='081234567890',
            barber_id=self.barber_budi.id,
            branch_id=self.branch.id,
            service_id=self.service_haircut.id,
            service_time_str=f'{target_day} 10:00:00',
        )
        res.action_confirm()
        self.assertEqual(res.service_time.hour, 3)
        self.assertEqual(utc_to_wib(res.service_time).hour, 10)

        # Reschedule to 15:00 WIB -> stored as 08:00 UTC and status becomes Rescheduled
        res.reschedule_by_customer(f'{target_day} 15:00:00')
        self.assertEqual(res.reservation_status, 'Rescheduled')
        self.assertEqual(res.service_time.hour, 8)
        self.assertEqual(utc_to_wib(res.service_time).hour, 15)

        # Available slots should now include 10:00 WIB (freed) and exclude 15:00 WIB (occupied by Rescheduled booking)
        slots = self.barber_budi.get_available_slots(target_day)
        slot_times = {s['time'] for s in slots}
        self.assertIn('10:00', slot_times)
        self.assertNotIn('14:30', slot_times)
        self.assertNotIn('15:15', slot_times)

        # Staff can start service directly from Rescheduled status
        res.action_start_service()
        self.assertEqual(res.reservation_status, 'InService')

    def test_fr01_new_identity_creates_distinct_customer_and_updates_name(self):
        target_day = (datetime.now() + timedelta(days=4)).date()
        res_1 = self.env['brocode.reservation'].api_lock_slot(
            customer_name='Customer Pertama',
            phone_number='085511112222',
            barber_id=self.barber_budi.id,
            branch_id=self.branch.id,
            service_id=self.service_haircut.id,
            service_time_str=f'{target_day} 10:00:00',
        )
        res_2 = self.env['brocode.reservation'].api_lock_slot(
            customer_name='Customer Kedua',
            phone_number='085533334444',
            barber_id=self.barber_budi.id,
            branch_id=self.branch.id,
            service_id=self.service_haircut.id,
            service_time_str=f'{target_day} 12:00:00',
        )
        self.assertNotEqual(res_1.customer_id.id, res_2.customer_id.id)
        self.assertEqual(res_1.customer_id.name, 'Customer Pertama')
        self.assertEqual(res_2.customer_id.name, 'Customer Kedua')
        self.assertEqual(res_2.customer_id.phone_number, '085533334444')

        # Existing phone with updated name should reflect the new name
        res_3 = self.env['brocode.reservation'].api_lock_slot(
            customer_name='Customer Kedua Updated',
            phone_number='085533334444',
            barber_id=self.barber_budi.id,
            branch_id=self.branch.id,
            service_id=self.service_haircut.id,
            service_time_str=f'{target_day} 14:00:00',
        )
        self.assertEqual(res_3.customer_id.id, res_2.customer_id.id)
        self.assertEqual(res_3.customer_id.name, 'Customer Kedua Updated')
