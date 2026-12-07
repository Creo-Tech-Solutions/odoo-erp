from odoo import api, fields, models

COST_TYPES = [
    ('labour', 'Labour'),
    ('material', 'Material'),
    ('subcontract', 'Subcontract'),
    ('plant', 'Plant & Equipment'),
    ('other', 'Other'),
]


class ConstructionCostCode(models.Model):
    _name = 'construction.cost.code'
    _description = 'Construction Cost Code'
    _parent_store = True
    _order = 'code, id'
    _rec_names_search = ['code', 'name']

    code = fields.Char(required=True, index=True)
    name = fields.Char(required=True, translate=True)
    parent_id = fields.Many2one('construction.cost.code', string="Parent Code", index=True, ondelete='restrict')
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('construction.cost.code', 'parent_id', string="Sub Codes")
    cost_type = fields.Selection(COST_TYPES, required=True, default='subcontract')
    description = fields.Text()
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string="Company", index='btree_not_null')

    _code_company_uniq = models.Constraint(
        'UNIQUE (code, company_id)',
        "A cost code must be unique per company.",
    )

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for code in self:
            code.display_name = f"{code.code} {code.name}" if code.code else code.name
