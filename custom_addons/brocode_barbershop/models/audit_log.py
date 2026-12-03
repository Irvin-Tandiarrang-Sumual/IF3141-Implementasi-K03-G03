import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.http import request

_logger = logging.getLogger(__name__)


class AuditLog(models.Model):
    _name = 'brocode.audit.log'
    _description = 'Brocode Enterprise Audit Trail & Compliance Log'
    _order = 'timestamp desc, id desc'
    _rec_name = 'record_ref'

    timestamp = fields.Datetime(
        string='Event Timestamp',
        required=True,
        default=fields.Datetime.now,
        readonly=True,
        index=True,
    )
    user_id = fields.Many2one(
        comodel_name='res.users',
        string='Executing User',
        required=True,
        default=lambda self: self.env.user,
        readonly=True,
        index=True,
    )
    user_role = fields.Selection(
        selection=[
            ('owner', 'Owner'),
            ('general_manager', 'General Manager'),
            ('finance', 'Finance'),
            ('hr_manager', 'Manager of HR'),
            ('head_cashier', 'Head of Cashier'),
            ('cashier', 'Cashier / Front Office'),
            ('head_barbershop', 'Head of Barbershop'),
            ('barber', 'Barber'),
            ('office_boy', 'Office Boy'),
            ('customer', 'Customer / Pelanggan'),
        ],
        string='User Role',
        readonly=True,
    )
    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Store Branch',
        readonly=True,
        index=True,
    )
    action_type = fields.Selection(
        selection=[
            ('create_booking', 'Booking Created (FR-01)'),
            ('reschedule_booking', 'Booking Rescheduled (FR-02)'),
            ('cancel_booking', 'Booking Cancelled (FR-03)'),
            ('barber_absence', 'Barber Absence Flagged (FR-06)'),
            ('quota_warning', 'Staffing Deficit Alert (FR-07)'),
            ('submit_po', 'PO Submitted (FR-08)'),
            ('approve_po', 'PO Approved (FR-09)'),
            ('reject_po', 'PO Rejected (FR-09)'),
            ('receive_goods', 'Goods Received & Stock Updated (FR-10)'),
            ('submit_expense', 'Expense Claim Submitted (FR-11)'),
            ('approve_expense', 'Expense Claim Approved (FR-12)'),
            ('reimburse_expense', 'Expense Reimbursed (FR-12)'),
            ('open_store', 'Store Opening Checklist Verified (FR-13)'),
            ('close_store', 'Store Closing Checklist Verified (FR-13)'),
            ('meeting_completed', 'Meeting Minutes Finalized (FR-14)'),
            ('action_item_done', 'Action Item Completed (FR-15)'),
            ('security_event', 'Security / RBAC Event (FR-18)'),
            ('general_audit', 'General System Event (FR-19)'),
        ],
        string='Action Type',
        required=True,
        readonly=True,
        index=True,
    )
    model_name = fields.Char(
        string='Target Entity Model',
        required=True,
        readonly=True,
        index=True,
    )
    res_id = fields.Integer(
        string='Target Record ID',
        readonly=True,
        index=True,
    )
    record_ref = fields.Char(
        string='Transaction Reference Code',
        required=True,
        readonly=True,
        index=True,
    )
    details = fields.Text(
        string='Audit Event Details',
        required=True,
        readonly=True,
    )
    ip_address = fields.Char(
        string='IP Address',
        readonly=True,
        default='127.0.0.1',
    )
    old_value = fields.Text(
        string='Before Value',
        readonly=True,
    )
    new_value = fields.Text(
        string='After Value',
        readonly=True,
    )

    def init(self):
        super().init()
        self.env.cr.execute("""
            CREATE OR REPLACE FUNCTION brocode_prevent_audit_log_mutation()
            RETURNS TRIGGER AS $$
            BEGIN
                RAISE EXCEPTION 'Integritas Keamanan: Jejak audit bersifat permanen dan tidak dapat diubah atau dihapus oleh siapapun';
            END;
            $$ LANGUAGE plpgsql;

            DROP TRIGGER IF EXISTS trg_brocode_audit_log_immutability ON brocode_audit_log;
            CREATE TRIGGER trg_brocode_audit_log_immutability
            BEFORE UPDATE OR DELETE ON brocode_audit_log
            FOR EACH ROW EXECUTE FUNCTION brocode_prevent_audit_log_mutation();
        """)

    def _load_records_write(self, values):
        return True

    def write(self, vals):
        raise UserError(_("Audit trail records are immutable and cannot be modified."))

    def unlink(self):
        raise UserError(_("Audit trail records are permanent compliance archives and cannot be deleted."))

    @api.model
    def _resolve_request_ip(self):
        try:
            if request and getattr(request, 'httprequest', None):
                forwarded = request.httprequest.headers.get('X-Forwarded-For', '')
                if forwarded:
                    return forwarded.split(',')[0].strip()
                return request.httprequest.remote_addr or '127.0.0.1'
        except RuntimeError:
            pass
        return '127.0.0.1'

    @api.model
    def log_event(
        self,
        action_type: str,
        model_name: str,
        record_ref: str,
        details: str,
        res_id: int | None = None,
        branch_id: int | None = None,
        user_id: int | None = None,
        ip_address: str | None = None,
        old_value: str | None = None,
        new_value: str | None = None,
    ):
        effective_user_id = user_id or self.env.user.id
        target_user = self.env['res.users'].sudo().browse(effective_user_id)
        effective_role = getattr(target_user, 'role', False) or False
        vals = {
            'timestamp': fields.Datetime.now(),
            'user_id': effective_user_id,
            'user_role': effective_role,
            'action_type': action_type,
            'model_name': model_name,
            'record_ref': record_ref,
            'details': details,
            'res_id': res_id or 0,
            'branch_id': branch_id or False,
            'ip_address': ip_address or self._resolve_request_ip(),
            'old_value': old_value or '',
            'new_value': new_value or '',
        }
        try:
            return self.sudo().create([vals])
        except Exception as exc:
            _logger.error("Failed to write audit log entry: %s", exc)
            return self.env['brocode.audit.log']

    @api.model
    def action_quarterly_rbac_audit_reminder(self):
        active_users_count = self.env['res.users'].sudo().search_count([('active', '=', True)])
        return self.log_event(
            action_type='security_event',
            model_name='res.users',
            record_ref='CR4-QUARTERLY-RBAC-AUDIT',
            details=f"Scheduled quarterly ISO/IEC 27001 RBAC access review reminder triggered. Active user accounts to audit: {active_users_count}.",
        )
