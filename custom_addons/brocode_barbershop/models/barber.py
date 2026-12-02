from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

DEFAULT_SLOT_DURATION_HOURS = 0.75


class Barber(models.Model):
    _name = 'brocode.barber'
    _description = 'Barber Professional Profile'
    _inherit = ['mail.thread']
    _order = 'name asc, id asc'
    _rec_name = 'name'

    user_id = fields.Many2one(
        comodel_name='res.users',
        string='System User Account',
        required=True,
        ondelete='restrict',
        index=True,
    )
    name = fields.Char(string='Barber Professional Name', required=True, tracking=True)
    specialization = fields.Selection(
        selection=[
            ('classic', 'Classic Cut'),
            ('fade', 'Fade Specialist'),
            ('beard', 'Beard Grooming'),
            ('treatment', 'Hair Treatment'),
        ],
        string='Specialization',
        default='classic',
        required=True,
        tracking=True,
    )
    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Assigned Branch',
        required=True,
        tracking=True,
        index=True,
    )
    is_active = fields.Boolean(
        string='Available for Service',
        default=True,
        tracking=True,
        index=True,
    )

    schedule_ids = fields.One2many(comodel_name='brocode.barber.schedule', inverse_name='barber_id', string='Schedules')
    reservation_ids = fields.One2many(comodel_name='brocode.reservation', inverse_name='barber_id', string='Reservations')

    _sql_constraints = [
        ('user_unique', 'unique(user_id)', 'A system user account can only be mapped to one barber profile!'),
    ]

    @api.constrains('is_active')
    def _check_active_reservations_on_deactivate(self):
        deactivating_barbers = self.filtered(lambda b: not b.is_active)
        if not deactivating_barbers:
            return
        active_counts = self.env['brocode.reservation']._read_group(
            domain=[
                ('barber_id', 'in', deactivating_barbers.ids),
                ('reservation_status', 'in', ['SelectingSlot', 'Locked', 'Confirmed', 'InService'])
            ],
            groupby=['barber_id'],
            aggregates=['__count']
        )
        res_map = {barber.id: count for barber, count in active_counts}
        for record in deactivating_barbers:
            count = res_map.get(record.id, 0)
            if count > 0:
                raise ValidationError(_(
                    "Barber %s has %d active reservations. Please complete or reschedule these reservations before deactivating the barber."
                ) % (record.name, count))

    def get_available_slots(self, target_date):
        self.ensure_one()
        schedules = self.env['brocode.barber.schedule'].search([
            ('barber_id', '=', self.id),
            ('schedule_date', '=', target_date),
            ('availability_status', '=', 'available'),
        ])
        if not schedules:
            return []

        day_start = datetime.combine(target_date, datetime.min.time())
        day_end = datetime.combine(target_date, datetime.max.time())
        existing_reservations = self.env['brocode.reservation'].search([
            ('barber_id', '=', self.id),
            ('service_time', '>=', day_start),
            ('service_time', '<=', day_end),
            ('reservation_status', 'in', ['SelectingSlot', 'Locked', 'Confirmed', 'InService']),
        ])
        occupied_times = {res.service_time.strftime('%H:%M') for res in existing_reservations}

        slot_hours = DEFAULT_SLOT_DURATION_HOURS
        if 'brocode.system.config' in self.env:
            cfg = self.env['brocode.system.config'].get_config()
            slot_hours = (cfg.get('slot_duration_minutes') or 45) / 60.0

        available_slots = []
        for schedule in schedules:
            current_hour = schedule.start_time
            while current_hour + slot_hours <= schedule.end_time:
                slot_hour = int(current_hour)
                slot_minute = int(round((current_hour % 1) * 60))
                time_str = f"{slot_hour:02d}:{slot_minute:02d}"
                if time_str not in occupied_times:
                    available_slots.append({
                        "time": time_str,
                        "datetime": f"{target_date} {time_str}:00",
                        "status": "available",
                    })
                current_hour += slot_hours
        return available_slots
