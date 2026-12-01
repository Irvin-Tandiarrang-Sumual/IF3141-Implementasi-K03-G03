from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

CLOSING_OVERTIME_THRESHOLD_HOURS = 21.5


class StoreReadiness(models.Model):
    _name = 'brocode.store.readiness'
    _description = 'Store Opening & Closing Readiness Checklist'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'record_date desc, id desc'
    _rec_name = 'display_name'

    def _default_branch_id(self):
        user_branch = getattr(self.env.user, 'branch_id', None)
        if user_branch:
            return user_branch
        return self.env['brocode.branch'].search([], limit=1)

    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Store Branch',
        required=True,
        default=_default_branch_id,
        tracking=True,
        index=True,
    )
    staff_user_id = fields.Many2one(
        comodel_name='res.users',
        string='Staff on Duty',
        required=True,
        default=lambda self: self.env.user,
        tracking=True,
    )
    record_date = fields.Date(
        string='Inspection Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        index=True,
    )
    opening_time = fields.Float(string='Opening Time (Hour)', default=9.5, tracking=True)
    closing_time = fields.Float(string='Closing Time (Hour)', default=21.0, tracking=True)
    opening_status = fields.Selection(
        selection=[
            ('PreOpening', 'Pre-Opening'),
            ('StoreOpen', 'Store Open'),
            ('Operational', 'Operational'),
        ],
        string='Opening Session Status',
        default='PreOpening',
        required=True,
        tracking=True,
    )
    closing_status = fields.Selection(
        selection=[
            ('Closing', 'Closing'),
            ('ClosedOnTime', 'Closed On Time'),
            ('ClosedOvertime', 'Closed Overtime'),
        ],
        string='Closing Session Status',
        default='Closing',
        required=True,
        tracking=True,
    )
    checklist_cleanliness = fields.Boolean(string='Cutting Area Cleanliness Checked', default=False)
    checklist_sterilization = fields.Boolean(string='Tools & Razors Sterilized', default=False)
    checklist_cash_register = fields.Boolean(string='Cash Register Float Prepared', default=False)
    readiness_photo = fields.Binary(string='Store Condition Photo Proof', attachment=True)
    overtime_notes = fields.Text(string='Overtime Justification Notes', tracking=True)
    display_name = fields.Char(string='Checklist Reference', compute='_compute_display_name', store=True)

    _sql_constraints = [
        ('branch_date_unique', 'unique(branch_id, record_date)', 'A readiness inspection record for this branch and date already exists!'),
    ]

    @api.depends('branch_id.name', 'record_date')
    def _compute_display_name(self):
        for record in self:
            branch_name = record.branch_id.name or _("Unknown Branch")
            date_str = str(record.record_date) if record.record_date else ''
            record.display_name = f"{branch_name} - {date_str}"

    def action_open_store(self):
        for record in self:
            if not (record.checklist_cleanliness and record.checklist_sterilization and record.checklist_cash_register):
                raise UserError(_("All opening readiness checklist items must be verified before opening the store."))
            record.write({'opening_status': 'StoreOpen'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='open_store',
                    model_name='brocode.store.readiness',
                    record_ref=record.display_name,
                    details=f"Store opening checklist verified and StoreOpen activated by {record.staff_user_id.name} on {record.record_date} ({record.opening_time:.2f} WIB)",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                )
        return True

    def submit_opening_checklist(self):
        return self.action_open_store()

    def submitOpeningChecklist(self):
        return self.submit_opening_checklist()

    def flag_overtime_closing(self):
        for record in self:
            record.write({'closing_status': 'ClosedOvertime'})
        return True

    def flagOvertimeClosing(self):
        return self.flag_overtime_closing()

    def action_close_store(self):
        for record in self:
            if record.closing_time > CLOSING_OVERTIME_THRESHOLD_HOURS and not record.overtime_notes:
                raise UserError(_("Closing after 21:30 requires an overtime justification note."))
            status = 'ClosedOvertime' if record.closing_time > CLOSING_OVERTIME_THRESHOLD_HOURS else 'ClosedOnTime'
            record.write({'closing_status': status})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='close_store',
                    model_name='brocode.store.readiness',
                    record_ref=record.display_name,
                    details=f"Store closing verified ({status}) by {record.staff_user_id.name} at {record.closing_time:.2f} WIB. Overtime notes: {record.overtime_notes or 'None'}",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                )
        return True

    def submit_closing_checklist(self, notes=None):
        if notes:
            self.write({'overtime_notes': notes})
        return self.action_close_store()

    def submitClosingChecklist(self, notes=None):
        return self.submit_closing_checklist(notes)

    @api.model
    def record_opening(self, branch_id, staff_user_id, cleanliness, sterilization, cash_register):
        branch = self.env['brocode.branch'].browse(int(branch_id))
        if not branch.exists() or not branch.is_active:
            raise ValidationError(_("Branch not found or inactive."))
        if not (cleanliness and sterilization and cash_register):
            raise ValidationError(_("All opening tasks (cleanliness, sterilization, cash register) must be checked and completed."))

        self.env.cr.execute("SELECT id FROM brocode_branch WHERE id = %s FOR UPDATE", [branch.id])

        now = fields.Datetime.now()
        current_hour = now.hour + (now.minute / 60.0)
        today = fields.Date.context_today(self)

        record = self.search([
            ('branch_id', '=', branch.id),
            ('record_date', '=', today),
        ], limit=1)

        vals = {
            'branch_id': branch.id,
            'staff_user_id': staff_user_id,
            'record_date': today,
            'opening_time': current_hour,
            'checklist_cleanliness': cleanliness,
            'checklist_sterilization': sterilization,
            'checklist_cash_register': cash_register,
        }
        if not record:
            record = self.create(vals)
        else:
            record.write(vals)

        record.action_open_store()
        return record

    @api.model
    def record_closing(self, branch_id, staff_user_id, overtime_notes=''):
        branch = self.env['brocode.branch'].browse(int(branch_id))
        if not branch.exists():
            raise ValidationError(_("Branch not found."))

        self.env.cr.execute("SELECT id FROM brocode_branch WHERE id = %s FOR UPDATE", [branch.id])

        now = fields.Datetime.now()
        current_hour = now.hour + (now.minute / 60.0)
        today = fields.Date.context_today(self)

        if current_hour > CLOSING_OVERTIME_THRESHOLD_HOURS and not overtime_notes:
            raise ValidationError(_("Closing after 21:30 requires an overtime justification note."))

        record = self.search([
            ('branch_id', '=', branch.id),
            ('record_date', '=', today),
        ], limit=1)

        vals = {
            'branch_id': branch.id,
            'staff_user_id': staff_user_id,
            'record_date': today,
            'closing_time': current_hour,
            'overtime_notes': overtime_notes or '',
        }
        if not record:
            record = self.create(vals)
        else:
            record.write(vals)

        record.action_close_store()
        return record
