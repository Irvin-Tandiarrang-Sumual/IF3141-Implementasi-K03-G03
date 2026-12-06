from datetime import date, datetime, timedelta

from odoo.tests.common import TransactionCase


class TestBarberScheduleReservationIntegration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Integrasi Jatinangor',
            'code': 'BR-INT-01',
            'phone_number': '0812991122',
        })
        self.user_andi = self.env['res.users'].create({
            'name': 'Andi Kapster User',
            'login': 'andi.int@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber_andi = self.env['brocode.barber'].create({
            'user_id': self.user_andi.id,
            'name': 'Andi Wijaya',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        self.service = self.env['brocode.service'].create({
            'name': 'Executive Cut & Beard',
            'price': 75000.0,
        })
        self.customer = self.env['brocode.customer'].create({
            'name': 'Rian Pratama',
            'phone_number': '081345678901',
        })

    def test_fr06_barber_absence_flags_impacted_reservations(self):
        shift_date = date.today() + timedelta(days=2)
        target_slot_at_two_pm = datetime.combine(shift_date, datetime.min.time()) + timedelta(hours=7)  # 14:00 WIB in UTC

        shift = self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber_andi.id,
            'branch_id': self.branch.id,
            'schedule_date': shift_date,
            'start_time': 10.0,
            'end_time': 18.0,
            'availability_status': 'available',
        })

        reservation = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_andi.id,
            'service_id': self.service.id,
            'service_time': target_slot_at_two_pm,
            'reservation_status': 'Confirmed',
        })
        self.assertFalse(reservation.is_impacted)

        shift.write({
            'availability_status': 'on_leave',
            'absence_reason': 'Emergency sick leave',
        })

        reservation.invalidate_recordset(['is_impacted', 'impact_reason'])
        self.assertTrue(reservation.is_impacted)
        self.assertIn("Emergency sick leave", reservation.impact_reason)
