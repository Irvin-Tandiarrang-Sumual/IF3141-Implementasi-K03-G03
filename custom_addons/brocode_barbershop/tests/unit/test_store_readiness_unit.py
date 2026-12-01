from datetime import date

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase


class TestStoreReadinessUnit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Readiness Unit',
            'code': 'BR-UNIT-05',
            'phone_number': '0812998877',
        })

    def test_fr13_opening_checklist_all_required(self):
        record = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': date.today(),
            'checklist_cleanliness': True,
            'checklist_sterilization': True,
            'checklist_cash_register': False,
        })

        with self.assertRaises(UserError):
            record.action_open_store()

    def test_fr13_closing_overtime_requires_notes(self):
        overtime_closing_hour = 22.0
        record = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': date.today(),
            'checklist_cleanliness': True,
            'checklist_sterilization': True,
            'checklist_cash_register': True,
            'closing_time': overtime_closing_hour,
            'overtime_notes': False,
        })

        with self.assertRaises(UserError):
            record.action_close_store()

    def test_fr13_sequence_aliases_and_successful_opening(self):
        record = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': date.today(),
            'checklist_cleanliness': True,
            'checklist_sterilization': True,
            'checklist_cash_register': True,
        })
        record.submitOpeningChecklist()
        self.assertEqual(record.opening_status, 'StoreOpen')

    def test_fr13_successful_closing_on_time(self):
        record = self.env['brocode.store.readiness'].create({
            'branch_id': self.branch.id,
            'record_date': date.today(),
            'checklist_cleanliness': True,
            'checklist_sterilization': True,
            'checklist_cash_register': True,
            'opening_status': 'StoreOpen',
            'closing_time': 21.0,
        })
        record.submitClosingChecklist()
        self.assertEqual(record.closing_status, 'ClosedOnTime')
