from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestStaffingUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch_dago = self.env['brocode.branch'].create({
            'name': 'Cabang Dago Pakar Unit',
            'code': 'BR-UNIT-02',
            'address': 'Jl. Dago Pakar No. 12',
            'phone_number': '0812345678',
            'seating_capacity': 5,
            'min_barber_quota': 4,
            'operating_hours': '10:00 - 21:00 WIB',
        })
        self.user_arif = self.env['res.users'].create({
            'name': 'Arif Hidayat Barber',
            'login': 'arif.unit@brocode.test',
            'email': 'arif.unit@brocode.test',
            'role': 'barber',
            'branch_id': self.branch_dago.id,
        })
        self.barber_arif = self.env['brocode.barber'].create({
            'user_id': self.user_arif.id,
            'name': 'Arif Hidayat',
            'specialization': 'modern',
            'branch_id': self.branch_dago.id,
            'is_active': True,
        })

    def test_fr05_shift_overlap_rejection(self):
        shift_date = date.today()
        self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber_arif.id,
            'branch_id': self.branch_dago.id,
            'schedule_date': shift_date,
            'start_time': 10.0,
            'end_time': 16.0,
            'availability_status': 'available',
        })

        with self.assertRaises(ValidationError):
            self.env['brocode.barber.schedule'].create({
                'barber_id': self.barber_arif.id,
                'branch_id': self.branch_dago.id,
                'schedule_date': shift_date,
                'start_time': 14.0,
                'end_time': 20.0,
                'availability_status': 'available',
            })

    def test_fr05_shift_hours_validation(self):
        invalid_earlier_end_time = 10.0
        with self.assertRaises(ValidationError):
            self.env['brocode.barber.schedule'].create({
                'barber_id': self.barber_arif.id,
                'branch_id': self.branch_dago.id,
                'schedule_date': date.today(),
                'start_time': 17.0,
                'end_time': invalid_earlier_end_time,
            })

    def test_fr07_minimum_staffing_quota_early_warning(self):
        branch = self.branch_dago
        self.assertEqual(branch.min_barber_quota, 4)

        alerts = branch.action_check_daily_staffing_quota(check_date=date.today())
        self.assertTrue(len(alerts) > 0)

    def test_fr05_cross_branch_scheduling_collision(self):
        branch_jatinangor = self.env['brocode.branch'].create({
            'name': 'Cabang Jatinangor Unit Test',
            'code': 'BR-UNIT-07',
            'phone_number': '0812556677',
        })
        shift_date = date.today()
        self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber_arif.id,
            'branch_id': self.branch_dago.id,
            'schedule_date': shift_date,
            'start_time': 10.0,
            'end_time': 16.0,
            'availability_status': 'available',
        })

        with self.assertRaises(ValidationError):
            self.env['brocode.barber.schedule'].create({
                'barber_id': self.barber_arif.id,
                'branch_id': branch_jatinangor.id,
                'schedule_date': shift_date,
                'start_time': 12.0,
                'end_time': 18.0,
                'availability_status': 'available',
            })

    def test_fr06_barber_leave_request_status_update(self):
        schedule = self.env['brocode.barber.schedule'].create({
            'barber_id': self.barber_arif.id,
            'branch_id': self.branch_dago.id,
            'schedule_date': date.today(),
            'start_time': 10.0,
            'end_time': 16.0,
            'availability_status': 'available',
        })
        schedule.write({
            'availability_status': 'on_leave',
            'absence_reason': 'Sakit demam',
        })
        self.assertEqual(schedule.availability_status, 'on_leave')
        self.assertEqual(schedule.absence_reason, 'Sakit demam')
