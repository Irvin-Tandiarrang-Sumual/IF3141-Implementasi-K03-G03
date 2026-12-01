from datetime import datetime

from odoo import http
from odoo.http import request

from .common import BaseApiController, DomainCriterion

class CatalogApiController(BaseApiController):

    @http.route(['/api/v1/branches', '/api/v1/catalog/branches'], type='http', auth='public', methods=['GET'], csrf=False)
    def get_branches(self, **kwargs):
        branches = request.env['brocode.branch'].sudo().search([('is_active', '=', True)])
        data = [{
            "id": branch.id,
            "code": branch.code,
            "name": branch.name,
            "address": branch.address,
            "phone_number": branch.phone_number,
            "seating_capacity": branch.seating_capacity,
            "operating_hours": branch.operating_hours,
        } for branch in branches]
        return self._success(data)

    @http.route(['/api/v1/services', '/api/v1/catalog/services'], type='http', auth='public', methods=['GET'], csrf=False)
    def get_services(self, **kwargs):
        services = request.env['brocode.service'].sudo().search([('is_active', '=', True)])
        data = [{
            "id": service.id,
            "name": service.name,
            "description": service.description or "",
            "duration_minutes": service.duration_minutes,
            "price": service.price,
        } for service in services]
        return self._success(data)

    @http.route(['/api/v1/barbers', '/api/v1/catalog/barbers'], type='http', auth='public', methods=['GET'], csrf=False)
    def get_barbers(self, branch_id=None, **kwargs):
        domain: list[DomainCriterion] = [('is_active', '=', True)]
        if branch_id:
            try:
                domain.append(('branch_id', '=', int(branch_id)))
            except ValueError:
                return self._error("Invalid branch ID format.")

        barbers = request.env['brocode.barber'].sudo().search(domain)
        data = [{
            "id": barber.id,
            "name": barber.name,
            "specialization": barber.specialization,
            "branch_id": barber.branch_id.id,
            "branch_name": barber.branch_id.name,
        } for barber in barbers]
        return self._success(data)

    @http.route(['/api/v1/slots', '/api/v1/catalog/slots'], type='http', auth='public', methods=['GET'], csrf=False)
    def get_available_slots(self, barber_id=None, date=None, **kwargs):
        if not barber_id or not date:
            return self._error("Both 'barber_id' and 'date' query parameters are required.")

        try:
            barber_id_int = int(barber_id)
            target_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            return self._error("Invalid 'barber_id' integer or 'date' format (YYYY-MM-DD required).")

        barber = request.env['brocode.barber'].sudo().browse(barber_id_int)
        if not barber.exists() or not barber.is_active:
            return self._error("Barber not found or inactive.", status=404)

        available_slots = barber.get_available_slots(target_date)
        return self._success(available_slots)
