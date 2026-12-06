from datetime import datetime, timedelta

from odoo.tests.common import TransactionCase


class TestBarberAbsenceAndRescheduleE2E(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang E2E Absence Workflow',
            'code': 'BR-E2E-ABS-01',
            'phone_number': '0812998833',
        })
        self.user_barber_a = self.env['res.users'].create({
            'name': 'Barber A E2E',
            'login': 'barber.a.e2e@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber_a = self.env['brocode.barber'].create({
            'user_id': self.user_barber_a.id,
            'name': 'Barber A',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        self.user_barber_b = self.env['res.users'].create({
            'name': 'Barber B E2E',
            'login': 'barber.b.e2e@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber_b = self.env['brocode.barber'].create({
            'user_id': self.user_barber_b.id,
            'name': 'Barber B',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        self.service = self.env['brocode.service'].create({
            'name': 'Executive Haircut & Wash',
            'price': 65000.0,
        })
        self.customer = self.env['brocode.customer'].create({
            'name': 'Customer Emergency Reschedule',
            'phone_number': '081299887766',
        })

    def test_barber_absence_emergency_reschedule_full_lifecycle_e2e(self):
        tomorrow = datetime.now() + timedelta(days=1)
        slot_time = tomorrow.replace(hour=7, minute=0, second=0, microsecond=0)  # 14:00 WIB in UTC

        sched_a = self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber_a.id,
            'branch_id': self.branch.id,
            'schedule_date': slot_time.date(),
            'start_time': 10.0,
            'end_time': 18.0,
            'availability_status': 'available',
        })
        self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber_b.id,
            'branch_id': self.branch.id,
            'schedule_date': slot_time.date(),
            'start_time': 10.0,
            'end_time': 18.0,
            'availability_status': 'available',
        })

        reservation = self.env['brocode.reservation'].create({
            'customer_id': self.customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_a.id,
            'service_id': self.service.id,
            'service_time': slot_time,
            'total_price': 65000.0,
            'reservation_status': 'Confirmed',
        })
        self.assertEqual(reservation.reservation_status, 'Confirmed')
        self.assertFalse(reservation.is_impacted)

        sched_a.write({
            'availability_status': 'on_leave',
            'absence_reason': 'Emergency health checkup',
        })

        reservation.invalidate_recordset(['is_impacted'])
        self.assertTrue(reservation.is_impacted)

        reservation.write({
            'barber_id': self.barber_b.id,
            'is_impacted': False,
            'impact_reason': False,
        })
        self.assertEqual(reservation.barber_id.id, self.barber_b.id)
        self.assertFalse(reservation.is_impacted)

        reservation.action_start_service()
        self.assertEqual(reservation.reservation_status, 'InService')
        reservation.action_complete()
        self.assertEqual(reservation.reservation_status, 'Completed')

        self.customer._compute_total_visits()
        self.assertEqual(self.customer.total_visits, 1)
