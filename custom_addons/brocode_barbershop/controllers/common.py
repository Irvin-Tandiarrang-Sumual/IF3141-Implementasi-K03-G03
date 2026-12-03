import json
import re

from odoo import http
from odoo.http import request

PHONE_REGEX = re.compile(r'^(08|628)\d{8,12}$')
MAX_BODY_SIZE_BYTES = 5 * 1024 * 1024

DomainValue = str | int | float | bool | list[str] | list[int]
DomainCriterion = tuple[str, str, DomainValue] | str

class BaseApiController(http.Controller):

    def _json_response(self, data, status=200):
        headers = [
            ('Content-Type', 'application/json; charset=utf-8'),
            ('X-Content-Type-Options', 'nosniff'),
            ('X-Frame-Options', 'DENY'),
            ('Cache-Control', 'no-store, no-cache, must-revalidate'),
        ]
        return request.make_response(
            json.dumps(data),
            headers=headers,
            status=status
        )

    def _success(self, data=None, message="Success", status=200):
        payload = {
            "status": "success",
            "message": message,
            "data": data or {},
        }
        return self._json_response(payload, status=status)

    def _error(self, message="Bad Request", status=400):
        payload = {
            "status": "error",
            "message": message,
        }
        return self._json_response(payload, status=status)

    def _get_json_body(self):
        raw_data = request.httprequest.data
        if len(raw_data) > MAX_BODY_SIZE_BYTES:
            return None
        try:
            body = json.loads(raw_data.decode('utf-8'))
            return body if isinstance(body, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}

    def _authenticate_staff(self, allowed_roles=None, target_branch_id=None):
        user = request.env.user
        if not user or user._is_public():
            token = request.httprequest.headers.get('X-API-KEY') or ''
            if not token and 'Authorization' in request.httprequest.headers:
                auth_header = request.httprequest.headers.get('Authorization', '')
                if auth_header.startswith('Bearer '):
                    token = auth_header[7:].strip()

            if token:
                user_match = request.env['res.users'].sudo().search([
                    ('active', '=', True),
                    ('api_key', '=', token),
                ], limit=1) if hasattr(request.env['res.users'], 'api_key') else None
                if user_match:
                    user = user_match

        if not user or user._is_public():
            return None, self._error("Authentication required. Please authenticate via session or API token.", status=401)

        user_role = getattr(user, 'role', '')
        if allowed_roles and user_role not in allowed_roles:
            is_manager = user.has_group('brocode_barbershop.group_brocode_gm') or user.has_group('brocode_barbershop.group_brocode_owner')
            if not is_manager:
                return None, self._error("Authorization failed: Your user role lacks permission for this operation.", status=403)

        if target_branch_id and user.branch_id and user_role not in ('general_manager', 'owner', 'finance', 'hr_manager'):
            try:
                target_branch_int = int(target_branch_id)
            except (ValueError, TypeError):
                return None, self._error("Invalid 'branch_id' integer format.", status=400)
            if target_branch_int != user.branch_id.id:
                return None, self._error(f"Authorization failed: You are only authorized to operate on branch {user.branch_id.name}.", status=403)

        return user, None
