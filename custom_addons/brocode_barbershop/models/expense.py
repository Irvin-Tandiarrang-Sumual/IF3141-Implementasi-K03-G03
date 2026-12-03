from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class ExpenseClaim(models.Model):
    _name = 'brocode.expense.claim'
    _description = 'Branch Petty Cash Expense Claim'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'expense_date desc, id desc'
    _rec_name = 'name'

    def _default_branch_id(self):
        user_branch = getattr(self.env.user, 'branch_id', None)
        if user_branch:
            return user_branch
        return self.env['brocode.branch'].search([], limit=1)

    name = fields.Char(
        string='Claim Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        index=True,
    )
    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Store Branch',
        required=True,
        default=_default_branch_id,
        tracking=True,
        index=True,
    )
    submitted_by = fields.Many2one(
        comodel_name='res.users',
        string='Submitted By',
        required=True,
        default=lambda self: self.env.user,
        tracking=True,
    )
    expense_date = fields.Date(
        string='Expense Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        index=True,
    )
    category = fields.Selection(
        selection=[
            ('cashier_operational', 'Cashier Operational'),
            ('meeting_refreshment', 'Meeting Refreshment'),
            ('facility_repair', 'Facility Repair'),
            ('logistics', 'Transportation & Logistics'),
        ],
        string='Expense Category',
        default='cashier_operational',
        required=True,
        tracking=True,
    )
    amount = fields.Float(
        string='Claim Amount (IDR)',
        required=True,
        tracking=True,
        digits=(12, 2),
    )
    receipt_image = fields.Binary(
        string='Receipt Image Proof',
        attachment=True,
    )
    claim_status = fields.Selection(
        selection=[
            ('ExpenseDraft', 'Draft'),
            ('Submitted', 'Submitted'),
            ('UnderAudit', 'Under Audit'),
            ('RevisionNeeded', 'Revision Needed'),
            ('Approved', 'Approved'),
            ('Reimbursed', 'Reimbursed'),
        ],
        string='Claim Status',
        default='ExpenseDraft',
        required=True,
        tracking=True,
        index=True,
    )
    revision_notes = fields.Text(string='Audit & Revision Notes', tracking=True)
    exceeds_petty_cash_limit = fields.Boolean(
        string='Exceeds Petty Cash Limit',
        compute='_compute_exceeds_petty_cash_limit',
    )

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Claim reference must be unique!'),
    ]

    @api.depends('amount')
    def _compute_exceeds_petty_cash_limit(self):
        limit = 2000000.0
        if 'brocode.system.config' in self.env:
            limit = self.env['brocode.system.config'].get_config()['petty_cash_max_limit']
        for record in self:
            record.exceeds_petty_cash_limit = bool(record.amount and record.amount > limit)

    @api.constrains('amount')
    def _check_amount(self):
        for record in self:
            if record.amount <= 0:
                raise ValidationError(_("Expense claim amount must be greater than zero."))

    @api.model_create_multi
    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('brocode.expense.claim') or _('EXP-BC-NEW')
        return super().create(vals_list)

    def unlink(self):
        for record in self:
            if record.claim_status not in ('ExpenseDraft', 'RevisionNeeded'):
                raise UserError(_("Submitted or approved expense claim %s cannot be deleted.") % record.name)
        return super().unlink()

    def upload_receipt(self, receipt_image):
        self.ensure_one()
        self.write({'receipt_image': receipt_image})
        return True

    def uploadReceipt(self, receipt_image):
        return self.upload_receipt(receipt_image)

    def action_submit(self):
        for record in self:
            if not record.receipt_image:
                raise UserError(_("Please attach a receipt image proof before submitting the claim."))
            record.write({'claim_status': 'Submitted'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='submit_expense',
                    model_name='brocode.expense.claim',
                    record_ref=record.name,
                    details=f"Expense claim submitted by {record.submitted_by.name} category {record.category} amount IDR {record.amount:,.2f}",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                )
        return True

    def submit_expense_claim(self):
        return self.action_submit()

    def submitExpenseClaim(self):
        return self.submit_expense_claim()

    def _check_finance_authorization(self):
        user = self.env.user
        if hasattr(user, 'has_group'):
            if not (user.has_group('brocode_barbershop.group_brocode_finance') or user.has_group('base.group_system')):
                raise UserError(_("Access Denied (FR-12): Only Finance or Executive Management can audit, approve, or reimburse expense claims."))

    def action_audit(self):
        self._check_finance_authorization()
        for record in self:
            if record.claim_status != 'Submitted':
                raise UserError(_("Only submitted claims can be placed under audit."))
            record.write({'claim_status': 'UnderAudit'})
        return True

    def audit_claim(self, is_valid=True, notes=None, approved=None):
        if approved is not None:
            is_valid = approved
        if notes:
            self.write({'revision_notes': notes})
        if is_valid:
            return self.action_approve()
        return self.action_request_revision()

    def auditClaim(self, is_valid=True, notes=None, approved=None):
        return self.audit_claim(is_valid=is_valid, notes=notes, approved=approved)

    def action_request_revision(self):
        self._check_finance_authorization()
        for record in self:
            if not record.revision_notes:
                raise UserError(_("Please specify revision notes explaining what needs to be corrected."))
            record.write({'claim_status': 'RevisionNeeded'})
        return True

    def action_approve(self):
        self._check_finance_authorization()
        for record in self:
            if record.claim_status not in ('Submitted', 'UnderAudit'):
                raise UserError(_("Only submitted or under-audit claims can be approved."))
            record.write({'claim_status': 'Approved'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='approve_expense',
                    model_name='brocode.expense.claim',
                    record_ref=record.name,
                    details=f"Expense claim approved by {self.env.user.name} amount IDR {record.amount:,.2f}",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                )
        return True

    def action_reimburse(self):
        self._check_finance_authorization()
        if self.ids:
            self.env.cr.execute("SELECT id FROM brocode_expense_claim WHERE id IN %s FOR UPDATE", [tuple(self.ids)])
        for record in self:
            if record.claim_status != 'Approved':
                raise UserError(_("Only approved claims can be marked as reimbursed."))
            record.write({'claim_status': 'Reimbursed'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='reimburse_expense',
                    model_name='brocode.expense.claim',
                    record_ref=record.name,
                    details=f"Expense claim reimbursed by {self.env.user.name} amount IDR {record.amount:,.2f}",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                    old_value="claim_status=Approved",
                    new_value="claim_status=Reimbursed",
                )
        return True

    def process_reimbursement(self):
        return self.action_reimburse()

    def processReimbursement(self):
        return self.process_reimbursement()

    @api.model
    def create_branch_claim(self, branch_id, submitted_by_id, category, amount, receipt_image=None):
        branch = self.env['brocode.branch'].browse(int(branch_id))
        if not branch.exists():
            raise ValidationError(_("Branch not found."))

        try:
            amount_val = float(amount)
        except (ValueError, TypeError):
            raise ValidationError(_("Invalid 'amount' numeric format."))

        if amount_val <= 0:
            raise ValidationError(_("Expense claim amount must be greater than zero."))

        vals: dict[str, object] = {
            'branch_id': branch.id,
            'submitted_by': submitted_by_id,
            'category': category,
            'amount': amount_val,
            'expense_date': fields.Date.context_today(self),
        }
        if receipt_image:
            vals['receipt_image'] = receipt_image

        claim = self.create(vals)
        claim.action_submit()
        return claim
