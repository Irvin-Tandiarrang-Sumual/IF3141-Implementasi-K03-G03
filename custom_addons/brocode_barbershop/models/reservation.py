from datetime import datetime, timedelta
import logging
import re

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

MIN_BOOKING_ADVANCE_HOURS = 2
MAX_BOOKING_ADVANCE_DAYS = 14
LOCK_DURATION_MINUTES = 5
MAX_RESCHEDULE_ALLOWED = 1
NOSHOW_GRACE_MINUTES = 15
WIB_UTC_OFFSET = timedelta(hours=7)
ACTIVE_RESERVATION_STATUSES = ('SelectingSlot', 'Locked', 'Confirmed', 'Rescheduled', 'InService')


def wib_to_utc(dt):
    """Convert a naive WIB (UTC+7) datetime to naive UTC for Odoo fields.Datetime storage."""
    if not dt:
        return dt
    return fields.Datetime.to_datetime(dt) - WIB_UTC_OFFSET


def utc_to_wib(dt):
    """Convert a naive UTC datetime from Odoo fields.Datetime storage to naive WIB (UTC+7)."""
    if not dt:
        return dt
    return fields.Datetime.to_datetime(dt) + WIB_UTC_OFFSET


class Reservation(models.Model):
    _name = 'brocode.reservation'
    _description = 'Customer Service Reservation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'service_time desc, id desc'
    _rec_name = 'name'

    def _default_branch_id(self):
        user_branch = getattr(self.env.user, 'branch_id', None)
        if user_branch:
            return user_branch
        return self.env['brocode.branch'].search([], limit=1)

    name = fields.Char(
        string='Booking Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        index=True,
    )
    customer_id = fields.Many2one(
        comodel_name='brocode.customer',
        string='Customer',
        required=True,
        tracking=True,
        index=True,
        ondelete='restrict',
    )
    customer_phone = fields.Char(
        string='Customer Phone',
        related='customer_id.phone_number',
        readonly=True,
    )
    customer_style_preferences = fields.Text(
        string='Style Preferences',
        related='customer_id.style_preferences',
        readonly=True,
    )
    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Store Branch',
        required=True,
        default=_default_branch_id,
        tracking=True,
        index=True,
    )
    barber_id = fields.Many2one(
        comodel_name='brocode.barber',
        string='Barber',
        required=True,
        tracking=True,
        index=True,
    )
    service_id = fields.Many2one(
        comodel_name='brocode.service',
        string='Service Package',
        required=True,
        tracking=True,
    )
    service_time = fields.Datetime(
        string='Service Schedule',
        required=True,
        tracking=True,
        index=True,
    )
    service_end_time = fields.Datetime(
        string='Estimated End Time',
        compute='_compute_service_end_time',
        store=True,
        index=True,
    )
    locked_at = fields.Datetime(
        string='Slot Locked At',
        readonly=True,
        index=True,
    )
    total_price = fields.Float(
        string='Total Amount (IDR)',
        compute='_compute_total_price',
        store=True,
        readonly=False,
        tracking=True,
        digits=(12, 2),
    )
    reservation_status = fields.Selection(
        selection=[
            ('SelectingSlot', 'Selecting Slot'),
            ('Locked', 'Locked'),
            ('Confirmed', 'Confirmed'),
            ('Rescheduled', 'Rescheduled'),
            ('Cancelled', 'Cancelled'),
            ('NoShow', 'No Show'),
            ('InService', 'In Service'),
            ('Completed', 'Completed'),
        ],
        string='Reservation Status',
        default='SelectingSlot',
        required=True,
        tracking=True,
        index=True,
    )
    cancellation_reason = fields.Char(string='Cancellation Reason', tracking=True)
    reschedule_count = fields.Integer(string='Reschedule Count', default=0, tracking=True)
    is_impacted = fields.Boolean(
        string='Impacted by Absence',
        default=False,
        tracking=True,
        index=True,
    )
    impact_reason = fields.Char(string='Impact Reason', tracking=True)

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Booking reference code must be unique!'),
    ]

    def init(self):
        super().init()
        self.env.cr.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS brocode_reservation_barber_time_active_idx
            ON brocode_reservation (barber_id, service_time)
            WHERE reservation_status IN ('SelectingSlot', 'Locked', 'Confirmed', 'Rescheduled', 'InService');
        """)

    @api.depends('service_time', 'service_id.duration_minutes')
    def _compute_service_end_time(self):
        for record in self:
            start_dt = fields.Datetime.to_datetime(record.service_time) if record.service_time else None
            if start_dt:
                duration = record.service_id.duration_minutes if record.service_id and record.service_id.duration_minutes else 45
                record.service_end_time = start_dt + timedelta(minutes=duration)
            else:
                record.service_end_time = False

    def _get_effective_end_time(self, start_dt, service_rec=None):
        dt = fields.Datetime.to_datetime(start_dt)
        duration = service_rec.duration_minutes if service_rec and service_rec.duration_minutes else 45
        return dt + timedelta(minutes=duration)

    def _is_lock_expired(self, rec, now_dt, lock_minutes):
        if rec.reservation_status != 'Locked':
            return False
        lock_ref = fields.Datetime.to_datetime(rec.locked_at or getattr(rec, 'write_date', None))
        if not lock_ref:
            return False
        return lock_ref <= now_dt - timedelta(minutes=lock_minutes)

    def _validate_slot_rules(
        self,
        barber_id,
        branch_id,
        service_id,
        service_time,
        exclude_ids=None,
        check_advance=False,
        check_schedule=True,
    ):
        exclude_ids = set(exclude_ids or [])
        service_time = fields.Datetime.to_datetime(service_time)
        barber = self.env['brocode.barber'].browse(int(barber_id)) if barber_id else self.env['brocode.barber']
        branch = self.env['brocode.branch'].browse(int(branch_id)) if branch_id else self.env['brocode.branch']
        service = self.env['brocode.service'].browse(int(service_id)) if service_id else self.env['brocode.service']

        if barber.exists() and not barber.is_active:
            raise ValidationError(_("Selected barber (%s) is currently inactive and cannot accept reservations.") % barber.name)

        policy = self._get_policy()
        now_dt = fields.Datetime.now()
        lock_minutes = policy['slot_lock_duration_minutes']

        if check_advance:
            min_advance = policy['min_booking_advance_hours']
            if service_time < now_dt + timedelta(hours=min_advance):
                raise ValidationError(_("Reservations must be booked at least %d hours in advance.") % min_advance)
            if service_time > now_dt + timedelta(days=MAX_BOOKING_ADVANCE_DAYS):
                raise ValidationError(_("Reservations can only be booked up to %d days in advance.") % MAX_BOOKING_ADVANCE_DAYS)

        service_end = self._get_effective_end_time(service_time, service)

        if check_schedule and barber.exists():
            ScheduleModel = self.env['brocode.barber.schedule'].sudo()
            service_time_wib = utc_to_wib(service_time)
            service_end_wib = utc_to_wib(service_end)
            target_date = service_time_wib.date()
            start_hour = service_time_wib.hour + (service_time_wib.minute / 60.0)
            end_hour = service_end_wib.hour + (service_end_wib.minute / 60.0)
            if service_end_wib.date() > target_date:
                end_hour += 24.0

            day_schedules = ScheduleModel.search([
                ('barber_id', '=', barber.id),
                ('schedule_date', '=', target_date),
            ])
            for sched in day_schedules:
                if sched.availability_status in ('on_leave', 'off_duty'):
                    if sched.start_time < end_hour and sched.end_time > start_hour:
                        raise ValidationError(_(
                            "Barber %s is unavailable (%s) on %s during the requested time window."
                        ) % (barber.name, sched.availability_status, target_date))

            any_barber_schedules = ScheduleModel.search([('barber_id', '=', barber.id)], limit=1)
            if any_barber_schedules:
                covered = any(
                    sched.availability_status == 'available'
                    and sched.start_time <= start_hour
                    and end_hour <= sched.end_time
                    for sched in day_schedules
                )
                if not covered:
                    raise ValidationError(_(
                        "Barber %s has no available shift covering %s WIB on %s."
                    ) % (barber.name, service_time_wib.strftime('%H:%M'), target_date))

        if barber.exists():
            barber_active = self.search([
                ('barber_id', '=', barber.id),
                ('reservation_status', 'in', list(ACTIVE_RESERVATION_STATUSES)),
            ])
            for existing in barber_active:
                if existing.id in exclude_ids or not existing.service_time:
                    continue
                if self._is_lock_expired(existing, now_dt, lock_minutes):
                    continue
                existing_end = existing.service_end_time or self._get_effective_end_time(existing.service_time, existing.service_id)
                if existing.service_time < service_end and existing_end > service_time:
                    raise ValidationError(_(
                        "Collision detected! Time slot %s WIB overlaps with an existing reservation for barber %s."
                    ) % (utc_to_wib(service_time).strftime('%Y-%m-%d %H:%M'), barber.name))

        if branch.exists() and branch.seating_capacity and branch.seating_capacity > 0:
            branch_active = self.search([
                ('branch_id', '=', branch.id),
                ('reservation_status', 'in', list(ACTIVE_RESERVATION_STATUSES)),
            ])
            overlapping_branch = 0
            for existing in branch_active:
                if existing.id in exclude_ids or not existing.service_time:
                    continue
                if self._is_lock_expired(existing, now_dt, lock_minutes):
                    continue
                existing_end = existing.service_end_time or self._get_effective_end_time(existing.service_time, existing.service_id)
                if existing.service_time < service_end and existing_end > service_time:
                    overlapping_branch += 1
            if overlapping_branch >= branch.seating_capacity:
                raise ValidationError(_(
                    "Branch %s has reached its maximum seating capacity (%d chairs) for this time window."
                ) % (branch.name, branch.seating_capacity))

    @api.depends('service_id')
    def _compute_total_price(self):
        for record in self:
            if record.service_id and not record.total_price:
                record.total_price = record.service_id.price

    @api.onchange('service_id')
    def _onchange_service_id(self):
        if self.service_id:
            self.total_price = self.service_id.price

    @api.onchange('branch_id')
    def _onchange_branch_id(self):
        if self.barber_id and self.branch_id and self.barber_id.branch_id != self.branch_id:
            self.barber_id = False

    @api.constrains('total_price')
    def _check_total_price(self):
        for record in self:
            if record.total_price < 0.0:
                raise ValidationError(_("Total amount cannot be negative."))

    @api.constrains('barber_id', 'branch_id')
    def _check_barber_branch(self):
        for record in self:
            if record.barber_id and record.branch_id and record.barber_id.branch_id != record.branch_id:
                raise ValidationError(_("Selected barber (%s) is not assigned to branch %s.") % (record.barber_id.name, record.branch_id.name))

    @api.model_create_multi
    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
        barber_ids = list({v.get('barber_id') for v in vals_list if v.get('barber_id')})
        if barber_ids:
            self.env.cr.execute("SELECT id FROM brocode_barber WHERE id IN %s FOR UPDATE", [tuple(barber_ids)])

        seen_intervals = []
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('brocode.reservation') or _('BC-BOOKING')
            if vals.get('reservation_status') == 'Locked' and not vals.get('locked_at'):
                vals['locked_at'] = fields.Datetime.now()
            barber_id = vals.get('barber_id')
            branch_id = vals.get('branch_id')
            service_id = vals.get('service_id')
            service_time = vals.get('service_time')
            status = vals.get('reservation_status', 'SelectingSlot')
            if barber_id and service_time and status in ACTIVE_RESERVATION_STATUSES:
                service_time_dt = fields.Datetime.to_datetime(service_time)
                service_rec = self.env['brocode.service'].browse(int(service_id)) if service_id else self.env['brocode.service']
                service_end = self._get_effective_end_time(service_time_dt, service_rec)
                for seen_barber, seen_start, seen_end in seen_intervals:
                    if seen_barber == barber_id and seen_start < service_end and seen_end > service_time_dt:
                        raise ValidationError(_("Collision detected! Time slot %s for this barber is already locked or booked.") % service_time_dt)
                self._validate_slot_rules(
                    barber_id=barber_id,
                    branch_id=branch_id,
                    service_id=service_id,
                    service_time=service_time_dt,
                    check_advance=False,
                    check_schedule=not self.env.context.get('install_mode'),
                )
                seen_intervals.append((barber_id, service_time_dt, service_end))
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('reservation_status') == 'Locked' and 'locked_at' not in vals:
            vals = dict(vals, locked_at=fields.Datetime.now())
        if 'service_time' in vals or 'barber_id' in vals or 'service_id' in vals:
            target_barber_ids = list({vals.get('barber_id') or r.barber_id.id for r in self if (vals.get('barber_id') or r.barber_id.id)})
            if target_barber_ids:
                self.env.cr.execute("SELECT id FROM brocode_barber WHERE id IN %s FOR UPDATE", [tuple(target_barber_ids)])
                for record in self:
                    new_status = vals.get('reservation_status') or record.reservation_status
                    if new_status not in ('SelectingSlot', 'Locked', 'Confirmed', 'InService', 'Rescheduled'):
                        continue
                    b_id = vals.get('barber_id') or record.barber_id.id
                    br_id = vals.get('branch_id') or record.branch_id.id
                    sv_id = vals.get('service_id') or record.service_id.id
                    s_time = vals.get('service_time') or record.service_time
                    if b_id and s_time:
                        self._validate_slot_rules(
                            barber_id=b_id,
                            branch_id=br_id,
                            service_id=sv_id,
                            service_time=s_time,
                            exclude_ids=[record.id],
                            check_advance=False,
                            check_schedule=not self.env.context.get('install_mode'),
                        )
        return super().write(vals)

    def unlink(self):
        for record in self:
            if record.reservation_status not in ('SelectingSlot', 'Cancelled'):
                raise UserError(_("Active reservation %s cannot be deleted. Please cancel it first.") % record.name)
        return super().unlink()

    def action_lock_slot(self):
        for record in self:
            if record.reservation_status != 'SelectingSlot':
                raise UserError(_("Slot locking can only be performed when the reservation is in 'Selecting Slot' status."))
            record.write({
                'reservation_status': 'Locked',
                'locked_at': fields.Datetime.now(),
            })
        return True

    def action_confirm(self, log_audit=True):
        for record in self:
            if record.reservation_status not in ('SelectingSlot', 'Locked', 'Rescheduled'):
                raise UserError(_("Reservation can only be confirmed from Selecting Slot, Locked, or Rescheduled states."))
            prev_status = record.reservation_status
            record.write({'reservation_status': 'Confirmed'})
            if log_audit and 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='create_booking',
                    model_name='brocode.reservation',
                    record_ref=record.name,
                    details=f"Reservation confirmed for customer {record.customer_id.name} on {record.service_time} (Barber: {record.barber_id.name}, Branch: {record.branch_id.name})",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                    old_value=f"status={prev_status}",
                    new_value="status=Confirmed",
                )
        return True

    def action_start_service(self):
        for record in self:
            if record.reservation_status not in ('Confirmed', 'Rescheduled'):
                raise UserError(_("Service can only be started for Confirmed or Rescheduled reservations."))
            record.write({'reservation_status': 'InService'})
        return True

    def action_complete(self):
        for record in self:
            if record.reservation_status != 'InService':
                raise UserError(_("Service can only be marked as Completed from In Service state."))
            record.write({'reservation_status': 'Completed'})
        return True

    def action_cancel(self, log_audit=True):
        for record in self:
            if record.reservation_status in ('Completed', 'Cancelled'):
                raise UserError(_("Completed or already cancelled reservations cannot be cancelled."))
            if not record.cancellation_reason or not record.cancellation_reason.strip():
                raise ValidationError(_("Cancellation reason is required before cancelling a reservation (FR-03)."))
            prev_status = record.reservation_status
            record.write({'reservation_status': 'Cancelled'})
            if log_audit and 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='cancel_booking',
                    model_name='brocode.reservation',
                    record_ref=record.name,
                    details=f"Reservation cancelled. Reason: {record.cancellation_reason.strip()}",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                    old_value=f"status={prev_status}",
                    new_value="status=Cancelled",
                )
        return True

    def _get_policy(self):
        if 'brocode.system.config' in self.env:
            return self.env['brocode.system.config'].get_config()
        return {
            'min_booking_advance_hours': MIN_BOOKING_ADVANCE_HOURS,
            'slot_lock_duration_minutes': LOCK_DURATION_MINUTES,
            'max_reschedule_allowed': MAX_RESCHEDULE_ALLOWED,
        }

    @api.model
    def action_release_expired_locks(self):
        policy = self._get_policy()
        lock_minutes = policy['slot_lock_duration_minutes']
        now_dt = fields.Datetime.now()
        locked_records = self.sudo().search([('reservation_status', '=', 'Locked')])
        expired_count = 0
        for rec in locked_records:
            if self._is_lock_expired(rec, now_dt, lock_minutes):
                rec.write({
                    'reservation_status': 'Cancelled',
                    'cancellation_reason': f'Slot lock expired automatically after {lock_minutes}-minute timeout (FR-01).',
                })
                expired_count += 1
        return expired_count

    @api.model
    def action_mark_overdue_no_show(self):
        cutoff = fields.Datetime.now() - timedelta(minutes=NOSHOW_GRACE_MINUTES)
        overdue = self.sudo().search([
            ('reservation_status', 'in', ['Confirmed', 'Rescheduled']),
            ('service_time', '<=', cutoff),
        ])
        for rec in overdue:
            prev_status = rec.reservation_status
            rec.write({'reservation_status': 'NoShow'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='general_audit',
                    model_name='brocode.reservation',
                    record_ref=rec.name,
                    details=f"Reservation automatically marked NoShow after exceeding {NOSHOW_GRACE_MINUTES}-minute arrival tolerance.",
                    res_id=rec.id,
                    branch_id=rec.branch_id.id,
                    old_value=f"status={prev_status}",
                    new_value="status=NoShow",
                )
        return len(overdue)

    def action_no_show(self):
        for record in self:
            if record.reservation_status not in ('Confirmed', 'Rescheduled'):
                raise UserError(_("No Show status is only applicable to Confirmed or Rescheduled reservations."))
            record.write({'reservation_status': 'NoShow'})
        return True

    @api.model
    def api_lock_slot(self, customer_name, phone_number, barber_id, branch_id, service_id, service_time_str):
        parsed_wib = None
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
            try:
                parsed_wib = datetime.strptime(str(service_time_str).strip(), fmt)
                break
            except (ValueError, TypeError):
                pass
        if not parsed_wib:
            raise ValidationError(_("Invalid service_time format (YYYY-MM-DD HH:MM:SS or YYYY-MM-DD HH:MM required)."))

        service_time = wib_to_utc(parsed_wib)

        barber = self.env['brocode.barber'].browse(int(barber_id))
        branch = self.env['brocode.branch'].browse(int(branch_id))
        service = self.env['brocode.service'].browse(int(service_id))
        if not barber.exists() or not branch.exists() or not service.exists():
            raise ValidationError(_("Invalid barber, branch, or service reference."))

        self.env.cr.execute("SELECT id FROM brocode_barber WHERE id = %s FOR UPDATE", [barber.id])
        self._validate_slot_rules(
            barber_id=barber.id,
            branch_id=branch.id,
            service_id=service.id,
            service_time=service_time,
            check_advance=True,
            check_schedule=True,
        )

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        cleaned_name = str(customer_name or '').strip()
        CustomerModel = self.env['brocode.customer']
        customer = CustomerModel.search([('phone_number', '=', cleaned_phone)], limit=1)
        if not customer:
            try:
                with self.env.cr.savepoint():
                    customer = CustomerModel.create({
                        'name': cleaned_name,
                        'phone_number': cleaned_phone,
                    })
            except Exception as exc:
                _logger.debug("Concurrent customer creation fallback: %s", exc)
                customer = CustomerModel.search([('phone_number', '=', cleaned_phone)], limit=1)
        if customer and cleaned_name and customer.name != cleaned_name:
            customer.write({'name': cleaned_name})

        return self.create({
            'customer_id': customer.id,
            'branch_id': branch.id,
            'barber_id': barber.id,
            'service_id': service.id,
            'service_time': service_time,
            'total_price': service.price,
            'reservation_status': 'Locked',
        })

    def reschedule_by_customer(self, new_time_str):
        self.ensure_one()
        if self.reservation_status not in ('Confirmed', 'Rescheduled'):
            raise ValidationError(_("Cannot reschedule reservation with status '%s'.") % self.reservation_status)

        policy = self._get_policy()
        max_reschedule = policy['max_reschedule_allowed']
        min_advance = policy['min_booking_advance_hours']
        now_dt = fields.Datetime.now()

        if self.reschedule_count >= max_reschedule:
            raise ValidationError(_("Batas toleransi penjadwalan ulang mandiri telah tercapai (maksimal %d kali per transaksi booking).") % max_reschedule)

        if self.service_time < now_dt + timedelta(hours=min_advance):
            raise ValidationError(_("Rescheduling is only allowed at least %d hours before the current scheduled service time.") % min_advance)

        parsed_wib = None
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
            try:
                parsed_wib = datetime.strptime(str(new_time_str).strip(), fmt)
                break
            except (ValueError, TypeError):
                pass
        if not parsed_wib:
            raise ValidationError(_("Invalid new_service_time format (YYYY-MM-DD HH:MM:SS or YYYY-MM-DD HH:MM required)."))

        new_service_time = wib_to_utc(parsed_wib)

        if new_service_time < now_dt + timedelta(hours=min_advance):
            raise ValidationError(_("The replacement schedule must be at least %d hours from now.") % min_advance)

        self.env.cr.execute("SELECT id FROM brocode_barber WHERE id = %s FOR UPDATE", [self.barber_id.id])
        self._validate_slot_rules(
            barber_id=self.barber_id.id,
            branch_id=self.branch_id.id,
            service_id=self.service_id.id,
            service_time=new_service_time,
            exclude_ids=[self.id],
            check_advance=True,
            check_schedule=True,
        )

        old_time = self.service_time
        self.write({
            'service_time': new_service_time,
            'reservation_status': 'Rescheduled',
            'reschedule_count': self.reschedule_count + 1,
            'is_impacted': False,
            'impact_reason': False,
        })

        if 'brocode.audit.log' in self.env:
            old_wib = utc_to_wib(old_time)
            new_wib = utc_to_wib(new_service_time)
            self.env['brocode.audit.log'].log_event(
                action_type='reschedule_booking',
                model_name='brocode.reservation',
                record_ref=self.name,
                details=f"Reservation rescheduled from {old_wib} WIB to {new_wib} WIB (Attempt #{self.reschedule_count})",
                res_id=self.id,
                branch_id=self.branch_id.id,
                old_value=f"service_time={old_wib} WIB",
                new_value=f"service_time={new_wib} WIB",
            )
        return True

    def action_reschedule_or_reassign(self, new_service_time=None, new_barber_id=None, notes=None):
        self.ensure_one()
        if self.reservation_status not in ('Confirmed', 'Rescheduled', 'Locked'):
            raise UserError(_("Only active reservations (Locked, Confirmed, or Rescheduled) can be rescheduled or reassigned."))

        target_barber = self.env['brocode.barber'].browse(int(new_barber_id)) if new_barber_id else self.barber_id
        if not target_barber.exists():
            raise ValidationError(_("Replacement barber does not exist."))
        if target_barber.branch_id != self.branch_id:
            raise ValidationError(_("Replacement barber (%s) must belong to branch %s.") % (target_barber.name, self.branch_id.name))

        target_time = new_service_time or self.service_time
        self.env.cr.execute("SELECT id FROM brocode_barber WHERE id = %s FOR UPDATE", [target_barber.id])
        self._validate_slot_rules(
            barber_id=target_barber.id,
            branch_id=self.branch_id.id,
            service_id=self.service_id.id,
            service_time=target_time,
            exclude_ids=[self.id],
            check_advance=False,
            check_schedule=True,
        )

        old_barber_name = self.barber_id.name
        old_time = self.service_time
        self.write({
            'barber_id': target_barber.id,
            'service_time': target_time,
            'reservation_status': 'Rescheduled',
            'reschedule_count': self.reschedule_count + 1,
            'is_impacted': False,
            'impact_reason': False,
        })
        if 'brocode.audit.log' in self.env:
            old_wib = utc_to_wib(old_time)
            target_wib = utc_to_wib(target_time)
            self.env['brocode.audit.log'].log_event(
                action_type='reschedule_booking',
                model_name='brocode.reservation',
                record_ref=self.name,
                details=f"Staff rescheduled/reassigned reservation: Barber {old_barber_name} -> {target_barber.name}, Time {old_wib} WIB -> {target_wib} WIB. Notes: {notes or 'N/A'}",
                res_id=self.id,
                branch_id=self.branch_id.id,
                old_value=f"barber={old_barber_name}, service_time={old_wib} WIB",
                new_value=f"barber={target_barber.name}, service_time={target_wib} WIB",
            )
        return True

    def action_open_reschedule_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reschedule / Re-assign Reservation'),
            'res_model': 'brocode.reservation.reschedule.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_reservation_id': self.id,
                'default_branch_id': self.branch_id.id,
                'default_new_barber_id': self.barber_id.id,
                'default_new_service_time': self.service_time,
            },
        }

    def cancel_by_customer(self, reason):
        self.ensure_one()
        if not reason or not str(reason).strip():
            raise ValidationError(_("Cancellation reason is required (FR-03)."))
        if self.reservation_status in ('Completed', 'Cancelled'):
            raise ValidationError(_("Reservation is already '%s' and cannot be cancelled.") % self.reservation_status)

        policy = self._get_policy()
        min_advance = policy['min_booking_advance_hours']
        if self.service_time < fields.Datetime.now() + timedelta(hours=min_advance):
            raise ValidationError(_("Self-service cancellation is only permitted at least %d hours before the service schedule.") % min_advance)

        cleaned_reason = str(reason).strip()
        prev_status = self.reservation_status
        self.write({'cancellation_reason': cleaned_reason})
        self.action_cancel(log_audit=False)

        if 'brocode.audit.log' in self.env:
            self.env['brocode.audit.log'].log_event(
                action_type='cancel_booking',
                model_name='brocode.reservation',
                record_ref=self.name,
                details=f"Reservation cancelled by customer. Reason: {cleaned_reason}",
                res_id=self.id,
                branch_id=self.branch_id.id,
                old_value=f"status={prev_status}",
                new_value="status=Cancelled",
            )
        return True


class ReservationRescheduleWizard(models.TransientModel):
    _name = 'brocode.reservation.reschedule.wizard'
    _description = 'Reschedule or Re-assign Reservation Wizard'

    reservation_id = fields.Many2one('brocode.reservation', string='Reservation', required=True, readonly=True)
    branch_id = fields.Many2one('brocode.branch', string='Branch', required=True, readonly=True)
    new_barber_id = fields.Many2one(
        'brocode.barber',
        string='Barber',
        required=True,
        domain="[('branch_id', '=', branch_id), ('is_active', '=', True)]",
    )
    new_service_time = fields.Datetime(string='New Service Time', required=True)
    notes = fields.Char(string='Reschedule / Re-assignment Notes')

    def action_confirm_reschedule(self):
        self.ensure_one()
        self.reservation_id.action_reschedule_or_reassign(
            new_service_time=self.new_service_time,
            new_barber_id=self.new_barber_id.id,
            notes=self.notes,
        )
        return {'type': 'ir.actions.act_window_close'}
