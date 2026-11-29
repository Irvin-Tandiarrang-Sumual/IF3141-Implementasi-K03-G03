from datetime import date, timedelta

from odoo.exceptions import ValidationError, UserError
from odoo.tests.common import TransactionCase


class TestMeetingActionItemsIntegration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Integrasi Rapat',
            'code': 'BR-INT-03',
            'phone_number': '0812995566',
        })
        self.user_pic = self.env['res.users'].create({
            'name': 'Hendra Head Cashier',
            'login': 'hendra.int@brocode.test',
            'role': 'head_cashier',
            'branch_id': self.branch.id,
        })

    def test_fr14_and_fr15_meeting_action_items_lifecycle(self):
        meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Rapat Evaluasi Operasional Bulanan Cabang',
            'meeting_date': date.today(),
            'notes': 'Pembahasan target kepuasan pelanggan dan peremajaan kursi kapster.',
        })

        action_item = self.env['brocode.action.item'].create({
            'meeting_id': meeting.id,
            'task_description': 'Peremajaan 2 unit kursi kapster hidrolik',
            'assigned_to': self.user_pic.id,
            'deadline': date.today() + timedelta(days=14),
            'status': 'Assigned',
        })

        meeting.action_complete()
        self.assertEqual(meeting.status, 'completed')

        action_item.action_start()
        self.assertEqual(action_item.status, 'InProgress')

        action_item.write({'completion_notes': 'Selesai diremajakan dan diperbaiki hidroliknya'})
        action_item.action_submit_review()
        self.assertEqual(action_item.status, 'UnderReview')

        action_item.action_close()
        self.assertEqual(action_item.status, 'Done')

    def test_fr15_action_item_deadline_cannot_precede_meeting_date(self):
        meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Rapat Evaluasi SOP Baru',
            'meeting_date': date.today(),
            'notes': 'SOP higienitas dan servis.',
        })

        past_deadline_preceding_meeting = date.today() - timedelta(days=2)
        with self.assertRaises(ValidationError):
            self.env['brocode.action.item'].create({
                'meeting_id': meeting.id,
                'task_description': 'Implementasi SOP Baru',
                'assigned_to': self.user_pic.id,
                'deadline': past_deadline_preceding_meeting,
            })

    def test_fr14_finalized_meeting_minutes_immutable(self):
        meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Rapat Evaluasi Triwulan Final',
            'meeting_date': date.today(),
            'notes': 'Keputusan final investasi gerai baru.',
        })
        meeting.action_complete()
        self.assertEqual(meeting.status, 'completed')

        with self.assertRaises(UserError):
            meeting.write({'notes': 'Percobaan modifikasi risalah rapat final'})

        with self.assertRaises(UserError):
            meeting.unlink()

    def test_fr15_action_item_overdue_detection(self):
        meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Rapat Kerja Rutin Mingguan',
            'meeting_date': date.today() - timedelta(days=10),
            'notes': 'Penetapan target operasional.',
        })
        overdue_task = self.env['brocode.action.item'].create({
            'meeting_id': meeting.id,
            'task_description': 'Laporan inventarisasi silet cabang',
            'assigned_to': self.user_pic.id,
            'deadline': date.today() - timedelta(days=1),
            'status': 'InProgress',
        })
        overdue_task.check_overdue_status()
        self.assertEqual(overdue_task.status, 'Overdue')
