import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError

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
        related='user_id.role',
        string='User Role',
        store=True,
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

    def _load_records_write(self, values):
        return True

    def write(self, vals):
        raise UserError(_("Audit trail records are immutable and cannot be modified."))

    def unlink(self):
        raise UserError(_("Audit trail records are permanent compliance archives and cannot be deleted."))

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
    ):
        vals = {
            'timestamp': fields.Datetime.now(),
            'user_id': user_id or self.env.user.id,
            'action_type': action_type,
            'model_name': model_name,
            'record_ref': record_ref,
            'details': details,
            'res_id': res_id or 0,
            'branch_id': branch_id or False,
        }
        try:
            return self.sudo().create([vals])
        except Exception as exc:
            _logger.error("Failed to write audit log entry: %s", exc)
            return self.env['brocode.audit.log']
