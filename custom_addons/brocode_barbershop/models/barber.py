from datetime import datetime, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from .reservation import ACTIVE_RESERVATION_STATUSES, wib_to_utc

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
                ('reservation_status', 'in', list(ACTIVE_RESERVATION_STATUSES))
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

    def get_available_slots(self, target_date, service_duration_minutes=None):
        self.ensure_one()
        schedules = self.env['brocode.barber.schedule'].search([
            ('barber_id', '=', self.id),
            ('schedule_date', '=', target_date),
            ('availability_status', '=', 'available'),
        ])
        if not schedules:
            return []

        day_start = wib_to_utc(datetime.combine(target_date, datetime.min.time()))
        day_end = wib_to_utc(datetime.combine(target_date, datetime.max.time()))
        existing_reservations = self.env['brocode.reservation'].search([
            ('barber_id', '=', self.id),
            ('service_time', '>=', day_start),
            ('service_time', '<=', day_end),
            ('reservation_status', 'in', list(ACTIVE_RESERVATION_STATUSES)),
        ])

        lock_minutes = 5
        slot_minutes = int(service_duration_minutes) if service_duration_minutes else 45
        if 'brocode.system.config' in self.env:
            cfg = self.env['brocode.system.config'].get_config()
            lock_minutes = cfg.get('slot_lock_duration_minutes') or 5
            if not service_duration_minutes:
                slot_minutes = cfg.get('slot_duration_minutes') or 45

        now_dt = fields.Datetime.now()
        occupied_intervals = []
        for res in existing_reservations:
            if res.reservation_status == 'Locked':
                lock_ref = getattr(res, 'locked_at', None) or getattr(res, 'write_date', None)
                if lock_ref and lock_ref <= now_dt - timedelta(minutes=lock_minutes):
                    continue
            res_duration = res.service_id.duration_minutes if res.service_id and res.service_id.duration_minutes else 45
            res_end = getattr(res, 'service_end_time', None) or (res.service_time + timedelta(minutes=res_duration))
            occupied_intervals.append((res.service_time, res_end))

        slot_hours = slot_minutes / 60.0
        available_slots = []
        for schedule in schedules:
            current_hour = schedule.start_time
            while current_hour + slot_hours <= schedule.end_time:
                slot_hour = int(current_hour)
                slot_minute = int(round((current_hour % 1) * 60))
                slot_start_wib = datetime.combine(target_date, datetime.min.time()).replace(hour=slot_hour, minute=slot_minute)
                slot_start_utc = wib_to_utc(slot_start_wib)
                slot_end_utc = slot_start_utc + timedelta(minutes=slot_minutes)
                is_occupied = any(
                    occ_start < slot_end_utc and occ_end > slot_start_utc
                    for occ_start, occ_end in occupied_intervals
                )
                if not is_occupied:
                    time_str = f"{slot_hour:02d}:{slot_minute:02d}"
                    available_slots.append({
                        "time": time_str,
                        "datetime": f"{target_date} {time_str}:00",
                        "status": "available",
                    })
                current_hour += slot_hours
        return available_slots

    def report_absence(self, target_date, reason, proof=None, proof_filename=None):
        self.ensure_one()
        schedules = self.env['brocode.barber.schedule'].search([
            ('barber_id', '=', self.id),
            ('schedule_date', '=', target_date),
        ])
        vals = {'absence_reason': reason}
        if proof:
            vals['absence_proof'] = proof
        if proof_filename:
            vals['absence_proof_filename'] = proof_filename
        if schedules:
            schedules.write(vals)
            schedules.action_mark_on_leave()
            return schedules
        vals.update({
            'barber_id': self.id,
            'branch_id': self.branch_id.id,
            'schedule_date': target_date,
            'start_time': 10.0,
            'end_time': 21.0,
            'availability_status': 'available',
        })
        sched = self.env['brocode.barber.schedule'].create(vals)
        sched.action_mark_on_leave()
        return sched

    def reportAbsence(self, target_date, reason, proof=None, proof_filename=None):
        return self.report_absence(target_date, reason, proof=proof, proof_filename=proof_filename)

    def update_active_status(self, status):
        self.write({'is_active': bool(status)})
        return True

    def updateActiveStatus(self, status):
        return self.update_active_status(status)
