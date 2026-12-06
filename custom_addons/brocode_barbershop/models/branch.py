from datetime import datetime, time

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

    def _default_seating_capacity(self):
        if 'brocode.system.config' in self.env:
            return self.env['brocode.system.config'].get_config()['default_seating_capacity']
        return DEFAULT_SEATING_CAPACITY

    def _default_min_barber_quota(self):
        if 'brocode.system.config' in self.env:
            return self.env['brocode.system.config'].get_config()['default_min_barber_quota']
        return DEFAULT_MIN_BARBER_QUOTA

    def _default_operating_hours(self):
        if 'brocode.system.config' in self.env:
            return self.env['brocode.system.config'].get_config()['default_operating_hours']
        return '10:00 - 21:00 WIB'

    name = fields.Char(string='Branch Name', required=True, tracking=True, index=True)
    code = fields.Char(string='Branch Code', required=True, size=10, tracking=True, index=True)
    address = fields.Text(string='Physical Address', required=True)
    phone_number = fields.Char(string='Contact Phone Number', required=True)
    seating_capacity = fields.Integer(string='Seating Capacity', default=_default_seating_capacity, required=True, tracking=True)
    min_barber_quota = fields.Integer(string='Minimum Active Barber Quota', default=_default_min_barber_quota, required=True, tracking=True)
    operating_hours = fields.Char(string='Operating Hours', default=_default_operating_hours, required=True)
    petty_cash_balance = fields.Float(
        string='Petty Cash Balance (IDR)',
        default=1500000.0,
        digits=(15, 2),
        tracking=True,
    )
    is_active = fields.Boolean(string='Active', default=True, tracking=True, index=True)

    barber_ids = fields.One2many(comodel_name='brocode.barber', inverse_name='branch_id', string='Barbers')
    schedule_ids = fields.One2many(comodel_name='brocode.barber.schedule', inverse_name='branch_id', string='Schedules')

    barber_count = fields.Integer(string='Barber Count', compute='_compute_counts')
    active_barbers_today = fields.Integer(string='Active Barbers Today', compute='_compute_today_staffing')
    is_understaffed_today = fields.Boolean(string='Understaffed Today', compute='_compute_today_staffing')
    staffing_status = fields.Selection(
        selection=[
            ('ok', 'Sufficient'),
            ('deficit', 'Understaffed'),
        ],
        string='Deficit Alert',
        compute='_compute_today_staffing',
    )
    reservation_count = fields.Integer(string='Reservation Count', compute='_compute_counts')
    procurement_count = fields.Integer(string='PO Count', compute='_compute_counts')
    expense_count = fields.Integer(string='Expense Count', compute='_compute_counts')
    today_bookings_count = fields.Integer(string="Today's Bookings", compute='_compute_operational_dashboard')
    today_in_service_count = fields.Integer(string='Chairs Currently Occupied', compute='_compute_operational_dashboard')
    chair_occupancy_rate = fields.Float(string='Chair Occupancy (%)', compute='_compute_operational_dashboard')
    today_readiness_label = fields.Char(string='Store Readiness Today', compute='_compute_operational_dashboard')
    low_stock_items_count = fields.Integer(string='Low Stock Alerts', compute='_compute_operational_dashboard')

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

        if hasattr(PoModel, 'has_access') and not PoModel.has_access('read'):
            po_map = {}
        else:
            po_groups = PoModel._read_group([('branch_id', 'in', self.ids)], ['branch_id'], ['__count'])
            po_map = {branch.id: count for branch, count in po_groups}

        if hasattr(ExpenseModel, 'has_access') and not ExpenseModel.has_access('read'):
            expense_map = {}
        else:
            expense_groups = ExpenseModel._read_group([('branch_id', 'in', self.ids)], ['branch_id'], ['__count'])
            expense_map = {branch.id: count for branch, count in expense_groups}

        for record in self:
            record.barber_count = barber_map.get(record.id, 0)
            record.reservation_count = res_map.get(record.id, 0)
            record.procurement_count = po_map.get(record.id, 0)
            record.expense_count = expense_map.get(record.id, 0)

    def _compute_today_staffing(self):
        today = fields.Date.context_today(self)
        ScheduleModel = self.env['brocode.barber.schedule'].sudo()
        schedules = ScheduleModel.search([
            ('branch_id', 'in', self.ids),
            ('schedule_date', '=', today),
            ('availability_status', '=', 'available'),
        ])
        barbers_by_branch = {}
        for s in schedules:
            barbers_by_branch.setdefault(s.branch_id.id, set()).add(s.barber_id.id)
        for record in self:
            count = len(barbers_by_branch.get(record.id, set()))
            record.active_barbers_today = count
            is_understaffed = count < record.min_barber_quota
            record.is_understaffed_today = is_understaffed
            record.staffing_status = 'deficit' if is_understaffed else 'ok'

    def _compute_operational_dashboard(self):
        from .reservation import wib_to_utc
        today = fields.Date.context_today(self)
        day_start = wib_to_utc(datetime.combine(today, time.min))
        day_end = wib_to_utc(datetime.combine(today, time.max))
        Reservation = self.env['brocode.reservation'].sudo()
        Readiness = self.env['brocode.store.readiness'].sudo()
        Inventory = self.env['brocode.inventory.item'].sudo()

        low_stock_count = Inventory.search_count([('is_low_stock', '=', True), ('is_active', '=', True)])
        for record in self:
            today_res = Reservation.search([
                ('branch_id', '=', record.id),
                ('service_time', '>=', day_start),
                ('service_time', '<=', day_end),
                ('reservation_status', 'in', ['Confirmed', 'Rescheduled', 'InService', 'Completed']),
            ])
            in_service = len([r for r in today_res if r.reservation_status == 'InService'])
            record.today_bookings_count = len(today_res)
            record.today_in_service_count = in_service
            cap = record.seating_capacity or 1
            record.chair_occupancy_rate = round(min(100.0, (in_service / cap) * 100.0), 1)
            rd = Readiness.search([('branch_id', '=', record.id), ('record_date', '=', today)], limit=1)
            if not rd:
                record.today_readiness_label = 'Not Started'
            elif rd.closing_status in ('ClosedOnTime', 'ClosedOvertime'):
                record.today_readiness_label = rd.closing_status
            else:
                record.today_readiness_label = rd.opening_status
            record.low_stock_items_count = low_stock_count

    def get_branch_info(self):
        self.ensure_one()
        return {
            'id': self.id,
            'code': self.code,
            'name': self.name,
            'address': self.address,
            'phone_number': self.phone_number,
            'seating_capacity': self.seating_capacity,
            'min_barber_quota': self.min_barber_quota,
            'operating_hours': self.operating_hours,
            'petty_cash_balance': self.petty_cash_balance,
            'is_active': self.is_active,
        }

    def getBranchInfo(self):
        return self.get_branch_info()

    def get_branch_dashboard(self, target_date=None):
        self.ensure_one()
        self._compute_today_staffing()
        self._compute_operational_dashboard()
        return {
            'branch_code': self.code,
            'branch_name': self.name,
            'seating_capacity': self.seating_capacity,
            'today_in_service_count': self.today_in_service_count,
            'chair_occupancy_rate': self.chair_occupancy_rate,
            'today_bookings_count': self.today_bookings_count,
            'today_readiness_status': self.today_readiness_label,
            'active_barbers_today': self.active_barbers_today,
            'min_barber_quota': self.min_barber_quota,
            'is_understaffed_today': self.is_understaffed_today,
            'low_stock_items_count': self.low_stock_items_count,
        }

    def getBranchDashboard(self, target_date=None):
        return self.get_branch_dashboard(target_date=target_date)

    @api.constrains('seating_capacity', 'min_barber_quota', 'petty_cash_balance')
    def _check_seating_capacity(self):
        for record in self:
            if record.seating_capacity <= 0:
                raise ValidationError(_("Seating capacity must be a positive integer (> 0)."))
            if record.min_barber_quota <= 0:
                raise ValidationError(_("Minimum barber quota must be a positive integer (> 0)."))
            if record.petty_cash_balance < 0:
                raise ValidationError(_("Petty cash balance cannot be negative."))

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

    def get_net_profit(self):
        self.ensure_one()
        return self.get_branch_revenue() - (self.get_total_procurement() + self.get_total_expenses())

    def get_net_profit_margin(self):
        self.ensure_one()
        revenue = self.get_branch_revenue()
        if revenue <= 0:
            return 0.0
        return (self.get_net_profit() / revenue) * 100.0

    def get_company_brand_name(self):
        if 'brocode.system.config' in self.env:
            return self.env['brocode.system.config'].get_config()['company_name']
        return 'BROCODE BARBERSHOP'

    def action_audit_staffing_quota_ui(self):
        alerts = self.action_check_daily_staffing_quota()
        if alerts:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('FR-07 Understaffed Warning'),
                    'message': ' | '.join(alerts),
                    'type': 'danger',
                    'sticky': True,
                },
            }
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Staffing Quota OK (FR-07)'),
                'message': _('All inspected branches meet the mandatory minimum barber quota today.'),
                'type': 'success',
                'sticky': False,
            },
        }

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
        active_schedules = self.env['brocode.barber.schedule'].search([
            ('branch_id', 'in', self.ids),
            ('schedule_date', '=', effective_date),
            ('availability_status', '=', 'available'),
        ])
        active_count = len({s.barber_id.id for s in active_schedules if s.barber_id})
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
