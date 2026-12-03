import base64
from datetime import datetime, time
import io
import zipfile
from xml.sax.saxutils import escape as xml_escape

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


def _col_letter(idx: int) -> str:
    result = ''
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result


def _build_minimal_xlsx(sheet_title: str, rows: list[list[object]]) -> bytes:
    """Build a valid OOXML .xlsx workbook without requiring external libraries."""
    try:
        import xlsxwriter
        buf = io.BytesIO()
        wb = xlsxwriter.Workbook(buf, {'in_memory': True})
        ws = wb.add_worksheet(sheet_title[:31])
        header_fmt = wb.add_format({'bold': True, 'bg_color': '#1F2937', 'font_color': '#FFFFFF'})
        for r_idx, row in enumerate(rows):
            for c_idx, val in enumerate(row):
                if r_idx == 0:
                    ws.write(r_idx, c_idx, val, header_fmt)
                else:
                    ws.write(r_idx, c_idx, val)
        wb.close()
        return buf.getvalue()
    except ImportError:
        pass

    sheet_rows_xml = []
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, val in enumerate(row):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                text = xml_escape(str(val if val is not None else ''))
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>')
        sheet_rows_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(sheet_rows_xml)}</sheetData>'
        '</worksheet>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{xml_escape(sheet_title[:31])}" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('[Content_Types].xml', content_types)
        zf.writestr('_rels/.rels', root_rels)
        zf.writestr('xl/workbook.xml', workbook_xml)
        zf.writestr('xl/_rels/workbook.xml.rels', workbook_rels)
        zf.writestr('xl/worksheets/sheet1.xml', sheet_xml)
    return buf.getvalue()


