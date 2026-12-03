from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

DEFAULT_SAFETY_STOCK = 5


class InventoryItem(models.Model):
    _name = 'brocode.inventory.item'
    _description = 'Inventory Supply Item Catalog'
    _order = 'name asc, id asc'
    _rec_name = 'name'

    name = fields.Char(string='Item Name', required=True, index=True)
    sku = fields.Char(string='SKU Code', index=True)
    category = fields.Selection(
        selection=[
            ('shaving_tool', 'Shaving Tool'),
            ('hair_care', 'Hair Care'),
            ('sanitation', 'Sanitation & Cleaning'),
            ('store_supply', 'Store Supply'),
            ('equipment', 'Equipment & Tools'),
            ('consumable', 'Consumable Supply'),
        ],
        string='Category',
        default='hair_care',
        required=True,
        index=True,
    )
    def _default_min_stock(self):
        if 'brocode.system.config' in self.env:
            return self.env['brocode.system.config'].get_config()['default_safety_stock']
        return DEFAULT_SAFETY_STOCK

    unit = fields.Char(string='Unit of Measure (pcs, bottle, tube, pack)', required=True, default='pcs')
    min_stock = fields.Integer(string='Minimum Stock Threshold (Safety Stock)', default=_default_min_stock, required=True)
    current_stock = fields.Integer(string='Current Stock on Hand', default=0, required=True)
    estimated_price = fields.Float(string='Estimated Unit Cost (IDR)', required=True, digits=(12, 2))
    is_low_stock = fields.Boolean(string='Low Stock Alert', compute='_compute_is_low_stock', store=True, index=True)
    is_active = fields.Boolean(string='Active', default=True, index=True)

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Inventory item name must be unique!'),
    ]

    @api.depends('current_stock', 'min_stock')
    def _compute_is_low_stock(self):
        for record in self:
            record.is_low_stock = record.current_stock <= record.min_stock

    @api.constrains('min_stock', 'current_stock', 'estimated_price')
    def _check_stock_values(self):
        for record in self:
            if record.min_stock < 0:
                raise ValidationError(_("Minimum safety stock threshold cannot be negative."))
            if record.current_stock < 0:
                raise ValidationError(_("Current stock quantity cannot be negative."))
            if record.estimated_price < 0:
                raise ValidationError(_("Estimated unit cost cannot be negative."))

    def update_stock(self, qty_change):
        for record in self:
            new_qty = record.current_stock + int(qty_change)
            if new_qty < 0:
                raise ValidationError(_("Stock update would result in negative inventory for %s.") % record.name)
            record.write({'current_stock': new_qty})
            record.check_low_stock_alert()
        return True

    def updateStock(self, qty_change):
        return self.update_stock(qty_change)

    def check_low_stock_alert(self):
        alerts = []
        for record in self:
            record._compute_is_low_stock()
            if record.is_low_stock:
                msg = _("LOW STOCK ALERT: Item %s has %d %s remaining (minimum safety stock: %d).") % (
                    record.name,
                    record.current_stock,
                    record.unit,
                    record.min_stock,
                )
                alerts.append(msg)
        return alerts

    def checkLowStockAlert(self):
        return self.check_low_stock_alert()
