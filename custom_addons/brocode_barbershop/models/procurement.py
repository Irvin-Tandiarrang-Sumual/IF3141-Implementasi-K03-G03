from odoo import Command, api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class ProcurementPO(models.Model):
    _name = 'brocode.procurement.po'
    _description = 'Procurement Purchase Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'submission_date desc, id desc'
    _rec_name = 'name'

    def _default_branch_id(self):
        user_branch = getattr(self.env.user, 'branch_id', None)
        if user_branch:
            return user_branch
        return self.env['brocode.branch'].search([], limit=1)

    name = fields.Char(
        string='PO Number',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        index=True,
    )
    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Requesting Branch',
        required=True,
        default=_default_branch_id,
        tracking=True,
        index=True,
    )
    requested_by = fields.Many2one(
        comodel_name='res.users',
        string='Requested By',
        required=True,
        default=lambda self: self.env.user,
        tracking=True,
    )
    approved_by = fields.Many2one(
        comodel_name='res.users',
        string='Approved By',
        readonly=True,
        tracking=True,
    )
    submission_date = fields.Date(
        string='Submission Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        index=True,
    )
    line_ids = fields.One2many(
        comodel_name='brocode.procurement.line',
        inverse_name='po_id',
        string='Procurement Lines',
    )
    total_budget = fields.Float(
        string='Total Budget (IDR)',
        compute='_compute_total_budget',
        store=True,
        tracking=True,
        digits=(12, 2),
    )
    po_status = fields.Selection(
        selection=[
            ('DraftRequest', 'Draft Request'),
            ('Submitted', 'Submitted'),
            ('UnderReview', 'Under Review'),
            ('Rejected', 'Rejected'),
            ('Approved', 'Approved'),
            ('Ordered', 'Ordered'),
            ('Received', 'Received'),
        ],
        string='PO Status',
        default='DraftRequest',
        required=True,
        tracking=True,
        index=True,
    )
    rejection_reason = fields.Text(string='Rejection / Evaluation Notes', tracking=True)
    is_after_cutoff = fields.Boolean(
        string='After 25th Cut-Off (Emergency)',
        compute='_compute_is_after_cutoff',
    )

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'PO Number must be unique!'),
    ]

    @api.depends('submission_date')
    def _compute_is_after_cutoff(self):
        cutoff_day = 25
        if 'brocode.system.config' in self.env:
            cutoff_day = self.env['brocode.system.config'].get_config()['procurement_cutoff_day']
        for record in self:
            record.is_after_cutoff = bool(record.submission_date and record.submission_date.day > cutoff_day)

    @api.depends('line_ids.subtotal')
    def _compute_total_budget(self):
        for record in self:
            record.total_budget = sum(record.line_ids.mapped('subtotal'))

    @api.model_create_multi
    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('brocode.procurement.po') or _('PO-BC-NEW')
        return super().create(vals_list)

    def unlink(self):
        for record in self:
            if record.po_status not in ('DraftRequest', 'Rejected'):
                raise UserError(_("Active or approved Purchase Order %s cannot be deleted.") % record.name)
        return super().unlink()

    def action_submit(self):
        for record in self:
            if not record.line_ids:
                raise UserError(_("Cannot submit a Purchase Order without item lines."))
            if record.po_status != 'DraftRequest':
                raise UserError(_("Only draft procurement requests can be submitted."))
            record.write({'po_status': 'Submitted'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='submit_po',
                    model_name='brocode.procurement.po',
                    record_ref=record.name,
                    details=f"Procurement PO submitted by {record.requested_by.name} for branch {record.branch_id.name}. Total: IDR {record.total_budget:,.2f}",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                )
        return True

    def submit_request(self):
        return self.action_submit()

    def submitRequest(self):
        return self.submit_request()

    def action_review(self):
        for record in self:
            if record.po_status != 'Submitted':
                raise UserError(_("Only submitted procurement requests can be put under review."))
            record.write({'po_status': 'UnderReview'})
        return True

    def _check_gm_authorization(self):
        user = self.env.user
        if hasattr(user, 'has_group'):
            if not (user.has_group('brocode_barbershop.group_brocode_gm') or user.has_group('base.group_system')):
                raise UserError(_("Access Denied (FR-09): Only General Manager or Owner is authorized to approve or reject Purchase Orders."))

    def action_approve(self):
        self._check_gm_authorization()
        for record in self:
            if record.po_status not in ('Submitted', 'UnderReview'):
                raise UserError(_("Only submitted or under-review procurement requests can be approved."))
            prev_status = record.po_status
            record.write({
                'po_status': 'Approved',
                'approved_by': self.env.user.id,
            })
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='approve_po',
                    model_name='brocode.procurement.po',
                    record_ref=record.name,
                    details=f"Procurement PO approved by {self.env.user.name}. Total: IDR {record.total_budget:,.2f}",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                    old_value=f"po_status={prev_status}",
                    new_value="po_status=Approved",
                )
        return True

    def approve_po(self, gm_user_id=None):
        if gm_user_id:
            self.write({'approved_by': gm_user_id})
        return self.action_approve()

    def approvePO(self, gm_user_id=None):
        return self.approve_po(gm_user_id)

    def action_reject(self, reason: str | None = None):
        self._check_gm_authorization()
        for record in self:
            if reason:
                record.rejection_reason = reason.strip()
            if not record.rejection_reason or not record.rejection_reason.strip():
                raise UserError(_("Please provide a rejection note explaining why this procurement request was rejected."))
            record.write({'po_status': 'Rejected'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='reject_po',
                    model_name='brocode.procurement.po',
                    record_ref=record.name,
                    details=f"Procurement PO rejected by {self.env.user.name}. Reason: {record.rejection_reason}",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                )
        return True

    def reject_po(self, reason: str | None = None):
        return self.action_reject(reason)

    def rejectPO(self, reason: str | None = None):
        return self.reject_po(reason)

    def action_order(self):
        for record in self:
            if record.po_status != 'Approved':
                raise UserError(_("Only approved procurement orders can be marked as ordered."))
            record.write({'po_status': 'Ordered'})
        return True

    def action_receive(self):
        item_ids = tuple(self.line_ids.mapped('item_id.id'))
        if item_ids:
            self.env.cr.execute("SELECT id FROM brocode_inventory_item WHERE id IN %s FOR UPDATE", [item_ids])
        for record in self:
            if record.po_status not in ('Approved', 'Ordered'):
                raise UserError(_("Goods receipt can only be validated for approved or ordered POs."))
            for line in record.line_ids:
                line.item_id.update_stock(line.quantity)
            record.write({'po_status': 'Received'})
            if 'brocode.audit.log' in self.env:
                self.env['brocode.audit.log'].log_event(
                    action_type='receive_goods',
                    model_name='brocode.procurement.po',
                    record_ref=record.name,
                    details=f"Goods receipt validated for PO {record.name}. Current stock updated for {len(record.line_ids)} item(s).",
                    res_id=record.id,
                    branch_id=record.branch_id.id,
                )
        return True

    def add_item(self, item_id, qty, price=None):
        self.ensure_one()
        item = self.env['brocode.inventory.item'].browse(int(item_id))
        if not item.exists():
            raise ValidationError(_("Inventory item not found."))
        unit_price = float(price) if price is not None else item.estimated_price
        line = self.env['brocode.procurement.line'].create({
            'po_id': self.id,
            'item_id': item.id,
            'quantity': int(qty),
            'unit_price': unit_price,
        })
        self._compute_total_budget()
        return line

    def addItem(self, item_id, qty, price=None):
        return self.add_item(item_id, qty, price=price)

    def confirm_goods_received(self):
        return self.action_receive()

    def confirmGoodsReceived(self):
        return self.confirm_goods_received()

    @api.model
    def create_branch_po(self, branch_id, requested_by_id, items_payload):
        branch = self.env['brocode.branch'].browse(int(branch_id))
        if not branch.exists():
            raise ValidationError(_("Branch not found."))
        if not items_payload:
            raise ValidationError(_("Items list cannot be empty."))

        today = fields.Date.context_today(self)
        item_ids = [int(line.get('item_id')) for line in items_payload if line.get('item_id')]
        items = self.env['brocode.inventory.item'].browse(item_ids)
        item_map = {item.id: item for item in items if item.exists()}

        line_vals = []
        for line in items_payload:
            item_id = int(line.get('item_id', 0))
            qty = line.get('quantity', 1)
            item = item_map.get(item_id)
            if not item:
                raise ValidationError(_("Invalid inventory item reference: %s") % item_id)
            line_vals.append(Command.create({
                'item_id': item.id,
                'quantity': qty,
                'unit_price': item.estimated_price,
            }))

        po = self.create({
            'branch_id': branch.id,
            'requested_by': requested_by_id,
            'submission_date': today,
            'line_ids': line_vals,
        })
        po.action_submit()
        return po


class ProcurementLine(models.Model):
    _name = 'brocode.procurement.line'
    _description = 'Procurement Order Item Line'
    _order = 'id asc'

    po_id = fields.Many2one(
        comodel_name='brocode.procurement.po',
        string='Purchase Order',
        required=True,
        ondelete='cascade',
        index=True,
    )
    item_id = fields.Many2one(
        comodel_name='brocode.inventory.item',
        string='Inventory Item',
        required=True,
    )
    quantity = fields.Integer(string='Quantity', required=True, default=1)
    unit_price = fields.Float(string='Unit Cost (IDR)', required=True, digits=(12, 2))
    subtotal = fields.Float(string='Subtotal (IDR)', compute='_compute_subtotal', store=True, digits=(12, 2))

    @api.onchange('item_id')
    def _onchange_item_id(self):
        if self.item_id:
            self.unit_price = self.item_id.estimated_price

    @api.depends('quantity', 'unit_price')
    def _compute_subtotal(self):
        for record in self:
            record.subtotal = record.quantity * record.unit_price

    @api.constrains('quantity', 'unit_price')
    def _check_line_values(self):
        for record in self:
            if record.quantity <= 0:
                raise ValidationError(_("Procurement quantity must be a positive integer (> 0)."))
            if record.unit_price < 0:
                raise ValidationError(_("Unit cost cannot be negative."))
