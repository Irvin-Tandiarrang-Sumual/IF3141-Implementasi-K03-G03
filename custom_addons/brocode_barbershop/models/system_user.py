from datetime import date, datetime, time, timedelta
import logging

from odoo import api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

DomainCriterion = tuple[str, str, str | int | float | bool | list[str] | list[int]] | str


class ResUsers(models.Model):
    _inherit = 'res.users'

    role = fields.Selection(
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
        string='System Business Role',
        default='barber',
        index=True,
    )
    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Assigned Branch',
        index=True,
    )
    failed_login_attempts = fields.Integer(string='Failed Login Attempts', default=0)
    is_locked = fields.Boolean(string='Account Locked', default=False)
    lock_until = fields.Datetime(string='Locked Until')

    def increment_failed_attempts(self):
        max_attempts = 5
        lock_minutes = 15
        if 'brocode.system.config' in self.env:
            cfg = self.env['brocode.system.config'].get_config()
            max_attempts = cfg['max_failed_login_attempts']
            lock_minutes = cfg['account_lock_duration_minutes']
        for record in self:
            record.failed_login_attempts += 1
            if record.failed_login_attempts >= max_attempts:
                record.lock_account(duration_minutes=lock_minutes)
        return True

    def incrementFailedAttempts(self):
        return self.increment_failed_attempts()

    def lock_account(self, duration_minutes=15):
        for record in self:
            record.write({
                'is_locked': True,
                'lock_until': fields.Datetime.now() + timedelta(minutes=duration_minutes),
            })
        return True

    def lockAccount(self, duration_minutes=15):
        return self.lock_account(duration_minutes)

    def unlock_account(self):
        for record in self:
            record.write({
                'is_locked': False,
                'lock_until': False,
                'failed_login_attempts': 0,
            })
        return True

    def unlockAccount(self):
        return self.unlock_account()

    def verify_role_access(self, module_name):
        role_permissions = {
            'executive': ['owner', 'general_manager'],
            'finance': ['owner', 'general_manager', 'finance'],
            'procurement': ['owner', 'general_manager', 'head_cashier', 'cashier', 'office_boy'],
            'operations': ['owner', 'general_manager', 'head_cashier', 'cashier', 'hr_manager', 'barber', 'office_boy'],
        }
        allowed = role_permissions.get(module_name, ['owner', 'general_manager'])
        return self.role in allowed

    def verifyRoleAccess(self, module_name):
        return self.verify_role_access(module_name)

    def record_audit_log(self, action_type, model_name='brocode.system', record_ref='SYSTEM', details=''):
        return self.env['brocode.audit.log'].log_event(
            action_type=action_type if action_type in dict(self.env['brocode.audit.log']._fields['action_type'].selection) else 'general_audit',
            model_name=model_name,
            record_ref=record_ref,
            details=details,
            user_id=self.id,
            branch_id=self.branch_id.id if self.branch_id else False,
        )

    def recordAuditLog(self, details, action_type='general_audit'):
        return self.record_audit_log(action_type=action_type, details=details)

    def _normalize_report_date(self, value):
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        return datetime.strptime(str(value).strip()[:10], '%Y-%m-%d').date()

    def generate_executive_report(self, start_date, end_date, branch_id=None):
        start_d = self._normalize_report_date(start_date)
        end_d = self._normalize_report_date(end_date)
        if start_d > end_d:
            raise ValidationError("Start date cannot be greater than end date.")
        start_dt = datetime.combine(start_d, time.min)
        end_dt = datetime.combine(end_d, time.max)
        res_domain: list[DomainCriterion] = [
            ('reservation_status', '=', 'Completed'),
            ('service_time', '>=', start_dt),
            ('service_time', '<=', end_dt),
        ]
        po_domain: list[DomainCriterion] = [
            ('po_status', 'in', ['Approved', 'Ordered', 'Received']),
            ('submission_date', '>=', start_d),
            ('submission_date', '<=', end_d),
        ]
        exp_domain: list[DomainCriterion] = [
            ('claim_status', 'in', ['Approved', 'Reimbursed']),
            ('expense_date', '>=', start_d),
            ('expense_date', '<=', end_d),
        ]
        if branch_id:
            res_domain.append(('branch_id', '=', branch_id))
            po_domain.append(('branch_id', '=', branch_id))
            exp_domain.append(('branch_id', '=', branch_id))
        gross_revenue = sum(self.env['brocode.reservation'].search(res_domain).mapped('total_price'))
        po_expenses = sum(self.env['brocode.procurement.po'].search(po_domain).mapped('total_budget'))
        petty_expenses = sum(self.env['brocode.expense.claim'].search(exp_domain).mapped('amount'))
        total_expenses = po_expenses + petty_expenses
        net_profit = gross_revenue - total_expenses
        margin = (net_profit / gross_revenue * 100.0) if gross_revenue > 0 else 0.0
        return {
            'period_start': start_date,
            'period_end': end_date,
            'gross_revenue': gross_revenue,
            'po_expenses': po_expenses,
            'reimbursement_expenses': petty_expenses,
            'net_profit': net_profit,
            'net_profit_margin': margin,
        }

    def generateExecutiveReport(self, start_date, end_date, branch_id=None):
        return self.generate_executive_report(start_date, end_date, branch_id)

    @api.model
    def _register_hook(self):
        super()._register_hook()
        # Demo passwords are initialized once in _post_init_hook so user password changes persist across restarts.

