# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import UserError
from datetime import date

class AssetMaintenance(models.Model):
    _name = 'asset.maintenance'
    _description = 'Asset Maintenance'
    _order = 'date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Reference', copy=False, readonly=True,
                       default=lambda self: 'New')
    asset_id = fields.Many2one('asset.management', string='Asset',
                               required=True, tracking=True)
    maintenance_type = fields.Selection([
        ('preventive', 'Preventive'),
        ('corrective', 'Corrective'),
        ('inspection', 'Inspection'),
    ], string='Type', default='corrective', required=True, tracking=True)
    description = fields.Text(string='Description', required=True)
    date = fields.Date(string='Scheduled Date', default=fields.Date.today, required=True)
    date_completed = fields.Date(string='Completion Date')
    cost = fields.Float(string='Cost')
    vendor_id = fields.Many2one('res.partner', string='Vendor/Technician')
    next_maintenance_date = fields.Date(string='Next Maintenance Date')
    interval_months = fields.Integer(string='Recurrence (months)',
                                     help='Set for recurring maintenance schedules')

    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('approved', 'Approved'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', tracking=True)

    approved_by = fields.Many2one('res.users', string='Approved By', readonly=True)
    approved_date = fields.Datetime(string='Approved On', readonly=True)
    notes = fields.Text(string='Internal Notes')

    # ── Workflow ──────────────────────────────────────────────────────────────

    def action_request(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError('Only draft maintenance records can be submitted.')
            rec.state = 'requested'
            # Set asset to maintenance state
            if rec.asset_id.state == 'active':
                rec.asset_id.state = 'maintenance'

    def action_approve(self):
        for rec in self:
            if rec.state != 'requested':
                raise UserError('Only requested maintenance can be approved.')
            rec.state = 'approved'
            rec.approved_by = self.env.user
            rec.approved_date = fields.Datetime.now()

    def action_start(self):
        for rec in self:
            if rec.state != 'approved':
                raise UserError('Only approved maintenance can be started.')
            rec.state = 'in_progress'

    def action_done(self):
        for rec in self:
            if rec.state != 'in_progress':
                raise UserError('Only in-progress maintenance can be completed.')
            rec.state = 'done'
            rec.date_completed = date.today()
            # Reactivate asset
            if rec.asset_id.state == 'maintenance':
                rec.asset_id.state = 'active'
            # Auto-schedule next maintenance if recurring
            if rec.interval_months and not rec.next_maintenance_date:
                from dateutil.relativedelta import relativedelta
                rec.next_maintenance_date = date.today() + relativedelta(
                    months=rec.interval_months)

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancelled'
            if rec.asset_id.state == 'maintenance':
                rec.asset_id.state = 'active'

    def action_reset_draft(self):
        for rec in self:
            rec.state = 'draft'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'asset.maintenance') or 'New'
        return super().create(vals_list)
