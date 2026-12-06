import re

from odoo import http
from odoo.exceptions import ValidationError, UserError
from odoo.http import request

from .common import BaseApiController, PHONE_REGEX
from ..models.reservation import utc_to_wib

class ReservationApiController(BaseApiController):

    @http.route('/api/v1/reservations/lock', type='http', auth='public', methods=['POST'], csrf=False)
    def lock_slot(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        customer_name = body.get('customer_name', '').strip()
        phone_number = body.get('phone_number', '').strip()
        barber_id = body.get('barber_id')
        branch_id = body.get('branch_id')
        service_id = body.get('service_id')
        service_time_str = body.get('service_time')

        if not all([customer_name, phone_number, barber_id, branch_id, service_id, service_time_str]):
            return self._error("Missing required reservation parameters.")

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        if not PHONE_REGEX.match(cleaned_phone):
            return self._error("Invalid WhatsApp number format (must start with 08 or 628 with 10-14 digits).")

        try:
            reservation = request.env['brocode.reservation'].sudo().api_lock_slot(
                customer_name=customer_name,
                phone_number=cleaned_phone,
                barber_id=barber_id,
                branch_id=branch_id,
                service_id=service_id,
                service_time_str=service_time_str,
            )
        except (ValidationError, UserError) as exc:
            return self._error(str(exc))

        lock_minutes = request.env['brocode.system.config'].sudo().get_config()['slot_lock_duration_minutes']
        return self._success({
            "reservation_id": reservation.id,
            "booking_code": reservation.name,
            "status": reservation.reservation_status,
            "customer_name": reservation.customer_id.name,
            "phone_number": reservation.customer_id.phone_number,
            "barber_name": reservation.barber_id.name,
            "service_name": reservation.service_id.name,
            "service_time": service_time_str,
            "total_price": reservation.total_price,
            "lock_expires_in_minutes": lock_minutes,
        }, message=f"Slot successfully locked for {lock_minutes} minutes.")

    @http.route('/api/v1/reservations/confirm', type='http', auth='public', methods=['POST'], csrf=False)
    def confirm_booking(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        booking_code = body.get('booking_code', '').strip()
        phone_number = body.get('phone_number', '').strip()

        if not booking_code or not phone_number:
            return self._error("Both 'booking_code' and 'phone_number' are required.")

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        reservation = request.env['brocode.reservation'].sudo().search([
            ('name', '=', booking_code),
            ('customer_id.phone_number', '=', cleaned_phone),
        ], limit=1)

        if not reservation:
            return self._error("Reservation record not found.", status=404)

        try:
            reservation.action_confirm()
        except UserError as exc:
            return self._error(str(exc))

        return self._success({
            "booking_code": reservation.name,
            "status": reservation.reservation_status,
            "customer_name": reservation.customer_id.name,
            "phone_number": reservation.customer_id.phone_number,
            "barber_name": reservation.barber_id.name,
            "branch_name": reservation.branch_id.name,
            "service_name": reservation.service_id.name,
            "service_time": utc_to_wib(reservation.service_time).strftime('%Y-%m-%d %H:%M:%S') if reservation.service_time else "",
            "total_price": reservation.total_price,
        }, message="Booking confirmed successfully.")

    @http.route('/api/v1/reservations/search', type='http', auth='public', methods=['GET'], csrf=False)
    def search_reservation(self, booking_code=None, phone_number=None, **kwargs):
        if not booking_code or not phone_number:
            return self._error("Both 'booking_code' and 'phone_number' query parameters are required.")

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        reservation = request.env['brocode.reservation'].sudo().search([
            ('name', '=', booking_code.strip()),
            ('customer_id.phone_number', '=', cleaned_phone),
        ], limit=1)

        if not reservation:
            return self._error("No matching reservation found for the given credentials.", status=404)

        return self._success({
            "reservation_id": reservation.id,
            "booking_code": reservation.name,
            "status": reservation.reservation_status,
            "customer_name": reservation.customer_id.name,
            "phone_number": reservation.customer_id.phone_number,
            "branch_id": reservation.branch_id.id,
            "branch_name": reservation.branch_id.name,
            "barber_id": reservation.barber_id.id,
            "barber_name": reservation.barber_id.name,
            "service_id": reservation.service_id.id,
            "service_name": reservation.service_id.name,
            "service_time": utc_to_wib(reservation.service_time).strftime('%Y-%m-%d %H:%M:%S') if reservation.service_time else "",
            "total_price": reservation.total_price,
            "reschedule_count": reservation.reschedule_count,
        })

    @http.route('/api/v1/reservations/reschedule', type='http', auth='public', methods=['POST'], csrf=False)
    def reschedule_reservation(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        booking_code = body.get('booking_code', '').strip()
        phone_number = body.get('phone_number', '').strip()
        new_time_str = body.get('new_service_time', '').strip()

        if not booking_code or not phone_number or not new_time_str:
            return self._error("Parameters 'booking_code', 'phone_number', and 'new_service_time' are required.")

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        reservation = request.env['brocode.reservation'].sudo().search([
            ('name', '=', booking_code),
            ('customer_id.phone_number', '=', cleaned_phone),
        ], limit=1)

        if not reservation:
            return self._error("Reservation record not found.", status=404)

        try:
            reservation.reschedule_by_customer(new_time_str)
        except (ValidationError, UserError) as exc:
            return self._error(str(exc))

        return self._success({
            "booking_code": reservation.name,
            "new_service_time": utc_to_wib(reservation.service_time).strftime('%Y-%m-%d %H:%M:%S') if reservation.service_time else new_time_str,
            "status": reservation.reservation_status,
        }, message="Reservation successfully rescheduled.")

    @http.route('/api/v1/reservations/cancel', type='http', auth='public', methods=['POST'], csrf=False)
    def cancel_reservation(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        booking_code = body.get('booking_code', '').strip()
        phone_number = body.get('phone_number', '').strip()
        reason = (body.get('cancellation_reason') or body.get('reason') or '').strip()

        if not booking_code or not phone_number:
            return self._error("Both 'booking_code' and 'phone_number' are required.")
        if not reason:
            return self._error("Cancellation reason is required (FR-03).")

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        reservation = request.env['brocode.reservation'].sudo().search([
            ('name', '=', booking_code),
            ('customer_id.phone_number', '=', cleaned_phone),
        ], limit=1)

        if not reservation:
            return self._error("Reservation record not found.", status=404)

        try:
            reservation.cancel_by_customer(reason)
        except (ValidationError, UserError) as exc:
            return self._error(str(exc))

        return self._success({
            "booking_code": reservation.name,
            "status": reservation.reservation_status,
        }, message="Reservation cancelled successfully. Slot has been freed.")
