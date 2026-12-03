from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class MeetingAgenda(models.Model):
    _name = 'brocode.meeting.agenda'
    _description = 'Management Meeting Agenda and Minutes'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'meeting_date desc, id desc'
    _rec_name = 'title'

    code = fields.Char(
        string='Agenda Reference',
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        index=True,
    )
    title = fields.Char(string='Meeting Title', required=True, tracking=True, index=True)
    meeting_date = fields.Date(string='Meeting Date', required=True, default=fields.Date.context_today, tracking=True, index=True)
    location = fields.Char(
        string='Location / Meeting Link',
        default='Ruang Rapat Kantor Pusat Brocode / Google Meet',
        tracking=True,
    )
    chaired_by = fields.Many2one(
        comodel_name='res.users',
        string='Chaired By',
        default=lambda self: self.env.user,
        tracking=True,
    )
    attendees = fields.Char(string='Attendees List', required=True)
    summary = fields.Text(string='Meeting Minutes & Decisions Summary', required=True)
    status = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('scheduled', 'Scheduled'),
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
            ('cancelled', 'Cancelled'),
        ],
        string='Meeting Status',
        default='draft',
        required=True,
        tracking=True,
        index=True,
    )
    locked_at = fields.Datetime(string='Minutes Locked At', readonly=True, tracking=True)
    action_item_ids = fields.One2many(
        comodel_name='brocode.action.item',
        inverse_name='meeting_id',
        string='Action Items',
    )
    action_item_count = fields.Integer(
        string='Action Items Count',
        compute='_compute_action_item_count',
    )

    @api.model_create_multi
    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
        for vals in vals_list:
            if not vals.get('code') or vals.get('code') == _('New'):
                vals['code'] = self.env['ir.sequence'].next_by_code('brocode.meeting.agenda') or _('AGD-NEW')
        return super().create(vals_list)

    def _compute_action_item_count(self):
        ActionItemModel = self.env['brocode.action.item']
        groups = ActionItemModel._read_group(
            [('meeting_id', 'in', self.ids)],
            ['meeting_id'],
            ['__count']
        )
        count_map = {meeting.id: count for meeting, count in groups}
        for record in self:
            record.action_item_count = count_map.get(record.id, 0)

    def action_view_action_items(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Action Items - %s') % self.title,
            'res_model': 'brocode.action.item',
            'view_mode': 'kanban,list,form',
            'domain': [('meeting_id', '=', self.id)],
            'context': {'default_meeting_id': self.id},
        }

    def _load_records_write(self, values):
        editable = self.filtered(lambda r: r.status != 'completed')
        if editable:
            return super(MeetingAgenda, editable)._load_records_write(values)
        return True

    def write(self, vals):
        for record in self:
            if record.status == 'completed':
                raise UserError(_("Finalized meeting minutes are immutable and cannot be modified."))
        return super().write(vals)

    def unlink(self):
        for record in self:
            if record.status == 'completed':
                raise UserError(_("Finalized meeting minutes are immutable and cannot be deleted."))
        return super().unlink()

    def action_schedule(self):
        today = fields.Date.context_today(self)
        for record in self:
            if record.meeting_date and record.meeting_date < today:
                raise ValidationError(_("Meeting agenda date (%s) cannot be earlier than today (%s).") % (record.meeting_date, today))
            record.write({'status': 'scheduled'})
        return True

    def action_start_meeting(self):
        for record in self:
            if record.status != 'scheduled':
                raise UserError(_("Only scheduled meetings can be started."))
            record.write({'status': 'in_progress'})
        return True

    def action_complete(self):
        for record in self:
            record.write({
                'status': 'completed',
                'locked_at': fields.Datetime.now(),
            })
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='meeting_completed',
                    model_name='brocode.meeting.agenda',
                    record_ref=record.code or record.title,
                    details=f"Meeting minutes and decisions finalized by {self.env.user.name}. Action items count: {record.action_item_count}",
                    res_id=record.id,
                    old_value="status=scheduled/in_progress",
                    new_value="status=completed (locked)",
                )
        return True

    @api.model
    def create_agenda(self, title, meeting_date, attendees, summary='', location=None):
        today = fields.Date.context_today(self)
        if meeting_date and meeting_date < today:
            raise ValidationError(_("Meeting agenda date cannot be earlier than today."))
        vals = {
            'title': title,
            'meeting_date': meeting_date,
            'attendees': attendees,
            'summary': summary or _('Initial agenda'),
            'status': 'scheduled',
            'chaired_by': self.env.user.id,
        }
        if location:
            vals['location'] = location
        return self.create(vals)

    @api.model
    def createAgenda(self, title, meeting_date, attendees, summary='', location=None):
        return self.create_agenda(title, meeting_date, attendees, summary=summary, location=location)

    @api.model
    def action_check_minutes_sla_24h(self):
        cutoff_date = fields.Date.context_today(self) - timedelta(days=1)
        overdue_meetings = self.sudo().search([
            ('status', 'in', ['scheduled', 'in_progress']),
            ('meeting_date', '<=', cutoff_date),
        ])
        for meeting in overdue_meetings:
            msg = _(
                "SLA Warning (FR-14): Meeting minutes for %s (%s) have not been finalized and locked within 24 hours."
            ) % (meeting.code or meeting.title, meeting.meeting_date)
            meeting.message_post(body=msg)
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='general_audit',
                    model_name='brocode.meeting.agenda',
                    record_ref=meeting.code or meeting.title,
                    details=msg,
                    res_id=meeting.id,
                )
        return len(overdue_meetings)

    def close_meeting(self):
        return self.action_complete()

    def closeMeeting(self):
        return self.close_meeting()

    def record_minutes(self, notes):
        for record in self:
            record.write({'summary': notes})
        return True

    def recordMinutes(self, notes):
        return self.record_minutes(notes)

    def action_cancel(self):
        for record in self:
            record.write({'status': 'cancelled'})
        return True


