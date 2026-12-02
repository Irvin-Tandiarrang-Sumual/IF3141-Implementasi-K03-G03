from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class MeetingAgenda(models.Model):
    _name = 'brocode.meeting.agenda'
    _description = 'Management Meeting Agenda and Minutes'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'meeting_date desc, id desc'
    _rec_name = 'title'

    title = fields.Char(string='Meeting Title', required=True, tracking=True, index=True)
    meeting_date = fields.Date(string='Meeting Date', required=True, default=fields.Date.context_today, tracking=True, index=True)
    attendees = fields.Char(string='Attendees List', required=True)
    summary = fields.Text(string='Meeting Minutes & Decisions Summary', required=True)
    status = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('scheduled', 'Scheduled'),
            ('completed', 'Completed'),
            ('cancelled', 'Cancelled'),
        ],
        string='Meeting Status',
        default='draft',
        required=True,
        tracking=True,
        index=True,
    )
    action_item_ids = fields.One2many(
        comodel_name='brocode.action.item',
        inverse_name='meeting_id',
        string='Action Items',
    )
    action_item_count = fields.Integer(
        string='Action Items Count',
        compute='_compute_action_item_count',
    )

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
            if record.status == 'completed' and not ('status' in vals and len(vals) == 1):
                raise UserError(_("Finalized meeting minutes are immutable and cannot be modified."))
        return super().write(vals)

    def unlink(self):
        for record in self:
            if record.status == 'completed':
                raise UserError(_("Finalized meeting minutes are immutable and cannot be deleted."))
        return super().unlink()

    def action_schedule(self):
        for record in self:
            record.write({'status': 'scheduled'})
        return True

    def action_complete(self):
        for record in self:
            record.write({'status': 'completed'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='meeting_completed',
                    model_name='brocode.meeting.agenda',
                    record_ref=record.title,
                    details=f"Meeting minutes and decisions finalized by {self.env.user.name}. Action items count: {record.action_item_count}",
                    res_id=record.id,
                )
        return True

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
    completion_proof = fields.Binary(string='Completion Proof Image', attachment=True)
    completion_notes = fields.Text(string='Completion Remarks', tracking=True)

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

    def check_overdue_status(self):
        today = fields.Date.context_today(self)
        for record in self:
            if record.deadline and record.deadline < today and record.status in ('Assigned', 'InProgress'):
                record.write({'status': 'Overdue'})
        return True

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
            record.write({'status': 'UnderReview'})
        return True

    def evaluate_task(self, is_approved=True, notes=None):
        for record in self:
            if is_approved:
                record.action_close()
            else:
                record.write({
                    'status': 'InProgress',
                    'completion_notes': (record.completion_notes or '') + f"\nRevision requested: {notes or 'Please revise'}"
                })
        return True

    def evaluateTask(self, is_approved=True, notes=None):
        return self.evaluate_task(is_approved, notes)

    def action_request_revision(self):
        for record in self:
            if record.status != 'UnderReview':
                raise UserError(_("Only tasks under review can be returned for revision."))
            record.evaluate_task(is_approved=False, notes=record.completion_notes or _('Please revise task deliverables.'))
        return True

    def action_close(self):
        if self.ids:
            self.env.cr.execute("SELECT id FROM brocode_action_item WHERE id IN %s FOR UPDATE", [tuple(self.ids)])
        for record in self:
            if record.status != 'UnderReview':
                raise UserError(_("Only tasks under review can be officially approved and marked as Done."))
            record.write({'status': 'Done'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='action_item_done',
                    model_name='brocode.action.item',
                    record_ref=record.meeting_id.title,
                    details=f"Action item closed and marked Done: {record.task_description[:80]} (PIC: {record.assigned_to.name})",
                    res_id=record.id,
                )
        return True
