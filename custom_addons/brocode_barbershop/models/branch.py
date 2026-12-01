from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

DEFAULT_SEATING_CAPACITY = 4
DEFAULT_MIN_BARBER_QUOTA = 4


class Branch(models.Model):
    _name = 'brocode.branch'
    _description = 'Branch Store Master Data'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name asc, id asc'
    _rec_name = 'name'

    name = fields.Char(string='Branch Name', required=True, tracking=True, index=True)
    code = fields.Char(string='Branch Code', required=True, size=10, tracking=True, index=True)
    address = fields.Text(string='Physical Address', required=True)
    phone_number = fields.Char(string='Contact Phone Number', required=True)
    seating_capacity = fields.Integer(string='Seating Capacity', default=DEFAULT_SEATING_CAPACITY, required=True, tracking=True)
    min_barber_quota = fields.Integer(string='Minimum Active Barber Quota', default=DEFAULT_MIN_BARBER_QUOTA, required=True, tracking=True)
    operating_hours = fields.Char(string='Operating Hours', default='10:00 - 21:00 WIB', required=True)
    is_active = fields.Boolean(string='Active', default=True, tracking=True, index=True)

    barber_ids = fields.One2many(comodel_name='brocode.barber', inverse_name='branch_id', string='Barbers')
    schedule_ids = fields.One2many(comodel_name='brocode.barber.schedule', inverse_name='branch_id', string='Schedules')

    barber_count = fields.Integer(string='Barber Count', compute='_compute_counts')
    reservation_count = fields.Integer(string='Reservation Count', compute='_compute_counts')
    procurement_count = fields.Integer(string='PO Count', compute='_compute_counts')
    expense_count = fields.Integer(string='Expense Count', compute='_compute_counts')

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Branch code must be unique!'),
        ('name_unique', 'unique(name)', 'Branch name must be unique!'),
    ]

    def _compute_counts(self):
        BarberModel = self.env['brocode.barber']
        ReservationModel = self.env['brocode.reservation']
        PoModel = self.env['brocode.procurement.po']
        ExpenseModel = self.env['brocode.expense.claim']

        barber_groups = BarberModel._read_group([('branch_id', 'in', self.ids)], ['branch_id'], ['__count'])
        barber_map = {branch.id: count for branch, count in barber_groups}

        res_groups = ReservationModel._read_group([('branch_id', 'in', self.ids)], ['branch_id'], ['__count'])
        res_map = {branch.id: count for branch, count in res_groups}

        po_groups = PoModel._read_group([('branch_id', 'in', self.ids)], ['branch_id'], ['__count'])
        po_map = {branch.id: count for branch, count in po_groups}

        expense_groups = ExpenseModel._read_group([('branch_id', 'in', self.ids)], ['branch_id'], ['__count'])
        expense_map = {branch.id: count for branch, count in expense_groups}

        for record in self:
            record.barber_count = barber_map.get(record.id, 0)
            record.reservation_count = res_map.get(record.id, 0)
            record.procurement_count = po_map.get(record.id, 0)
            record.expense_count = expense_map.get(record.id, 0)

    @api.constrains('seating_capacity')
    def _check_seating_capacity(self):
        for record in self:
            if record.seating_capacity <= 0:
                raise ValidationError(_("Seating capacity must be a positive integer (> 0)."))
            if record.min_barber_quota <= 0:
                raise ValidationError(_("Minimum barber quota must be a positive integer (> 0)."))

    def get_branch_revenue(self):
        self.ensure_one()
        reservations = self.env['brocode.reservation'].search([
            ('branch_id', '=', self.id),
            ('reservation_status', '=', 'Completed'),
        ])
        return sum(reservations.mapped('total_price'))

    def get_completed_reservations_count(self):
        self.ensure_one()
        return self.env['brocode.reservation'].search_count([
            ('branch_id', '=', self.id),
            ('reservation_status', '=', 'Completed'),
        ])

    def get_total_expenses(self):
        self.ensure_one()
        expenses = self.env['brocode.expense.claim'].search([
            ('branch_id', '=', self.id),
            ('claim_status', 'in', ['Approved', 'Reimbursed']),
        ])
        return sum(expenses.mapped('amount'))

    def get_total_procurement(self):
        self.ensure_one()
        pos = self.env['brocode.procurement.po'].search([
            ('branch_id', '=', self.id),
            ('po_status', 'in', ['Approved', 'Ordered', 'Received']),
        ])
        return sum(pos.mapped('total_budget'))

    def action_check_daily_staffing_quota(self, target_date=None, check_date=None):
        eval_date = target_date or check_date or fields.Date.context_today(self)
        ScheduleModel = self.env['brocode.barber.schedule']
        alerts = []
        active_schedules = ScheduleModel.search([
            ('branch_id', 'in', self.ids),
            ('schedule_date', '=', eval_date),
            ('availability_status', '=', 'available'),
        ])
        schedules_by_branch = {}
        for schedule in active_schedules:
            schedules_by_branch.setdefault(schedule.branch_id.id, set()).add(schedule.barber_id.id)

        for branch in self:
            active_barber_ids = schedules_by_branch.get(branch.id, set())
            count = len(active_barber_ids)
            if count < branch.min_barber_quota:
                msg = _(
                    "WARNING (FR-07 Understaffed Alert): Branch %s has only %d active barber(s) scheduled on %s, "
                    "which is below the mandatory minimum quota of %d barbers!"
                ) % (branch.name, count, eval_date, branch.min_barber_quota)
                branch.message_post(body=msg)
                alerts.append(msg)
                if 'brocode.audit.log' in self.env:
                    self.env['brocode.audit.log'].log_event(
                        action_type='quota_warning',
                        model_name='brocode.branch',
                        record_ref=branch.code,
                        details=msg,
                        res_id=branch.id,
                        branch_id=branch.id,
                    )
        return alerts

    def check_min_barber_quota(self, target_date=None, eval_date=None):
        effective_date = target_date or eval_date or fields.Date.context_today(self)
        alerts = self.action_check_daily_staffing_quota(target_date=effective_date)
        active_count = self.env['brocode.barber.schedule'].search_count([
            ('branch_id', 'in', self.ids),
            ('schedule_date', '=', effective_date),
            ('availability_status', '=', 'available'),
        ])
        min_quota = self.min_barber_quota if len(self) == 1 else 4
        return {
            'active_barbers_count': active_count,
            'is_understaffed': active_count < min_quota,
            'alert_message': alerts[0] if alerts else '',
            'alerts': alerts,
        }

    def checkMinBarberQuota(self, target_date=None, eval_date=None):
        return self.check_min_barber_quota(target_date=target_date, eval_date=eval_date)

    def action_view_barbers(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Barbers - %s') % self.name,
            'res_model': 'brocode.barber',
            'view_mode': 'list,form',
            'domain': [('branch_id', '=', self.id)],
            'context': {'default_branch_id': self.id},
        }

    def action_view_reservations(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reservations - %s') % self.name,
            'res_model': 'brocode.reservation',
            'view_mode': 'list,calendar,graph,pivot,form',
            'domain': [('branch_id', '=', self.id)],
            'context': {'default_branch_id': self.id},
        }

    def action_view_procurements(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Purchase Orders - %s') % self.name,
            'res_model': 'brocode.procurement.po',
            'view_mode': 'list,graph,pivot,form',
            'domain': [('branch_id', '=', self.id)],
            'context': {'default_branch_id': self.id},
        }

    def action_view_expenses(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Expense Claims - %s') % self.name,
            'res_model': 'brocode.expense.claim',
            'view_mode': 'list,graph,pivot,form',
            'domain': [('branch_id', '=', self.id)],
            'context': {'default_branch_id': self.id},
        }
