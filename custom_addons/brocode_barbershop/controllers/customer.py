import re

from odoo import http
from odoo.exceptions import ValidationError, UserError
from odoo.http import request

from .common import BaseApiController

class CustomerApiController(BaseApiController):

    @http.route('/api/v1/customers/profile', type='http', auth='public', methods=['GET'], csrf=False)
    def get_customer_profile(self, phone_number=None, **kwargs):
        if not phone_number:
            return self._error("Query parameter 'phone_number' is required.")

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        customer = request.env['brocode.customer'].sudo().search([('phone_number', '=', cleaned_phone)], limit=1)
        if not customer:
            return self._error("Customer profile not found.", status=404)

        return self._success({
            "name": customer.name,
            "phone_number": customer.phone_number,
            "email": customer.email or "",
            "preferred_barber_id": customer.preferred_barber_id.id if customer.preferred_barber_id else None,
            "preferred_barber_name": customer.preferred_barber_id.name if customer.preferred_barber_id else "",
            "style_preferences": customer.style_preferences or "",
            "total_visits": customer.total_visits,
            "registered_at": customer.registered_at.strftime('%Y-%m-%d %H:%M:%S'),
        })

    @http.route('/api/v1/customers/preferences', type='http', auth='public', methods=['POST'], csrf=False)
    def update_customer_preferences(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        phone_number = body.get('phone_number', '').strip()
        style_preferences = body.get('style_preferences', '').strip()
        preferred_barber_id = body.get('preferred_barber_id')

        if not phone_number or not style_preferences:
            return self._error("Both 'phone_number' and 'style_preferences' are required.")

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        customer = request.env['brocode.customer'].sudo().search([('phone_number', '=', cleaned_phone)], limit=1)
        if not customer:
            return self._error("Customer profile not found.", status=404)

        try:
            customer.update_preferences(
                style_preferences=style_preferences,
                preferred_barber_id=preferred_barber_id,
            )
        except (ValidationError, UserError) as exc:
            return self._error(str(exc))

        return self._success({
            "name": customer.name,
            "phone_number": customer.phone_number,
            "preferred_barber_id": customer.preferred_barber_id.id if customer.preferred_barber_id else None,
            "preferred_barber_name": customer.preferred_barber_id.name if customer.preferred_barber_id else "",
            "style_preferences": customer.style_preferences or "",
        }, message="Customer style preferences updated successfully.")
