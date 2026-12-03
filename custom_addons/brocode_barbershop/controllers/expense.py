from odoo import http
from odoo.exceptions import ValidationError, UserError
from odoo.http import request

from .common import BaseApiController, DomainCriterion

class ExpenseApiController(BaseApiController):

    @http.route('/api/v1/expenses/submit', type='http', auth='public', methods=['POST'], csrf=False)
    def submit_expense(self, **kwargs):
        body = self._get_json_body()
        if body is None:
            return self._error("Payload too large or malformed.", status=413)

        branch_id = body.get('branch_id')
        category = body.get('category', 'cashier_operational')
        amount = body.get('amount')
        receipt_image_base64 = body.get('receipt_image')

        if not branch_id or not amount:
            return self._error("Both 'branch_id' and 'amount' are required.")

        user, auth_error = self._authenticate_staff(
            allowed_roles=['cashier', 'head_cashier', 'general_manager', 'owner', 'finance'],
            target_branch_id=branch_id
        )
        if auth_error:
            return auth_error

        try:
            claim = request.env['brocode.expense.claim'].sudo().create_branch_claim(
                branch_id=branch_id,
                submitted_by_id=user.id,
                category=category,
                amount=amount,
                receipt_image=receipt_image_base64,
            )
        except (ValidationError, UserError) as exc:
            return self._error(str(exc))

        return self._success({
            "claim_id": claim.id,
            "claim_reference": claim.name,
            "branch_id": claim.branch_id.id,
            "branch_name": claim.branch_id.name,
            "category": claim.category,
            "amount": claim.amount,
            "expense_date": str(claim.expense_date),
            "status": claim.claim_status,
        }, message="Expense claim submitted successfully for Finance audit.")

    @http.route('/api/v1/expenses', type='http', auth='public', methods=['GET'], csrf=False)
    def get_expenses(self, branch_id=None, status=None, **kwargs):
        user, auth_error = self._authenticate_staff(
            allowed_roles=['cashier', 'head_cashier', 'finance', 'general_manager', 'owner'],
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
        elif getattr(user, 'role', '') in ('cashier', 'head_cashier') and user.branch_id:
            domain.append(('branch_id', '=', user.branch_id.id))
        if status:
            domain.append(('claim_status', '=', status))

        claims = request.env['brocode.expense.claim'].sudo().search(domain, order='expense_date desc, id desc')
        data = [{
            "id": claim.id,
            "name": claim.name,
            "branch_id": claim.branch_id.id,
            "branch_name": claim.branch_id.name,
            "category": claim.category,
            "amount": claim.amount,
            "expense_date": str(claim.expense_date),
            "status": claim.claim_status,
            "has_receipt": bool(claim.receipt_image),
        } for claim in claims]

        return self._success(data)
