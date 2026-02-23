# -*- coding: utf-8 -*-
import logging
from odoo import models, fields, api
from odoo.exceptions import UserError
from dateutil.relativedelta import relativedelta
from datetime import date

_logger = logging.getLogger(__name__)


class AssetManagement(models.Model):
    _name = 'asset.management'
    _description = 'Asset Management'
    _rec_name = 'name'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # Basic Info
    name = fields.Char(string='Asset Name', required=True, tracking=True)
    asset_code = fields.Char(string='Asset Code', required=True, copy=False,
                             readonly=True, default=lambda self: 'New')
    category_id = fields.Many2one('asset.category', string='Category',
                                  required=True, tracking=True)
    description = fields.Text(string='Description')

    # Financial
    purchase_value = fields.Float(string='Purchase Value', required=True, tracking=True)
    salvage_value = fields.Float(string='Salvage Value',
                                 compute='_compute_salvage_value', store=True, readonly=False)
    current_value = fields.Float(string='Current Book Value',
                                 compute='_compute_current_value', store=True)
    total_depreciated = fields.Float(string='Total Depreciated',
                                     compute='_compute_current_value', store=True)

    # Dates
    purchase_date = fields.Date(string='Purchase Date', tracking=True)
    in_service_date = fields.Date(string='In-Service Date', tracking=True)
    end_of_life_date = fields.Date(string='End of Life Date',
                                   compute='_compute_end_of_life', store=True)
    warranty_expiry = fields.Date(string='Warranty Expiry')

    # Depreciation config
    depreciation_method = fields.Selection([
        ('straight_line', 'Straight Line'),
        ('declining', 'Declining Balance'),
        ('sum_of_years', 'Sum of Years Digits'),
    ], string='Depreciation Method', default='straight_line',
       compute='_compute_from_category', store=True, readonly=False)
    useful_life_years = fields.Integer(string='Useful Life (Years)', default=5,
                                       compute='_compute_from_category', store=True,
                                       readonly=False)
    depreciation_rate = fields.Float(string='Depreciation Rate (%)',
                                     compute='_compute_from_category', store=True,
                                     readonly=False)

    # Location & Custodian
    location = fields.Char(string='Location', tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', tracking=True)
    custodian_id = fields.Many2one('hr.employee', string='Current Custodian', tracking=True)

    # Identification
    barcode = fields.Char(string='Barcode')
    qr_code = fields.Char(string='QR Code')
    rfid_tag = fields.Char(string='RFID Tag', help='RFID tag UID for contactless scanning')
    serial_number = fields.Char(string='Serial Number')
    vendor_id = fields.Many2one('res.partner', string='Vendor')

    # State
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('active', 'Active'),
        ('maintenance', 'Under Maintenance'),
        ('inactive', 'Inactive'),
        ('disposed', 'Disposed'),
    ], string='State', default='draft', tracking=True)

    # Relations
    transfer_ids = fields.One2many('asset.transfer', 'asset_id', string='Transfers')
    transfer_count = fields.Integer(compute='_compute_transfer_count', store=True)
    maintenance_ids = fields.One2many('asset.maintenance', 'asset_id', string='Maintenance')
    maintenance_count = fields.Integer(compute='_compute_maintenance_count', store=True)
    depreciation_ids = fields.One2many('asset.depreciation', 'asset_id',
                                       string='Depreciation Lines')
    depreciation_count = fields.Integer(compute='_compute_depreciation_count', store=True)

    # Accounting
    journal_entry_ids = fields.One2many('account.move', 'asset_id', string='Journal Entries')
    journal_entry_count = fields.Integer(compute='_compute_journal_entry_count')

    # ── Computes ──────────────────────────────────────────────────────────────

    @api.depends('category_id')
    def _compute_from_category(self):
        for rec in self:
            if rec.category_id:
                rec.depreciation_method = rec.category_id.depreciation_method
                rec.useful_life_years = rec.category_id.useful_life_years
                rec.depreciation_rate = rec.category_id.depreciation_rate

    @api.depends('purchase_value', 'category_id.salvage_value_pct')
    def _compute_salvage_value(self):
        for rec in self:
            pct = rec.category_id.salvage_value_pct if rec.category_id else 0.0
            rec.salvage_value = rec.purchase_value * (pct / 100.0)

    @api.depends('in_service_date', 'useful_life_years')
    def _compute_end_of_life(self):
        for rec in self:
            if rec.in_service_date and rec.useful_life_years:
                rec.end_of_life_date = rec.in_service_date + relativedelta(
                    years=rec.useful_life_years)
            else:
                rec.end_of_life_date = False

    @api.depends('depreciation_ids.amount', 'depreciation_ids.state', 'purchase_value')
    def _compute_current_value(self):
        for rec in self:
            posted = rec.depreciation_ids.filtered(lambda d: d.state == 'posted')
            total = sum(posted.mapped('amount'))
            rec.total_depreciated = total
            rec.current_value = rec.purchase_value - total

    @api.depends('transfer_ids')
    def _compute_transfer_count(self):
        for rec in self:
            rec.transfer_count = len(rec.transfer_ids)

    @api.depends('maintenance_ids')
    def _compute_maintenance_count(self):
        for rec in self:
            rec.maintenance_count = len(rec.maintenance_ids)

    @api.depends('depreciation_ids')
    def _compute_depreciation_count(self):
        for rec in self:
            rec.depreciation_count = len(rec.depreciation_ids)

    def _compute_journal_entry_count(self):
        for rec in self:
            rec.journal_entry_count = self.env['account.move'].search_count(
                [('asset_id', '=', rec.id)])

    # ── State Transitions ─────────────────────────────────────────────────────

    def action_confirm(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError('Only draft assets can be confirmed.')
            rec.state = 'confirmed'

    def action_activate(self):
        for rec in self:
            if rec.state not in ('confirmed',):
                raise UserError('Only confirmed assets can be activated.')
            if not rec.in_service_date:
                rec.in_service_date = date.today()
            rec.state = 'active'

    def action_set_maintenance(self):
        for rec in self:
            if rec.state != 'active':
                raise UserError('Only active assets can be put into maintenance.')
            rec.state = 'maintenance'

    def action_reactivate(self):
        for rec in self:
            rec.state = 'active'

    def action_dispose(self):
        for rec in self:
            if rec.state == 'disposed':
                raise UserError('Asset is already disposed.')
            rec.state = 'disposed'
            rec._post_disposal_journal_entry()

    def action_set_draft(self):
        for rec in self:
            rec.state = 'draft'

    # ── Auto-generate Depreciation Schedule ───────────────────────────────────

    def action_generate_depreciation_schedule(self):
        _logger.warning('=== GENERATE DEPRECIATION CALLED === ids: %s', self.ids)

        for rec in self:
            _logger.warning(
                'Asset: %s | in_service: %s | purchase: %s | method: %s | years: %s | salvage: %s',
                rec.name, rec.in_service_date, rec.purchase_value,
                rec.depreciation_method, rec.useful_life_years, rec.salvage_value
            )

            if not rec.in_service_date:
                raise UserError('Please set an In-Service Date before generating a schedule.')
            if not rec.purchase_value:
                raise UserError('Purchase value is required.')

            # Delete existing draft lines
            self.env['asset.depreciation'].search([
                ('asset_id', '=', rec.id),
                ('state', '=', 'draft'),
            ]).unlink()

            depreciable = rec.purchase_value - (rec.salvage_value or 0.0)
            years = rec.useful_life_years or 1
            method = rec.depreciation_method or 'straight_line'

            _logger.warning('Depreciable: %s | years: %s | method: %s', depreciable, years, method)

            vals_list = []

            if method == 'straight_line':
                annual = round(depreciable / years, 2)
                for i in range(years):
                    vals_list.append({
                        'asset_id': rec.id,
                        'date': rec.in_service_date + relativedelta(years=i + 1),
                        'amount': annual,
                        'method': 'straight_line',
                        'state': 'draft',
                    })

            elif method == 'declining':
                rate = (rec.depreciation_rate or 20.0) / 100.0
                book_value = depreciable
                for i in range(years):
                    amount = round(book_value, 2) if i == years - 1 else round(book_value * rate, 2)
                    vals_list.append({
                        'asset_id': rec.id,
                        'date': rec.in_service_date + relativedelta(years=i + 1),
                        'amount': amount,
                        'method': 'declining',
                        'state': 'draft',
                    })
                    book_value -= amount

            elif method == 'sum_of_years':
                syd = sum(range(1, years + 1))
                for i in range(years):
                    amount = round(depreciable * (years - i) / syd, 2)
                    vals_list.append({
                        'asset_id': rec.id,
                        'date': rec.in_service_date + relativedelta(years=i + 1),
                        'amount': amount,
                        'method': 'sum_of_years',
                        'state': 'draft',
                    })

            _logger.warning('Creating %s depreciation lines', len(vals_list))

            if vals_list:
                created = self.env['asset.depreciation'].create(vals_list)
                _logger.warning('Created line IDs: %s', created.ids)

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'asset.management',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    # ── Journal Entry for Disposal ─────────────────────────────────────────────

    def _post_disposal_journal_entry(self):
        for rec in self:
            cat = rec.category_id
            if not cat or not cat.asset_account_id or not cat.depreciation_account_id:
                continue
            journal = self.env['account.journal'].search(
                [('type', '=', 'general')], limit=1)
            if not journal:
                continue
            move_vals = {
                'journal_id': journal.id,
                'date': date.today(),
                'asset_id': rec.id,
                'ref': 'Asset Disposal: %s [%s]' % (rec.name, rec.asset_code),
                'line_ids': [
                    (0, 0, {
                        'account_id': cat.depreciation_account_id.id,
                        'debit': rec.current_value,
                        'credit': 0.0,
                        'name': 'Disposal loss: %s' % rec.name,
                    }),
                    (0, 0, {
                        'account_id': cat.asset_account_id.id,
                        'debit': 0.0,
                        'credit': rec.current_value,
                        'name': 'Asset write-off: %s' % rec.name,
                    }),
                ],
            }
            self.env['account.move'].create(move_vals).action_post()

    # ── Smart Button Actions ───────────────────────────────────────────────────

    def action_view_transfers(self):
        return {
            'name': 'Transfers',
            'type': 'ir.actions.act_window',
            'res_model': 'asset.transfer',
            'view_mode': 'list,form',
            'domain': [('asset_id', '=', self.id)],
            'context': {'default_asset_id': self.id},
        }

    def action_view_maintenance(self):
        return {
            'name': 'Maintenance',
            'type': 'ir.actions.act_window',
            'res_model': 'asset.maintenance',
            'view_mode': 'list,form',
            'domain': [('asset_id', '=', self.id)],
            'context': {'default_asset_id': self.id},
        }

    def action_view_journal_entries(self):
        return {
            'name': 'Journal Entries',
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('asset_id', '=', self.id)],
        }

    # ── ORM ───────────────────────────────────────────────────────────────────

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('asset_code', 'New') == 'New':
                vals['asset_code'] = (
                    self.env['ir.sequence'].next_by_code('asset.management') or 'New')
        return super().create(vals_list)
