from datetime import datetime, timedelta

from odoo.tests.common import TransactionCase


class TestCustomerVisitHistoryIntegration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.branch = self.env['brocode.branch'].create({
            'name': 'Cabang Customer History Integrasi',
            'code': 'BR-INT-05',
            'phone_number': '0812999900',
        })
        self.user_barber = self.env['res.users'].create({
            'name': 'Yoga Master Barber',
            'login': 'yoga.int@brocode.test',
            'role': 'barber',
            'branch_id': self.branch.id,
        })
        self.barber_yoga = self.env['brocode.barber'].create({
            'user_id': self.user_barber.id,
            'name': 'Yoga Pratama',
            'specialization': 'modern',
            'branch_id': self.branch.id,
            'is_active': True,
        })
        self.service = self.env['brocode.service'].create({
            'name': 'Fade Haircut & Pomade Styling',
            'price': 65000.0,
        })
        self.customer = self.env['brocode.customer'].create({
            'name': 'Dimas Aditya',
            'phone_number': '081234567888',
        })

    def test_fr04_customer_preferences_and_visit_accumulation(self):
        customer = self.customer
        customer.update_preferences(
            style_preferences="High skin fade on sides, pompadour top",
            preferred_barber_id=self.barber_yoga.id
        )

        res = self.env['brocode.reservation'].create({
            'customer_id': customer.id,
            'branch_id': self.branch.id,
            'barber_id': self.barber_yoga.id,
            'service_id': self.service.id,
            'service_time': datetime.now() - timedelta(days=1),
            'reservation_status': 'Confirmed',
        })
        res.action_start_service()
        res.action_complete()
        customer._compute_total_visits()

        self.assertEqual(customer.preferred_barber_id.id, self.barber_yoga.id)
        self.assertIn("High skin fade", customer.style_preferences)
        self.assertGreaterEqual(customer.total_visits, 1)
