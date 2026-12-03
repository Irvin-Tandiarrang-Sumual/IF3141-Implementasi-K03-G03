from odoo import http
from odoo.exceptions import ValidationError, UserError
from odoo.http import request

from .common import BaseApiController, DomainCriterion

class ProcurementApiController(BaseApiController):

    @http.route('/api/v1/procurement/inventory', type='http', auth='public', methods=['GET'], csrf=False)
    def get_inventory_items(self, **kwargs):
        _, auth_error = self._authenticate_staff(
            allowed_roles=['office_boy', 'cashier', 'head_cashier', 'finance', 'general_manager', 'owner'],
        )
        if auth_error:
            return auth_error

        items = request.env['brocode.inventory.item'].sudo().search([('is_active', '=', True)])
        data = [{
            "id": item.id,
            "sku": item.sku,
            "name": item.name,
            "category": item.category,
            "unit": item.unit,
            "current_stock": item.current_stock,
            "min_stock": item.min_stock,
            "estimated_price": item.estimated_price,
            "is_low_stock": item.is_low_stock,
        } for item in items]
        return self._success(data)

    @http.route('/api/v1/procurement/submit', type='http', auth='public', methods=['POST'], csrf=False)
    def submit_procurement(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        branch_id = body.get('branch_id')
        items_payload = body.get('items', [])

        if not branch_id or not items_payload:
            return self._error("Both 'branch_id' and 'items' array are required.")

        user, auth_error = self._authenticate_staff(
            allowed_roles=['office_boy', 'cashier', 'head_cashier', 'general_manager', 'owner'],
            target_branch_id=branch_id
        )
        if auth_error:
            return auth_error

        try:
            po = request.env['brocode.procurement.po'].sudo().create_branch_po(
                branch_id=branch_id,
                requested_by_id=user.id,
                items_payload=items_payload,
            )
        except (ValidationError, UserError) as exc:
            return self._error(str(exc))

        cutoff_day = request.env['brocode.system.config'].sudo().get_config()['procurement_cutoff_day']
        is_emergency = po.submission_date.day > cutoff_day
        msg = "Procurement request submitted."
        if is_emergency:
            msg += f" Note: Submitted after the {cutoff_day}th cut-off date, flagged for General Manager priority review."

        return self._success({
            "po_id": po.id,
            "po_reference": po.name,
            "branch_id": po.branch_id.id,
            "branch_name": po.branch_id.name,
            "submission_date": str(po.submission_date),
            "total_budget": po.total_budget,
            "status": po.po_status,
            "is_emergency": is_emergency,
        }, message=msg)

    @http.route('/api/v1/procurement', type='http', auth='public', methods=['GET'], csrf=False)
    def get_procurements(self, branch_id=None, status=None, **kwargs):
        user, auth_error = self._authenticate_staff(
            allowed_roles=['office_boy', 'cashier', 'head_cashier', 'finance', 'general_manager', 'owner'],
            target_branch_id=branch_id,
        )
        if auth_error:
            return auth_error

        domain: list[DomainCriterion] = []
        if branch_id:
            try:
                domain.append(('branch_id', '=', int(branch_id)))
            except ValueError:
                return self._error("Invalid 'branch_id' integer format.")
        elif getattr(user, 'role', '') in ('office_boy', 'cashier', 'head_cashier') and user.branch_id:
            domain.append(('branch_id', '=', user.branch_id.id))
        if status:
            domain.append(('po_status', '=', status))

        pos = request.env['brocode.procurement.po'].sudo().search(domain, order='submission_date desc, id desc')
        data = [{
            "id": po.id,
            "name": po.name,
            "branch_id": po.branch_id.id,
            "branch_name": po.branch_id.name,
            "submission_date": str(po.submission_date),
            "total_budget": po.total_budget,
            "status": po.po_status,
            "items_count": len(po.line_ids),
        } for po in pos]

        return self._success(data)
