from datetime import date

from odoo.tests.common import TransactionCase


class TestUnderstaffedAlertBookingIntegration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Staffing Integration',
            'code': 'BR-INT-01',
            'min_barber_quota': 4,
            'phone_number': '0812995511',
        })
        self.barbers = []
        for i in range(4):
            user = self.env['res.users'].create({
                'name': f'Barber Integration {i+1}',
                'login': f'barber.int.{i+1}@brocode.test',
                'role': 'barber',
                'branch_id': self.branch.id,
            })
            barber = self.env['brocode.barber'].create({
                'user_id': user.id,
                'name': f'Barber Staff {i+1}',
                'branch_id': self.branch.id,
                'is_active': True,
            })
            self.barbers.append(barber)

    def test_fr07_understaffed_alert_triggered_when_barbers_on_leave(self):
        eval_date = date.today()
        schedules = []
        for barber in self.barbers:
            sched = self.env['brocode.barber.schedule'].create({
                'barber_id': barber.id,
                'branch_id': self.branch.id,
                'schedule_date': eval_date,
                'start_time': 10.0,
                'end_time': 16.0,
                'availability_status': 'available',
            })
            schedules.append(sched)

        quota_status_full = self.branch.check_min_barber_quota(eval_date=eval_date)
        self.assertFalse(quota_status_full.get('is_understaffed'))
        self.assertEqual(quota_status_full.get('active_barbers_count'), 4)

        schedules[0].write({'availability_status': 'on_leave', 'absence_reason': 'Cuti tahunan'})
        schedules[1].write({'availability_status': 'on_leave', 'absence_reason': 'Sakit'})

        quota_status_under = self.branch.check_min_barber_quota(eval_date=eval_date)
        self.assertTrue(quota_status_under.get('is_understaffed'))
        self.assertEqual(quota_status_under.get('active_barbers_count'), 2)
        self.assertIn('Understaffed', quota_status_under.get('alert_message'))
