from datetime import datetime, timedelta
import logging
import re

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

MIN_BOOKING_ADVANCE_HOURS = 2
LOCK_DURATION_MINUTES = 5
MAX_RESCHEDULE_ALLOWED = 1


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
            WHERE reservation_status IN ('SelectingSlot', 'Locked', 'Confirmed', 'InService');
        """)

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
        service_times = list({v.get('service_time') for v in vals_list if v.get('service_time')})
        if barber_ids and service_times:
            self.env.cr.execute("SELECT id FROM brocode_barber WHERE id IN %s FOR UPDATE", [tuple(barber_ids)])
            colliding = self.search([
                ('barber_id', 'in', barber_ids),
                ('service_time', 'in', service_times),
                ('reservation_status', 'in', ['SelectingSlot', 'Locked', 'Confirmed', 'InService']),
            ])
            colliding_slots = {(r.barber_id.id, r.service_time) for r in colliding}
        else:
            colliding_slots = set()

        seen_slots = set()
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('brocode.reservation') or _('BC-BOOKING')
            barber_id = vals.get('barber_id')
            service_time = vals.get('service_time')
            if barber_id and service_time:
                slot_key = (barber_id, service_time)
                if slot_key in colliding_slots or slot_key in seen_slots:
                    raise ValidationError(_("Collision detected! Time slot %s for this barber is already locked or booked.") % service_time)
                seen_slots.add(slot_key)
        return super().create(vals_list)

    def write(self, vals):
        if 'service_time' in vals or 'barber_id' in vals:
            target_barber_ids = list({vals.get('barber_id') or r.barber_id.id for r in self if (vals.get('barber_id') or r.barber_id.id)})
            target_times = list({vals.get('service_time') or r.service_time for r in self if (vals.get('service_time') or r.service_time)})
            if target_barber_ids and target_times:
                self.env.cr.execute("SELECT id FROM brocode_barber WHERE id IN %s FOR UPDATE", [tuple(target_barber_ids)])
                colliding = self.search([
                    ('id', 'not in', self.ids),
                    ('barber_id', 'in', target_barber_ids),
                    ('service_time', 'in', target_times),
                    ('reservation_status', 'in', ['SelectingSlot', 'Locked', 'Confirmed', 'InService']),
                ])
                colliding_set = {(c.barber_id.id, c.service_time) for c in colliding}
                for record in self:
                    b_id = vals.get('barber_id') or record.barber_id.id
                    s_time = vals.get('service_time') or record.service_time
                    if (b_id, s_time) in colliding_set:
                        raise ValidationError(_("Collision detected! The requested replacement slot is already booked."))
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
            record.write({'reservation_status': 'Locked'})
        return True

    def action_confirm(self):
        for record in self:
            if record.reservation_status not in ('SelectingSlot', 'Locked', 'Rescheduled'):
                raise UserError(_("Reservation can only be confirmed from Selecting Slot, Locked, or Rescheduled states."))
            prev_status = record.reservation_status
            record.write({'reservation_status': 'Confirmed'})
            if 'brocode.audit.log' in self.env:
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
            if record.reservation_status != 'Confirmed':
                raise UserError(_("Service can only be started for Confirmed reservations."))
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
            prev_status = record.reservation_status
            record.write({'reservation_status': 'Cancelled'})
            if log_audit and 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='cancel_booking',
                    model_name='brocode.reservation',
                    record_ref=record.name,
                    details=f"Reservation cancelled. Reason: {record.cancellation_reason or 'Cancelled via system'}",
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
        cutoff = fields.Datetime.now() - timedelta(minutes=lock_minutes)
        expired = self.sudo().search([
            ('reservation_status', '=', 'Locked'),
            ('write_date', '<=', cutoff),
        ])
        for rec in expired:
            rec.write({
                'reservation_status': 'Cancelled',
                'cancellation_reason': f'Slot lock expired automatically after {lock_minutes}-minute timeout (FR-01).',
            })
        return len(expired)

    def action_no_show(self):
        for record in self:
            if record.reservation_status != 'Confirmed':
                raise UserError(_("No Show status is only applicable to Confirmed reservations."))
            record.write({'reservation_status': 'NoShow'})
        return True

    @api.model
    def api_lock_slot(self, customer_name, phone_number, barber_id, branch_id, service_id, service_time_str):
        service_time = None
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
            try:
                service_time = datetime.strptime(str(service_time_str).strip(), fmt)
                break
            except (ValueError, TypeError):
                pass
        if not service_time:
            raise ValidationError(_("Invalid service_time format (YYYY-MM-DD HH:MM:SS or YYYY-MM-DD HH:MM required)."))

        policy = self._get_policy()
        min_advance = policy['min_booking_advance_hours']
        if service_time < datetime.now() + timedelta(hours=min_advance):
            raise ValidationError(_("Reservations must be booked at least %d hours in advance.") % min_advance)

        barber = self.env['brocode.barber'].browse(int(barber_id))
        branch = self.env['brocode.branch'].browse(int(branch_id))
        service = self.env['brocode.service'].browse(int(service_id))
        if not barber.exists() or not branch.exists() or not service.exists():
            raise ValidationError(_("Invalid barber, branch, or service reference."))

        self.env.cr.execute("SELECT id FROM brocode_barber WHERE id = %s FOR UPDATE", [barber.id])
        collision = self.search([
            ('barber_id', '=', barber.id),
            ('service_time', '=', service_time),
            ('reservation_status', 'in', ['SelectingSlot', 'Locked', 'Confirmed', 'InService']),
        ], limit=1)
        if collision:
            raise ValidationError(_("This time slot is currently locked or already reserved by another customer."))

        cleaned_phone = re.sub(r'[\s\-+]', '', phone_number)
        CustomerModel = self.env['brocode.customer']
        customer = CustomerModel.search([('phone_number', '=', cleaned_phone)], limit=1)
        if not customer:
            try:
                with self.env.cr.savepoint():
                    customer = CustomerModel.create({
                        'name': customer_name,
                        'phone_number': cleaned_phone,
                    })
            except Exception as exc:
                _logger.debug("Concurrent customer creation fallback: %s", exc)
                customer = CustomerModel.search([('phone_number', '=', cleaned_phone)], limit=1)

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
        if self.reservation_status != 'Confirmed':
            raise ValidationError(_("Cannot reschedule reservation with status '%s'.") % self.reservation_status)

        policy = self._get_policy()
        max_reschedule = policy['max_reschedule_allowed']
        min_advance = policy['min_booking_advance_hours']

        if self.reschedule_count >= max_reschedule:
            raise ValidationError(_("Batas toleransi penjadwalan ulang mandiri telah tercapai (maksimal %d kali per transaksi booking).") % max_reschedule)

        if self.service_time < datetime.now() + timedelta(hours=min_advance):
            raise ValidationError(_("Rescheduling is only allowed at least %d hours before the current scheduled service time.") % min_advance)

        new_service_time = None
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
            try:
                new_service_time = datetime.strptime(str(new_time_str).strip(), fmt)
                break
            except (ValueError, TypeError):
                pass
        if not new_service_time:
            raise ValidationError(_("Invalid new_service_time format (YYYY-MM-DD HH:MM:SS or YYYY-MM-DD HH:MM required)."))

        if new_service_time < datetime.now() + timedelta(hours=min_advance):
            raise ValidationError(_("The replacement schedule must be at least %d hours from now.") % min_advance)

        self.env.cr.execute("SELECT id FROM brocode_barber WHERE id = %s FOR UPDATE", [self.barber_id.id])
        collision = self.search([
            ('id', '!=', self.id),
            ('barber_id', '=', self.barber_id.id),
            ('service_time', '=', new_service_time),
            ('reservation_status', 'in', ['SelectingSlot', 'Locked', 'Confirmed', 'InService']),
        ], limit=1)
        if collision:
            raise ValidationError(_("The selected replacement slot is already occupied. Please select another slot."))

        old_time = self.service_time
        self.write({
            'service_time': new_service_time,
            'reservation_status': 'Rescheduled',
            'reschedule_count': self.reschedule_count + 1,
        })
        self.action_confirm()

        if 'brocode.audit.log' in self.env:
            self.env['brocode.audit.log'].log_event(
                action_type='reschedule_booking',
                model_name='brocode.reservation',
                record_ref=self.name,
                details=f"Reservation rescheduled from {old_time} to {new_service_time} (Attempt #{self.reschedule_count})",
                res_id=self.id,
                branch_id=self.branch_id.id,
            )
        return True

    def cancel_by_customer(self, reason):
        self.ensure_one()
        if self.reservation_status in ('Completed', 'Cancelled'):
            raise ValidationError(_("Reservation is already '%s' and cannot be cancelled.") % self.reservation_status)

        policy = self._get_policy()
        min_advance = policy['min_booking_advance_hours']
        if self.service_time < datetime.now() + timedelta(hours=min_advance):
            raise ValidationError(_("Self-service cancellation is only permitted at least %d hours before the service schedule.") % min_advance)

        self.write({'cancellation_reason': reason})
        self.action_cancel(log_audit=False)

        if 'brocode.audit.log' in self.env:
            self.env['brocode.audit.log'].log_event(
                action_type='cancel_booking',
                model_name='brocode.reservation',
                record_ref=self.name,
                details=f"Reservation cancelled by customer. Reason: {reason}",
                res_id=self.id,
                branch_id=self.branch_id.id,
            )
        return True
