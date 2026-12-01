from datetime import datetime

from odoo import http
from odoo.exceptions import ValidationError, UserError
from odoo.http import request

from .common import BaseApiController

class StoreReadinessApiController(BaseApiController):

    @http.route('/api/v1/store/opening', type='http', auth='public', methods=['POST'], csrf=False)
    def submit_opening_checklist(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        branch_id = body.get('branch_id')
        cleanliness = body.get('checklist_cleanliness', False)
        sterilization = body.get('checklist_sterilization', False)
        cash_register = body.get('checklist_cash_register', False)

        if not branch_id:
            return self._error("Parameter 'branch_id' is required.")

        user, auth_error = self._authenticate_staff(
            allowed_roles=['head_cashier', 'barber', 'office_boy', 'general_manager', 'owner'],
            target_branch_id=branch_id
        )
        if auth_error:
            return auth_error

        try:
            record = request.env['brocode.store.readiness'].sudo().record_opening(
                branch_id=branch_id,
                staff_user_id=user.id,
                cleanliness=cleanliness,
                sterilization=sterilization,
                cash_register=cash_register,
            )
        except (ValidationError, UserError) as exc:
            return self._error(str(exc))

        return self._success({
            "record_id": record.id,
            "branch_id": record.branch_id.id,
            "branch_name": record.branch_id.name,
            "date": str(record.record_date),
            "opening_time": f"{int(record.opening_time):02d}:{int((record.opening_time % 1) * 60):02d}",
            "opening_status": record.opening_status,
        }, message="Store opening readiness checklist confirmed and store is now open.")

    @http.route('/api/v1/store/closing', type='http', auth='public', methods=['POST'], csrf=False)
    def submit_closing_checklist(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        branch_id = body.get('branch_id')
        overtime_notes = body.get('overtime_notes', '').strip()

        if not branch_id:
            return self._error("Parameter 'branch_id' is required.")

        user, auth_error = self._authenticate_staff(
            allowed_roles=['head_cashier', 'barber', 'office_boy', 'general_manager', 'owner'],
            target_branch_id=branch_id
        )
        if auth_error:
            return auth_error

        try:
            record = request.env['brocode.store.readiness'].sudo().record_closing(
                branch_id=branch_id,
                staff_user_id=user.id,
                overtime_notes=overtime_notes,
            )
        except (ValidationError, UserError) as exc:
            return self._error(str(exc))

        return self._success({
            "record_id": record.id,
            "branch_id": record.branch_id.id,
            "branch_name": record.branch_id.name,
            "date": str(record.record_date),
            "closing_time": f"{int(record.closing_time):02d}:{int((record.closing_time % 1) * 60):02d}",
            "closing_status": record.closing_status,
            "overtime_notes": record.overtime_notes or "",
        }, message="Store closing checklist validated successfully.")

    @http.route('/api/v1/store/status', type='http', auth='public', methods=['GET'], csrf=False)
    def get_store_status(self, branch_id=None, **kwargs):
        if not branch_id:
            return self._error("Query parameter 'branch_id' is required.")

        try:
            branch_id_int = int(branch_id)
        except ValueError:
            return self._error("Invalid 'branch_id' format.")

        branch = request.env['brocode.branch'].sudo().browse(branch_id_int)
        if not branch.exists():
            return self._error("Branch not found.", status=404)

        today = datetime.now().date()
        record = request.env['brocode.store.readiness'].sudo().search([
            ('branch_id', '=', branch.id),
            ('record_date', '=', today),
        ], limit=1)

        if not record:
            return self._success({
                "branch_id": branch.id,
                "branch_name": branch.name,
                "date": str(today),
                "opening_status": "NotStarted",
                "closing_status": "NotStarted",
            }, message="No readiness inspection logged for today yet.")

        return self._success({
            "branch_id": branch.id,
            "branch_name": branch.name,
            "date": str(record.record_date),
            "opening_time": f"{int(record.opening_time):02d}:{int((record.opening_time % 1) * 60):02d}",
            "opening_status": record.opening_status,
            "closing_time": f"{int(record.closing_time):02d}:{int((record.closing_time % 1) * 60):02d}" if record.closing_time else "",
            "closing_status": record.closing_status,
            "checklist_cleanliness": record.checklist_cleanliness,
            "checklist_sterilization": record.checklist_sterilization,
            "checklist_cash_register": record.checklist_cash_register,
        })