class ExecutiveReportWizard(models.TransientModel):
    _name = 'brocode.executive.report.wizard'
    _description = 'Executive Business & Financial Report Wizard (FR-17)'

    def _default_start_date(self):
        today = fields.Date.context_today(self)
        return today.replace(day=1)

    start_date = fields.Date(string='Start Date', required=True, default=_default_start_date)
    end_date = fields.Date(string='End Date', required=True, default=fields.Date.context_today)
    branch_id = fields.Many2one(
        comodel_name='brocode.branch',
        string='Store Branch (Leave Empty for All Branches)',
    )
    report_file = fields.Binary(string='Exported Excel File', readonly=True)
    report_filename = fields.Char(string='Filename', readonly=True)

    @api.constrains('start_date', 'end_date')
    def _check_date_range(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.start_date > rec.end_date:
                raise ValidationError(_("Invalid date range: Start date cannot be greater than end date."))

    def get_report_data(self):
        self.ensure_one()
        if self.start_date > self.end_date:
            raise ValidationError(_("Invalid date range: Start date cannot be greater than end date."))

        start_dt = datetime.combine(self.start_date, time.min)
        end_dt = datetime.combine(self.end_date, time.max)

        branches = self.branch_id if self.branch_id else self.env['brocode.branch'].search([('is_active', '=', True)])
        Reservation = self.env['brocode.reservation']
        Procurement = self.env['brocode.procurement.po']
        Expense = self.env['brocode.expense.claim']
        Readiness = self.env['brocode.store.readiness']
        ActionItem = self.env['brocode.action.item']

        branch_breakdown = []
        total_revenue = 0.0
        total_visits = 0
        total_po = 0.0
        total_expense = 0.0
        total_readiness_days = 0
        total_ontime_days = 0

        for branch in branches:
            res_recs = Reservation.search([
                ('branch_id', '=', branch.id),
                ('reservation_status', '=', 'Completed'),
                ('service_time', '>=', start_dt),
                ('service_time', '<=', end_dt),
            ])
            po_recs = Procurement.search([
                ('branch_id', '=', branch.id),
                ('po_status', 'in', ['Approved', 'Ordered', 'Received']),
                ('submission_date', '>=', self.start_date),
                ('submission_date', '<=', self.end_date),
            ])
            exp_recs = Expense.search([
                ('branch_id', '=', branch.id),
                ('claim_status', 'in', ['Approved', 'Reimbursed']),
                ('expense_date', '>=', self.start_date),
                ('expense_date', '<=', self.end_date),
            ])
            rd_recs = Readiness.search([
                ('branch_id', '=', branch.id),
                ('record_date', '>=', self.start_date),
                ('record_date', '<=', self.end_date),
            ])

            b_rev = sum(res_recs.mapped('total_price'))
            b_visits = len(res_recs)
            b_po = sum(po_recs.mapped('total_budget'))
            b_exp = sum(exp_recs.mapped('amount'))
            b_net = b_rev - (b_po + b_exp)
            b_margin = (b_net / b_rev * 100.0) if b_rev > 0 else 0.0
            b_ontime = len([r for r in rd_recs if r.closing_status == 'ClosedOnTime'])
            b_rd_total = len(rd_recs)
            b_compliance = (b_ontime / b_rd_total * 100.0) if b_rd_total > 0 else 0.0

            total_revenue += b_rev
            total_visits += b_visits
            total_po += b_po
            total_expense += b_exp
            total_readiness_days += b_rd_total
            total_ontime_days += b_ontime

            branch_breakdown.append({
                'branch_code': branch.code,
                'branch_name': branch.name,
                'completed_visits': b_visits,
                'gross_revenue': b_rev,
                'po_expenses': b_po,
                'reimbursement_expenses': b_exp,
                'total_expenses': b_po + b_exp,
                'net_profit': b_net,
                'net_profit_margin': b_margin,
                'readiness_days': b_rd_total,
                'readiness_compliance_rate': b_compliance,
            })

        action_items = ActionItem.search([
            ('deadline', '>=', self.start_date),
            ('deadline', '<=', self.end_date),
        ])
        ai_total = len(action_items)
        ai_done = len([a for a in action_items if a.status == 'Done'])
        ai_rate = (ai_done / ai_total * 100.0) if ai_total > 0 else 0.0

        total_costs = total_po + total_expense
        net_profit = total_revenue - total_costs
        net_margin = (net_profit / total_revenue * 100.0) if total_revenue > 0 else 0.0
        overall_compliance = (total_ontime_days / total_readiness_days * 100.0) if total_readiness_days > 0 else 0.0

        return {
            'period_start': str(self.start_date),
            'period_end': str(self.end_date),
            'scope_label': self.branch_id.name if self.branch_id else 'All Branches (Consolidated)',
            'completed_visits': total_visits,
            'gross_revenue': total_revenue,
            'po_expenses': total_po,
            'reimbursement_expenses': total_expense,
            'total_expenses': total_costs,
            'net_profit': net_profit,
            'net_profit_margin': net_margin,
            'readiness_compliance_rate': overall_compliance,
            'action_items_total': ai_total,
            'action_items_done': ai_done,
            'action_items_completion_rate': ai_rate,
            'branch_breakdown': branch_breakdown,
            'has_transactions': bool(total_visits or total_po or total_expense),
        }

    def action_export_pdf(self):
        self.ensure_one()
        self.get_report_data()
        return self.env.ref('brocode_barbershop.action_report_brocode_executive_period').report_action(self)

    def action_export_xlsx(self):
        self.ensure_one()
        data = self.get_report_data()
        rows: list[list[object]] = [
            [
                'Branch Code',
                'Branch Name',
                'Completed Visits',
                'Gross Revenue (IDR)',
                'PO Spend (IDR)',
                'Expense Claims (IDR)',
                'Total Costs (IDR)',
                'Net Profit (IDR)',
                'Net Margin (%)',
                'Readiness Compliance (%)',
            ]
        ]
        for b in data['branch_breakdown']:
            rows.append([
                b['branch_code'],
                b['branch_name'],
                b['completed_visits'],
                round(b['gross_revenue'], 2),
                round(b['po_expenses'], 2),
                round(b['reimbursement_expenses'], 2),
                round(b['total_expenses'], 2),
                round(b['net_profit'], 2),
                round(b['net_profit_margin'], 2),
                round(b['readiness_compliance_rate'], 2),
            ])
        rows.append([
            'TOTAL',
            data['scope_label'],
            data['completed_visits'],
            round(data['gross_revenue'], 2),
            round(data['po_expenses'], 2),
            round(data['reimbursement_expenses'], 2),
            round(data['total_expenses'], 2),
            round(data['net_profit'], 2),
            round(data['net_profit_margin'], 2),
            round(data['readiness_compliance_rate'], 2),
        ])
        rows.append([])
        rows.append(['Action Items Total', data['action_items_total'], 'Action Items Done', data['action_items_done'], 'Completion Rate (%)', round(data['action_items_completion_rate'], 2)])

        xlsx_bytes = _build_minimal_xlsx('Executive Report', rows)
        filename = f"Brocode_Executive_Report_{self.start_date}_{self.end_date}.xlsx"
        self.write({
            'report_file': base64.b64encode(xlsx_bytes),
            'report_filename': filename,
        })
        return {
            'type': 'ir.actions.act_url',
            'url': f"/web/content?model={self._name}&id={self.id}&field=report_file&filename_field=report_filename&download=true",
            'target': 'self',
        }
