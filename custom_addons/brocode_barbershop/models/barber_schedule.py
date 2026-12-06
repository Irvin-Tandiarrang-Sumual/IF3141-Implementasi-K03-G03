from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from .reservation import utc_to_wib, wib_to_utc

class BarberSchedule(models.Model):
    _name = 'brocode.barber.schedule'
    _description = 'Barber Daily Shift Schedule'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'schedule_date desc, start_time asc, id desc'
    _rec_name = 'display_name'

    barber_id = fields.Many2one(
        comodel_name='brocode.barber',
        string='Barber',
        required=True,
        index=True,
        tracking=True,
        ondelete='cascade',
    )
    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Branch',
        related='barber_id.branch_id',
        store=True,
        readonly=True,
        index=True,
    )
    schedule_date = fields.Date(
        string='Shift Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        index=True,
    )
    start_time = fields.Float(
        string='Start Time (Hour)',
        required=True,
        tracking=True,
    )
    end_time = fields.Float(
        string='End Time (Hour)',
        required=True,
        tracking=True,
    )
    availability_status = fields.Selection(
        selection=[
            ('available', 'Available'),
            ('booked', 'Booked'),
            ('off_duty', 'Off Duty'),
            ('on_leave', 'On Leave'),
        ],
        string='Availability Status',
        default='available',
        required=True,
        tracking=True,
        index=True,
    )
    absence_reason = fields.Char(string='Absence / Leave Reason', tracking=True)
    absence_proof = fields.Binary(string='Supporting Leave / Medical Proof', attachment=True)
    absence_proof_filename = fields.Char(string='Proof Filename')
    impacted_reservations_count = fields.Integer(
        string='Impacted Bookings Count',
        compute='_compute_impacted_reservations_count',
    )
    display_name = fields.Char(string='Schedule Label', compute='_compute_display_name', store=True)

    @api.depends('barber_id.name', 'schedule_date', 'start_time', 'end_time')
    def _compute_display_name(self):
        for record in self:
            barber_name = record.barber_id.name or _("Unknown Barber")
            date_str = str(record.schedule_date) if record.schedule_date else ''
            start_str = f"{int(record.start_time):02d}:{int((record.start_time % 1) * 60):02d}"
            end_str = f"{int(record.end_time):02d}:{int((record.end_time % 1) * 60):02d}"
            record.display_name = f"{barber_name} | {date_str} ({start_str} - {end_str})"

    def _compute_impacted_reservations_count(self):
        absent_records = self.filtered(lambda r: r.schedule_date and r.availability_status in ('off_duty', 'on_leave'))
        for record in (self - absent_records):
            record.impacted_reservations_count = 0

        if not absent_records:
            return

        ReservationModel = self.env['brocode.reservation']
        min_date = min(absent_records.mapped('schedule_date'))
        max_date = max(absent_records.mapped('schedule_date'))
        day_start = wib_to_utc(datetime.combine(min_date, datetime.min.time()))
        day_end = wib_to_utc(datetime.combine(max_date, datetime.max.time()))

        impacted_groups = ReservationModel._read_group(
            domain=[
                ('barber_id', 'in', absent_records.mapped('barber_id.id')),
                ('service_time', '>=', day_start),
                ('service_time', '<=', day_end),
                ('is_impacted', '=', True),
            ],
            groupby=['barber_id'],
            aggregates=['__count']
        )
        count_map = {barber.id: count for barber, count in impacted_groups}
        for record in absent_records:
            record.impacted_reservations_count = count_map.get(record.barber_id.id, 0)

    @api.constrains('availability_status', 'schedule_date')
    def _check_leave_not_in_past(self):
        today = fields.Date.context_today(self)
        for record in self:
            if record.availability_status == 'on_leave' and record.schedule_date and record.schedule_date < today:
                raise ValidationError(_("Leave / absence request date (%s) cannot be earlier than today (%s).") % (record.schedule_date, today))

    @api.constrains('start_time', 'end_time')
    def _check_time_range(self):
        for record in self:
            if record.start_time >= record.end_time:
                raise ValidationError(_("Shift start time (%s) must be earlier than end time (%s).") % (record.start_time, record.end_time))
            if record.start_time < 0.0 or record.end_time > 24.0:
                raise ValidationError(_("Shift hours must be within the 00:00 to 24:00 range."))

    @api.constrains('barber_id', 'schedule_date', 'start_time', 'end_time')
    def _check_no_overlapping_shifts(self):
        barber_ids = self.mapped('barber_id').ids
        dates = self.mapped('schedule_date')
        all_shifts = self.search([
            ('barber_id', 'in', barber_ids),
            ('schedule_date', 'in', dates),
        ])
        for record in self:
            overlapping_shifts = all_shifts.filtered(
                lambda s: s.id != record.id
                and s.barber_id == record.barber_id
                and s.schedule_date == record.schedule_date
                and s.start_time < record.end_time
                and s.end_time > record.start_time
            )
            if overlapping_shifts:
                raise ValidationError(_(
                    "Shift collision detected! Barber %s already has another shift scheduled on %s during this time window."
                ) % (record.barber_id.name, record.schedule_date))

    def _scan_and_flag_impacted_reservations(self):
        absent_records = self.filtered(lambda r: r.availability_status in ('off_duty', 'on_leave'))
        if not absent_records:
            return

        ReservationModel = self.env['brocode.reservation'].sudo()
        min_date = min(absent_records.mapped('schedule_date'))
        max_date = max(absent_records.mapped('schedule_date'))
        day_start = wib_to_utc(datetime.combine(min_date, datetime.min.time()))
        day_end = wib_to_utc(datetime.combine(max_date, datetime.max.time()))

        all_reservations = ReservationModel.search([
            ('barber_id', 'in', absent_records.mapped('barber_id.id')),
            ('service_time', '>=', day_start),
            ('service_time', '<=', day_end),
            ('reservation_status', 'in', ['SelectingSlot', 'Locked', 'Confirmed', 'Rescheduled']),
        ])

        for record in absent_records:
            record_day = record.schedule_date
            reservations = all_reservations.filtered(
                lambda res: res.barber_id == record.barber_id and utc_to_wib(res.service_time).date() == record_day
            )
            impacted = []
            for res in reservations:
                res_wib = utc_to_wib(res.service_time)
                res_hour = res_wib.hour + (res_wib.minute / 60.0)
                if record.start_time <= res_hour < record.end_time:
                    reason_text = _("Barber %s is %s on %s. Reason: %s") % (
                        record.barber_id.name,
                        record.availability_status,
                        record.schedule_date,
                        record.absence_reason or _("Unspecified")
                    )
                    res.write({
                        'is_impacted': True,
                        'impact_reason': reason_text,
                    })
                    res.message_post(body=_(
                        "URGENT (FR-06 Alert): Customer booking %s is impacted because barber %s is on leave/off duty. "
                        "Please contact the customer to reschedule or reassign."
                    ) % (res.name, record.barber_id.name))
                    impacted.append(res)

            if impacted:
                record.message_post(body=_(
                    "FR-06 Impact Scan: Flagged %d customer reservation(s) as impacted due to barber unavailability."
                ) % len(impacted))
                if 'brocode.audit.log' in self.env:
                    self.env['brocode.audit.log'].log_event(
                        action_type='barber_absence',
                        model_name='brocode.barber.schedule',
                        record_ref=record.display_name,
                        details=f"Barber {record.barber_id.name} absence recorded ({record.availability_status}). Flagged {len(impacted)} customer booking(s) as impacted.",
                        res_id=record.id,
                        branch_id=record.branch_id.id,
                    )

        branches_by_date: dict[object, set[int]] = {}
        for r in absent_records:
            if r.branch_id and r.branch_id.id and r.schedule_date:
                branches_by_date.setdefault(r.schedule_date, set()).add(r.branch_id.id)
        for sched_date, b_ids in branches_by_date.items():
            self.env['brocode.branch'].sudo().browse(list(b_ids)).action_check_daily_staffing_quota(target_date=sched_date)

    @api.model_create_multi
    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
        records = super().create(vals_list)
        absent_created = records.filtered(lambda r: r.availability_status in ('off_duty', 'on_leave'))
        if absent_created:
            absent_created._scan_and_flag_impacted_reservations()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'availability_status' in vals and vals['availability_status'] in ('off_duty', 'on_leave'):
            self._scan_and_flag_impacted_reservations()
        return res

    def action_mark_available(self):
        for record in self:
            record.write({'availability_status': 'available', 'absence_reason': False})
        return True

    def action_mark_on_leave(self):
        today = fields.Date.context_today(self)
        for record in self:
            if record.schedule_date and record.schedule_date < today:
                raise ValidationError(_("Leave / absence request date (%s) cannot be earlier than today (%s).") % (record.schedule_date, today))
            if not record.absence_reason or not record.absence_reason.strip():
                raise ValidationError(_("Absence reason is required when reporting sick or leave (FR-06)."))
            if not record.absence_proof:
                raise ValidationError(_("Supporting proof document (e.g. medical certificate) is required when reporting sick or leave (FR-06)."))
            record.write({'availability_status': 'on_leave'})
        return True

    def action_mark_off_duty(self):
        for record in self:
            record.write({'availability_status': 'off_duty'})
        return True

    def check_availability(self):
        self.ensure_one()
        return self.availability_status == 'available'

    def checkAvailability(self):
        return self.check_availability()

    def lock_schedule_slot(self):
        self.write({'availability_status': 'booked'})
        return True

    def lockScheduleSlot(self):
        return self.lock_schedule_slot()

    def release_schedule_slot(self):
        self.write({'availability_status': 'available'})
        return True

    def releaseScheduleSlot(self):
        return self.release_schedule_slot()

    def detect_impacted_bookings(self):
        self._scan_and_flag_impacted_reservations()
        return self.env['brocode.reservation'].search([
            ('barber_id', 'in', self.mapped('barber_id').ids),
            ('is_impacted', '=', True),
        ])

    def detectImpactedBookings(self):
        return self.detect_impacted_bookings()
