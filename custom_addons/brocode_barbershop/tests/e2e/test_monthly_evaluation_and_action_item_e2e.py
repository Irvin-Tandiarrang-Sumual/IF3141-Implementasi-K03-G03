from datetime import date, timedelta

from odoo.tests.common import TransactionCase


class TestMonthlyEvaluationAndActionItemE2E(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang E2E Evaluation Ops',
            'code': 'BR-E2E-EVL-01',
            'phone_number': '0812998822',
        })
        self.user_gm = self.env['res.users'].create({
            'name': 'General Manager E2E',
            'login': 'gm.e2e.evl@brocode.test',
            'role': 'general_manager',
        })
        self.user_manager = self.env['res.users'].create({
            'name': 'Manager Cabang E2E',
            'login': 'mgr.e2e.evl@brocode.test',
            'role': 'head_cashier',
            'branch_id': self.branch.id,
        })

    def test_monthly_evaluation_and_action_item_full_lifecycle_e2e(self):
        meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Rapat Evaluasi Kinerja Bulanan Cabang Dipatiukur',
            'meeting_date': date.today(),
            'attendees': 'General Manager, Branch Manager, Finance',
            'summary': 'Tinjauan performa cabang bulan berjalan',
            'status': 'scheduled',
        })

        action_item = self.env['brocode.action.item'].create({
            'meeting_id': meeting.id,
            'task_description': 'Peremajaan set kursi cukur hidrolik nomor 3',
            'assigned_to': self.user_manager.id,
            'deadline': date.today() + timedelta(days=14),
        })
        self.assertEqual(action_item.status, 'Assigned')

        meeting.record_minutes("Disepakati anggaran perbaikan kursi hidrolik disetujui sebesar Rp 500.000")
        meeting.close_meeting()
        self.assertEqual(meeting.status, 'completed')

        action_item.action_start_progress()
        self.assertEqual(action_item.status, 'InProgress')

        action_item.submit_task_result(notes="Kursi hidrolik nomor 3 telah selesai diservis dan berfungsi normal")
        self.assertEqual(action_item.status, 'UnderReview')

        action_item.evaluate_task(is_approved=True)
        self.assertEqual(action_item.status, 'Done')
