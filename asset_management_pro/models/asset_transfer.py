# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import UserError
from datetime import date

class AssetTransfer(models.Model):
    _name = 'asset.transfer'
    _description = 'Asset Transfer'
    _order = 'transfer_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Reference', copy=False, readonly=True,
                       default=lambda self: 'New')
    asset_id = fields.Many2one('asset.management', string='Asset',
                               required=True, tracking=True)
    from_employee = fields.Many2one('hr.employee', string='From Employee', tracking=True)
    from_department = fields.Many2one('hr.department', string='From Department',
                                      related='from_employee.department_id', store=True)
    from_location = fields.Char(string='From Location')
    to_employee = fields.Many2one('hr.employee', string='To Employee',
                                  required=True, tracking=True)
    to_department = fields.Many2one('hr.department', string='To Department',
                                    related='to_employee.department_id', store=True)
    to_location = fields.Char(string='To Location')
    transfer_date = fields.Date(string='Transfer Date', default=fields.Date.today,
                                required=True)
    reason = fields.Text(string='Reason')
    notes = fields.Text(string='Notes')

    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('done', 'Done'),
    ], string='Status', default='draft', tracking=True)

    approved_by = fields.Many2one('res.users', string='Approved By', readonly=True)
    approved_date = fields.Datetime(string='Approved On', readonly=True)
    rejected_reason = fields.Text(string='Rejection Reason')

    # ── Workflow ──────────────────────────────────────────────────────────────

    def action_submit(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError('Only draft transfers can be submitted.')
            rec.state = 'submitted'

    def action_approve(self):
        for rec in self:
            if rec.state != 'submitted':
                raise UserError('Only submitted transfers can be approved.')
            rec.state = 'approved'
            rec.approved_by = self.env.user
            rec.approved_date = fields.Datetime.now()

    def action_reject(self):
        return {
            'name': 'Reject Transfer',
            'type': 'ir.actions.act_window',
            'res_model': 'asset.transfer.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_transfer_id': self.id},
        }

    def action_done(self):
        for rec in self:
            if rec.state != 'approved':
                raise UserError('Only approved transfers can be marked as done.')
            rec.state = 'done'
            # Update asset custodian and location
            rec.asset_id.custodian_id = rec.to_employee
            rec.asset_id.department_id = rec.to_department
            if rec.to_location:
                rec.asset_id.location = rec.to_location

    def action_reset_draft(self):
        for rec in self:
            rec.state = 'draft'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'asset.transfer') or 'New'
        return super().create(vals_list)


class AssetTransferRejectWizard(models.TransientModel):
    _name = 'asset.transfer.reject.wizard'
    _description = 'Transfer Rejection Wizard'

    transfer_id = fields.Many2one('asset.transfer', string='Transfer', required=True)
    reason = fields.Text(string='Rejection Reason', required=True)

    def action_confirm_reject(self):
        self.transfer_id.rejected_reason = self.reason
        self.transfer_id.state = 'rejected'
