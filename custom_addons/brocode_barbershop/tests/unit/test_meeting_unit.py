from datetime import date, timedelta

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestMeetingUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Meeting Unit Test',
            'code': 'BR-UNIT-08',
            'phone_number': '0812993344',
        })
        self.user_pic = self.env['res.users'].create({
            'name': 'Branch Manager PIC',
            'login': 'pic.meeting@brocode.test',
            'role': 'head_cashier',
            'branch_id': self.branch.id,
        })
        self.meeting = self.env['brocode.meeting.agenda'].create({
            'title': 'Rapat Evaluasi Bulanan Unit Test',
            'meeting_date': date.today(),
            'attendees': 'GM, Owner, Branch Manager',
            'summary': 'Evaluasi utilisasi dan strategi peningkatan kunjungan cabang',
            'status': 'scheduled',
        })

    def test_fr14_meeting_creation_and_completion_immutability(self):
        self.assertEqual(self.meeting.status, 'scheduled')
        self.meeting.close_meeting()
        self.assertEqual(self.meeting.status, 'completed')

        with self.assertRaises(UserError):
            self.meeting.write({'summary': 'Updated summary after meeting finalized'})

        with self.assertRaises(UserError):
            self.meeting.unlink()

    def test_fr15_action_item_deadline_validation(self):
        past_deadline = date.today() - timedelta(days=2)
        with self.assertRaises(ValidationError):
            self.env['brocode.action.item'].create({
                'meeting_id': self.meeting.id,
                'task_description': 'Perbaikan AC area tunggu',
                'assigned_to': self.user_pic.id,
                'deadline': past_deadline,
            })

    def test_fr15_action_item_lifecycle_transitions(self):
        action_item = self.env['brocode.action.item'].create({
            'meeting_id': self.meeting.id,
            'task_description': 'Pengadaan clipper cadangan',
            'assigned_to': self.user_pic.id,
            'deadline': date.today() + timedelta(days=7),
        })
        self.assertEqual(action_item.status, 'Assigned')

        action_item.action_start_progress()
        self.assertEqual(action_item.status, 'InProgress')

        with self.assertRaises(UserError):
            action_item.action_submit_review()

        action_item.submit_task_result(notes="Vendor telah dipilih dan siap PO")
        self.assertEqual(action_item.status, 'UnderReview')

        action_item.evaluate_task(is_approved=True)
        self.assertEqual(action_item.status, 'Done')

    def test_fr14_and_fr15_sequence_aliases(self):
        self.meeting.recordMinutes("Keputusan final alokasi anggaran promosi")
        self.assertEqual(self.meeting.summary, "Keputusan final alokasi anggaran promosi")
        self.meeting.closeMeeting()
        self.assertEqual(self.meeting.status, 'completed')

        action_item = self.env['brocode.action.item'].create({
            'meeting_id': self.meeting.id,
            'task_description': 'Sosialisasi SOP baru ke seluruh kapster',
            'assigned_to': self.user_pic.id,
            'deadline': date.today() + timedelta(days=5),
        })
        action_item.submitTaskResult(notes="SOP selesai disosialisasikan")
        self.assertEqual(action_item.status, 'UnderReview')
        action_item.evaluateTask(is_approved=True)
        self.assertEqual(action_item.status, 'Done')