class ActionItem(models.Model):
    _name = 'brocode.action.item'
    _description = 'Meeting Follow-up Action Item'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'deadline asc, id desc'
    _rec_name = 'task_description'

    code = fields.Char(
        string='Task Code',
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        index=True,
    )
    meeting_id = fields.Many2one(
        comodel_name='brocode.meeting.agenda',
        string='Meeting Agenda',
        required=True,
        ondelete='cascade',
        index=True,
    )
    assigned_to = fields.Many2one(
        comodel_name='res.users',
        string='Person in Charge (PIC)',
        required=True,
        tracking=True,
        index=True,
    )
    task_description = fields.Text(string='Task Description', required=True)
    deadline = fields.Date(string='Completion Deadline', required=True, tracking=True, index=True)
    priority = fields.Selection(
        selection=[
            ('low', 'Low'),
            ('medium', 'Medium'),
            ('high', 'High'),
        ],
        string='Priority',
        default='medium',
        tracking=True,
    )
    progress_percent = fields.Integer(string='Progress (%)', default=0, tracking=True)
    status = fields.Selection(
        selection=[
            ('Assigned', 'Assigned'),
            ('InProgress', 'In Progress'),
            ('Overdue', 'Overdue'),
            ('UnderReview', 'Under Review'),
            ('Done', 'Done'),
        ],
        string='Task Status',
        default='Assigned',
        required=True,
        tracking=True,
        index=True,
    )
    completion_proof = fields.Binary(string='Completion Proof Document', attachment=True)
    completion_proof_filename = fields.Char(string='Proof Filename')
    completion_notes = fields.Text(string='Completion Remarks', tracking=True)
    evaluation_notes = fields.Text(string='Management Evaluation Notes', tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
        for vals in vals_list:
            if not vals.get('code') or vals.get('code') == _('New'):
                vals['code'] = self.env['ir.sequence'].next_by_code('brocode.action.item') or _('TASK-NEW')
        return super().create(vals_list)

    @api.constrains('deadline', 'meeting_id')
    def _check_deadline(self):
        for record in self:
            if record.meeting_id and record.deadline and record.deadline < record.meeting_id.meeting_date:
                raise ValidationError(_("Action item deadline cannot precede the meeting date."))

    def action_start(self):
        for record in self:
            if record.status not in ('Assigned', 'Overdue'):
                raise UserError(_("Only assigned or overdue tasks can be marked as In Progress."))
            record.write({'status': 'InProgress'})
        return True

    def action_start_progress(self):
        return self.action_start()

    def assign_task(self, pic_id, deadline):
        for record in self:
            record.write({
                'assigned_to': int(pic_id),
                'deadline': deadline,
                'status': 'Assigned',
            })
            record.message_post(body=_("Task %s assigned to PIC (User #%s) with deadline %s.") % (record.code or record.id, pic_id, deadline))
        return True

    def assignTask(self, pic_id, deadline):
        return self.assign_task(pic_id, deadline)

    def check_overdue_status(self):
        today = fields.Date.context_today(self)
        for record in self:
            if record.deadline and record.deadline < today and record.status in ('Assigned', 'InProgress'):
                prev_status = record.status
                record.write({'status': 'Overdue'})
                msg = _("ESCALATION (FR-15 Overdue): Action item %s assigned to %s has passed deadline (%s).") % (
                    record.code or record.id,
                    record.assigned_to.name if record.assigned_to else 'Unassigned',
                    record.deadline,
                )
                record.message_post(body=msg)
                if 'brocode.audit.log' in self.env:
                    self.env['brocode.audit.log'].log_event(
                        action_type='general_audit',
                        model_name='brocode.action.item',
                        record_ref=record.code or str(record.id),
                        details=msg,
                        res_id=record.id,
                        old_value=f"status={prev_status}",
                        new_value="status=Overdue",
                    )
        return True

    @api.model
    def action_send_deadline_reminders(self):
        tomorrow = fields.Date.context_today(self) + timedelta(days=1)
        due_soon = self.sudo().search([
            ('status', 'in', ['Assigned', 'InProgress']),
            ('deadline', '=', tomorrow),
        ])
        for task in due_soon:
            task.message_post(body=_(
                "REMINDER (FR-15): Action item %s is due tomorrow (%s). Please submit completion proof on time."
            ) % (task.code or task.id, task.deadline))
        return len(due_soon)

    def checkOverdueStatus(self):
        return self.check_overdue_status()

    def submit_task_result(self, proof=None, notes=None):
        vals: dict[str, object] = {}
        if proof:
            vals['completion_proof'] = proof
        if notes:
            vals['completion_notes'] = notes
        if vals:
            self.write(vals)
        return self.action_submit_review()

    def submitTaskResult(self, proof=None, notes=None):
        return self.submit_task_result(proof, notes)

    def action_submit_review(self):
        for record in self:
            if not record.completion_proof and not record.completion_notes:
                raise UserError(_("Please provide a completion proof or remarks before submitting for review."))
            record.write({'status': 'UnderReview', 'progress_percent': 90})
        return True

    def _check_management_authorization(self):
        user = self.env.user
        if hasattr(user, 'has_group'):
            if not (user.has_group('brocode_barbershop.group_brocode_gm') or user.has_group('brocode_barbershop.group_brocode_owner') or user.has_group('base.group_system')):
                raise UserError(_("Access Denied (FR-15): Only General Manager or Owner can evaluate or close action items."))

    def evaluate_task(self, is_approved=True, notes=None):
        self._check_management_authorization()
        for record in self:
            if is_approved:
                if notes:
                    record.write({'evaluation_notes': notes})
                record.action_close()
            else:
                rev_note = notes or 'Please revise'
                record.write({
                    'status': 'InProgress',
                    'evaluation_notes': rev_note,
                    'completion_notes': (record.completion_notes or '') + f"\nRevision requested: {rev_note}",
                })
        return True

    def evaluateTask(self, is_approved=True, notes=None):
        return self.evaluate_task(is_approved, notes)

    def action_request_revision(self):
        self._check_management_authorization()
        for record in self:
            if record.status != 'UnderReview':
                raise UserError(_("Only tasks under review can be returned for revision."))
            record.evaluate_task(is_approved=False, notes=record.evaluation_notes or record.completion_notes or _('Please revise task deliverables.'))
        return True

    def action_close(self):
        self._check_management_authorization()
        if self.ids:
            self.env.cr.execute("SELECT id FROM brocode_action_item WHERE id IN %s FOR UPDATE", [tuple(self.ids)])
        for record in self:
            if record.status != 'UnderReview':
                raise UserError(_("Only tasks under review can be officially approved and marked as Done."))
            record.write({'status': 'Done', 'progress_percent': 100})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='action_item_done',
                    model_name='brocode.action.item',
                    record_ref=record.code or record.meeting_id.title,
                    details=f"Action item closed and marked Done: {record.task_description[:80]} (PIC: {record.assigned_to.name})",
                    res_id=record.id,
                    old_value="status=UnderReview",
                    new_value="status=Done",
                )
        return True
