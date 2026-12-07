""" Sample data for the construction ERP, built through the real business methods
so that every figure (budgets, commitments, claims, retention, costs) is consistent. """
from datetime import timedelta

from odoo import Command, fields


def _construction_demo_post_init(env):
    env = env(context=dict(env.context, tracking_disable=True, mail_create_nolog=True, mail_notrack=True))
    today = fields.Date.context_today(env['res.users'])
    company = env.company

    def code(number):
        return env.ref(f'construction.cost_code_{number}')

    def ago(days):
        return today - timedelta(days=days)

    state_nsw = env['res.country.state'].search([('code', '=', 'NSW'), ('country_id.code', '=', 'AU')], limit=1)
    country_au = env.ref('base.au')

    # ------------------------------------------------------------------
    # People
    # ------------------------------------------------------------------
    Partner = env['res.partner']
    nguyen = Partner.create({'name': 'David & Mai Nguyen', 'email': 'nguyen.family@example.com',
                             'city': 'Castle Hill', 'state_id': state_nsw.id, 'country_id': country_au.id})
    harbour = Partner.create({'name': 'Harbour Developments Pty Ltd', 'is_company': True,
                              'email': 'projects@harbourdev.example.com', 'city': 'Parramatta',
                              'state_id': state_nsw.id, 'country_id': country_au.id})
    council = Partner.create({'name': 'Coastal Shire Council', 'is_company': True, 'city': 'Gosford',
                              'state_id': state_nsw.id, 'country_id': country_au.id})
    bayview = Partner.create({'name': 'Bayview Property Group', 'is_company': True})
    architect = Partner.create({'name': 'Linea Architects', 'is_company': True, 'email': 'studio@linea.example.com'})
    engineer = Partner.create({'name': 'Strata Structural Engineers', 'is_company': True})

    far_future = today + timedelta(days=400)
    subcontractor_specs = [
        ('Ironbark Concreting Pty Ltd', '05', far_future, far_future, '254771C'),
        ('Sparky Electrical Services', '14', far_future, far_future, '198345C'),
        ('Bayside Plumbing & Drainage', '13', today + timedelta(days=12), far_future, '301122C'),
        ('Southern Cross Roofing', '10', ago(20), far_future, '277410C'),
        ('Precision Plaster & Linings', '17', far_future, far_future, False),
        ('Hills Timber Frames', '09', far_future, far_future, '211980C'),
    ]
    subs = {}
    for name, trade, pl_expiry, wc_expiry, licence in subcontractor_specs:
        subs[trade] = Partner.create({
            'name': name,
            'is_company': True,
            'is_subcontractor': True,
            'trade_cost_code_ids': [Command.link(code(trade).id)],
            'contractor_licence_number': licence,
            'contractor_licence_expiry': far_future if licence else False,
            'public_liability_expiry': pl_expiry,
            'workers_comp_expiry': wc_expiry,
            'state_id': state_nsw.id,
            'country_id': country_au.id,
        })
    supplier = Partner.create({'name': 'BuildMart Trade Supplies', 'is_company': True})
    plant_hire = Partner.create({'name': 'Kennards-style Plant Hire Co', 'is_company': True})

    site_manager = env['res.users'].create({
        'name': 'Sam Walker (Site Manager)',
        'login': 'sam.walker@example.com',
        'group_ids': [Command.link(env.ref('construction.group_construction_user').id)],
    })
    carpenters = env['hr.employee'].create([
        {'name': 'Liam O\'Brien', 'job_title': 'Leading Hand Carpenter', 'hourly_cost': 78.0},
        {'name': 'Josh Tran', 'job_title': 'Carpenter', 'hourly_cost': 65.0},
        {'name': 'Ella Morris', 'job_title': 'Apprentice Carpenter', 'hourly_cost': 38.0},
    ])

    service = env['product.product'].create({
        'name': 'Subcontract Works',
        'type': 'service',
        'purchase_method': 'purchase',
        'supplier_taxes_id': [Command.set(company.account_purchase_tax_id.ids)],
    })
    materials = env['product.product'].create([
        {'name': 'Plasterboard 10mm 2400x1200', 'type': 'consu', 'standard_price': 14.5,
         'supplier_taxes_id': [Command.set(company.account_purchase_tax_id.ids)]},
        {'name': 'H2 Treated Pine 90x45 (lm)', 'type': 'consu', 'standard_price': 6.8,
         'supplier_taxes_id': [Command.set(company.account_purchase_tax_id.ids)]},
    ])

    # ------------------------------------------------------------------
    # Estimates
    # ------------------------------------------------------------------
    Estimate = env['construction.estimate']
    nguyen_boq = [
        ('01', 'Site establishment, amenities, fencing, insurances', 1, 'item', 24000),
        ('02', 'Demolish existing fibro cottage incl. asbestos removal', 1, 'item', 18500),
        ('03', 'Bulk excavation and site cut', 180, 'm3', 65),
        ('05', 'Waffle pod slab incl. pump, formwork and finishing', 210, 'm2', 185),
        ('06', 'Reinforcement supply and fix', 1, 'item', 9800),
        ('09', 'Wall and roof framing, supply and install', 1, 'item', 72000),
        ('10', 'Colorbond roof, gutters and downpipes', 240, 'm2', 95),
        ('11', 'Aluminium windows and external doors', 1, 'item', 38500),
        ('12', 'Wet area waterproofing', 4, 'room', 1650),
        ('13', 'Plumbing and drainage rough-in and fit-off', 1, 'item', 42000),
        ('14', 'Electrical rough-in, fit-off and solar-ready switchboard', 1, 'item', 36000),
        ('17', 'Plasterboard linings and cornice', 620, 'm2', 38),
        ('18', 'Kitchen, laundry and vanity joinery', 1, 'item', 46000),
        ('19', 'Floor and wall tiling', 145, 'm2', 110),
        ('20', 'Internal and external painting', 1, 'item', 21500),
        ('21', 'Engineered timber and carpet', 160, 'm2', 85),
        ('22', 'Driveway, paths and turf', 1, 'item', 19500),
        ('90', 'Builder\'s contingency', 1, 'item', 15000),
    ]

    def boq_lines(rows, markup):
        lines = []
        current_section = None
        for number, name, qty, unit, rate in rows:
            section = code(number).name
            if section != current_section:
                lines.append(Command.create({'display_type': 'line_section', 'name': section}))
                current_section = section
            lines.append(Command.create({
                'cost_code_id': code(number).id, 'name': name, 'quantity': qty,
                'unit_cost': rate, 'markup_percent': markup,
            }))
        return lines

    est_nguyen = Estimate.create({
        'title': 'Nguyen Residence – Two-Storey New Home',
        'partner_id': nguyen.id,
        'date': ago(150),
        'tender_due_date': ago(140),
        'default_markup': 18.0,
        'line_ids': boq_lines(nguyen_boq, 18.0),
        'inclusions': '<ul><li>Design per Linea Architects drawings Rev C</li><li>BASIX commitments</li><li>Home Building Compensation Fund insurance</li></ul>',
        'exclusions': '<ul><li>Rock excavation (provisional sum)</li><li>Council and long service levy fees</li><li>Landscaping beyond turf</li></ul>',
    })
    est_nguyen.action_submit()
    est_nguyen.action_mark_won()
    job = est_nguyen.project_id

    Estimate.create({
        'title': 'Coastal Council – Beach Amenities Block',
        'partner_id': council.id,
        'date': ago(10),
        'tender_due_date': today + timedelta(days=9),
        'default_markup': 12.0,
        'line_ids': boq_lines([
            ('01', 'Preliminaries', 1, 'item', 18000),
            ('05', 'Concrete slab and plinths', 85, 'm2', 240),
            ('07', 'Blockwork walls', 140, 'm2', 165),
            ('13', 'Hydraulic services', 1, 'item', 52000),
            ('14', 'Electrical and lighting', 1, 'item', 21000),
            ('19', 'Wall and floor tiling', 110, 'm2', 125),
        ], 12.0),
    }).action_submit()
    Estimate.create({
        'title': 'Bayview Duplex',
        'partner_id': bayview.id,
        'date': ago(60),
        'default_markup': 15.0,
        'state': 'lost',
        'lost_reason': 'Price – client went with lower tender',
        'line_ids': boq_lines([
            ('01', 'Preliminaries', 1, 'item', 30000),
            ('09', 'Framing', 1, 'item', 95000),
            ('13', 'Plumbing', 1, 'item', 61000),
        ], 15.0),
    })

    # ------------------------------------------------------------------
    # Job 1: Nguyen Residence (under construction)
    # ------------------------------------------------------------------
    job.write({
        'site_street': '14 Wattle Grove',
        'site_city': 'Castle Hill',
        'site_state_id': state_nsw.id,
        'site_zip': '2154',
        'lot_details': 'Lot 12 DP 254781',
        'building_permit': 'CDC-2026-0412',
        'contract_reference': 'HIA NSW Lump Sum Contract',
        'contract_date': ago(135),
        'date_start': ago(120),
        'practical_completion_date': today + timedelta(days=150),
        'site_manager_id': site_manager.id,
        'contract_admin_id': env.user.id,
        'superintendent_id': architect.id,
        'architect_id': architect.id,
        'retention_percent': 5.0,
        'retention_cap_percent': 5.0,
        'claim_payment_days': 10,
        'construction_phase': 'construction',
    })

    # Programme (tasks costed to cost codes)
    task_specs = [
        ('Site establishment & demolition', '01', -120, -100, True),
        ('Excavation & site cut', '03', -100, -90, True),
        ('Slab pour', '05', -90, -75, True),
        ('Ground floor frame', '09', -74, -55, True),
        ('First floor frame & roof trusses', '09', -54, -35, True),
        ('Roof cover & windows (lock-up)', '10', -34, -10, True),
        ('Services rough-in', '14', -12, 10, False),
        ('Plasterboard & linings', '17', 10, 35, False),
        ('Fixing & joinery', '18', 35, 70, False),
        ('Tiling & waterproofing', '19', 50, 80, False),
        ('Painting', '20', 80, 110, False),
        ('Floor coverings & fit-off', '21', 110, 135, False),
        ('External works & handover', '22', 125, 150, False),
    ]
    tasks = {}
    for name, number, start, end, done in task_specs:
        tasks[name] = env['project.task'].create({
            'name': name,
            'project_id': job.id,
            'construction_cost_code_id': code(number).id,
            'date_deadline': today + timedelta(days=end),
            'user_ids': [Command.link(site_manager.id)],
            'state': '1_done' if done else '01_in_progress',
        })

    # Own labour (carpentry) via timesheets
    timesheet_vals = []
    for days_back in range(70, 35, -1):
        if (today - timedelta(days=days_back)).weekday() >= 5:
            continue
        task = tasks['Ground floor frame'] if days_back > 54 else tasks['First floor frame & roof trusses']
        for employee in carpenters:
            timesheet_vals.append({
                'name': 'Framing', 'project_id': job.id, 'task_id': task.id,
                'employee_id': employee.id, 'unit_amount': 8, 'date': ago(days_back),
            })
    env['account.analytic.line'].create(timesheet_vals)

    # Subcontracts
    def subcontract(partner, number, amount, scope, date_days_ago):
        order = env['purchase.order'].create({
            'partner_id': partner.id,
            'construction_job_id': job.id,
            'is_subcontract': True,
            'date_order': fields.Datetime.now() - timedelta(days=date_days_ago),
            'subcontract_retention_percent': 5.0,
            'subcontract_retention_cap_percent': 5.0,
            'subcontract_scope': scope,
            'order_line': [Command.create({
                'product_id': service.id, 'name': code(number).name, 'product_qty': 1,
                'price_unit': amount, 'construction_cost_code_id': code(number).id,
            })],
        })
        order.button_confirm()
        return order

    sc_concrete = subcontract(subs['05'], '05', 40100, '<p>Waffle pod slab complete incl. pump, formwork, finishing and curing.</p>', 95)
    sc_electrical = subcontract(subs['14'], '14', 37800, '<p>Electrical rough-in and fit-off per E-01 to E-04.</p>', 60)
    sc_plumbing = subcontract(subs['13'], '13', 43500, '<p>Drainage, water and gas rough-in and fit-off.</p>', 60)
    subcontract(subs['10'], '10', 23800, '<p>Colorbond roof, sarking, gutters and downpipes.</p>', 45)

    def sub_claim(order, percent, days_back, bill=True):
        claim = env['construction.subcontract.claim'].create({
            'order_id': order.id, 'claim_date': ago(days_back), 'period_end': ago(days_back),
            'supplier_reference': f'INV-{order.partner_id.id}{days_back}',
        })
        claim.line_ids.percent_complete = percent
        claim.claimed_amount = claim.net_payable
        if bill:
            claim.action_approve()
            claim.action_create_bill()
            claim.bill_id.invoice_date = ago(days_back)
            claim.bill_id.action_post()
        return claim

    sub_claim(sc_concrete, 60, 85)
    sub_claim(sc_concrete, 100, 72)
    sub_claim(sc_electrical, 40, 8)
    sub_claim(sc_plumbing, 35, 2, bill=False)

    # Materials purchase, received and billed
    po_materials = env['purchase.order'].create({
        'partner_id': supplier.id,
        'construction_job_id': job.id,
        'order_line': [
            Command.create({'product_id': materials[1].id, 'product_qty': 2600, 'price_unit': 6.8,
                            'construction_cost_code_id': code('09').id}),
            Command.create({'product_id': materials[0].id, 'product_qty': 420, 'price_unit': 14.5,
                            'construction_cost_code_id': code('17').id}),
        ],
    })
    po_materials.button_confirm()
    po_materials.order_line[0].qty_received = 2600
    po_materials.action_create_invoice()
    bill = po_materials.invoice_ids[:1]
    bill.invoice_date = ago(50)
    bill.invoice_line_ids.filtered(lambda l: l.quantity == 0).unlink()
    bill.action_post()

    # Direct bills (no purchase order): plant hire and demolition
    for partner, number, amount, label, days_back in [
        (plant_hire, '23', 6850, 'Excavator 5t and tipper hire', 98),
        (plant_hire, '23', 2400, 'Scissor lift hire 2 weeks', 30),
        (supplier, '02', 19900, 'Demolition and asbestos removal', 112),
        (supplier, '01', 11200, 'Site amenities, fencing, skip bins', 110),
    ]:
        direct = env['account.move'].create({
            'move_type': 'in_invoice',
            'partner_id': partner.id,
            'invoice_date': ago(days_back),
            'invoice_line_ids': [Command.create({
                'name': label, 'quantity': 1, 'price_unit': amount,
                'tax_ids': [Command.set(company.account_purchase_tax_id.ids)],
                'construction_job_id': job.id, 'construction_cost_code_id': code(number).id,
            })],
        })
        direct.action_post()

    # Variations
    Variation = env['construction.variation']
    var_rock = Variation.create({
        'project_id': job.id, 'title': 'Rock excavation – provisional sum adjustment', 'origin': 'latent',
        'date': ago(96), 'amount': 14850, 'cost_estimate': 12100, 'cost_code_id': code('03').id,
        'time_extension_days': 4, 'description': '<p>Sandstone encountered at 600mm across the rear of the site. 66m³ rock removal at agreed rate.</p>',
    })
    var_rock.action_submit()
    var_rock.write({'approved_by': 'David Nguyen'})
    var_rock.action_approve()
    var_stone = Variation.create({
        'project_id': job.id, 'title': 'Upgrade kitchen benchtops to 40mm engineered stone', 'origin': 'client',
        'date': ago(30), 'amount': 8600, 'cost_estimate': 6900, 'cost_code_id': code('18').id,
    })
    var_stone.action_submit()
    var_stone.write({'approved_by': 'Mai Nguyen'})
    var_stone.action_approve()
    var_power = Variation.create({
        'project_id': job.id, 'title': 'Additional power points and EV charger circuit', 'origin': 'client',
        'date': ago(6), 'amount': 3950, 'cost_estimate': 3100, 'cost_code_id': code('14').id, 'time_extension_days': 1,
    })
    var_power.action_submit()
    Variation.create({
        'project_id': job.id, 'title': 'Change ensuite tiles to client-selected range', 'origin': 'client',
        'date': ago(1), 'amount': 2200, 'cost_estimate': 1750, 'cost_code_id': code('19').id,
    })

    # Progress claims to the client
    Claim = env['construction.progress.claim']

    def head_claim(percents, days_back, certify_delta=0.0, invoice=True, post=True):
        claim = Claim.create({'project_id': job.id, 'claim_date': ago(days_back), 'period_end': ago(days_back)})
        for line in claim.line_ids:
            key = line.contract_item_id.variation_id or line.contract_item_id.cost_code_id
            if key in percents:
                line.percent_complete = percents[key]
        claim.action_submit()
        if invoice:
            claim.certified_amount = claim.net_claim + certify_delta
            claim.action_certify()
            claim.action_create_invoice()
            if post:
                claim.invoice_id.action_post()
        return claim

    head_claim({code('01'): 40, code('02'): 100, code('03'): 100, code('05'): 100, code('06'): 100,
                var_rock: 100}, 70)
    head_claim({code('01'): 65, code('02'): 100, code('03'): 100, code('05'): 100, code('06'): 100,
                code('09'): 100, code('10'): 60, code('11'): 50, var_rock: 100}, 38, certify_delta=-1500)
    head_claim({code('01'): 75, code('02'): 100, code('03'): 100, code('05'): 100, code('06'): 100,
                code('09'): 100, code('10'): 100, code('11'): 100, code('13'): 30, code('14'): 35,
                var_rock: 100}, 3, invoice=False)

    # Site diaries for the last two weeks
    weather_cycle = ['fine', 'fine', 'overcast', 'rain', 'fine', 'heat', 'fine', 'overcast', 'heavy_rain', 'fine']
    diary_vals = []
    for index, days_back in enumerate(range(14, 0, -1)):
        date = ago(days_back)
        if date.weekday() >= 5:
            continue
        weather = weather_cycle[index % len(weather_cycle)]
        washed_out = weather == 'heavy_rain'
        diary_vals.append({
            'project_id': job.id,
            'date': date,
            'author_id': site_manager.id,
            'state': 'submitted' if days_back > 1 else 'draft',
            'weather': weather,
            'temperature_max': 34 if weather == 'heat' else 24,
            'site_closed': washed_out,
            'delay_hours': 8 if washed_out else (3 if weather == 'rain' else 0),
            'delay_cause': 'weather' if weather in ('rain', 'heavy_rain') else False,
            'delay_notes': 'Heavy rain from 6am, site saturated, no access for trades.' if washed_out else False,
            'work_performed': '<p>Electrical rough-in level 1; plumbing rough-in ground floor; window flashings.</p>',
            'deliveries': 'Plasterboard delivery (BuildMart) – stored in garage under cover.' if index == 3 else False,
            'visitors': 'Certifier – pre-plaster inspection booked.' if index == 6 else False,
            'labour_line_ids': [] if washed_out else [
                Command.create({'cost_code_id': code('14').id, 'partner_id': subs['14'].id, 'headcount': 2, 'hours': 8, 'activity': 'Rough-in L1'}),
                Command.create({'cost_code_id': code('13').id, 'partner_id': subs['13'].id, 'headcount': 2, 'hours': 7.5, 'activity': 'Rough-in GF'}),
                Command.create({'cost_code_id': code('09').id, 'headcount': 2, 'hours': 8, 'activity': 'Window flashings, fix-outs'}),
            ],
        })
    env['construction.site.diary'].create(diary_vals)

    # RFIs
    Rfi = env['construction.rfi']
    rfi1 = Rfi.create({
        'project_id': job.id, 'subject': 'Beam size at grid C/4 conflicts with ducting',
        'assigned_partner_id': engineer.id, 'drawing_reference': 'S-102 Rev B', 'cost_code_id': code('09').id,
        'question': '<p>The 360UB beam at C/4 clashes with the kitchen rangehood duct route shown on M-01. Can the beam be lowered or penetrated?</p>',
        'date_required': ago(20), 'cost_impact': True,
    })
    rfi1.action_issue()
    rfi1.answer = '<p>Provide 150mm penetration per detail SK-07 attached. No change to beam size.</p>'
    rfi1.action_answer()
    rfi2 = Rfi.create({
        'project_id': job.id, 'subject': 'Confirm floor waste locations in ensuite', 'priority': '1',
        'assigned_partner_id': architect.id, 'drawing_reference': 'A-210', 'cost_code_id': code('13').id,
        'question': '<p>Drawing A-210 shows a linear drain, the hydraulic plan shows a centre waste. Please confirm.</p>',
        'date_required': ago(2), 'time_impact': True,
    })
    rfi2.action_issue()
    rfi3 = Rfi.create({
        'project_id': job.id, 'subject': 'Paint colour schedule for external cladding',
        'assigned_partner_id': architect.id, 'cost_code_id': code('20').id,
        'question': '<p>Please issue the external colour schedule; painter starts in 10 weeks.</p>',
        'date_required': today + timedelta(days=14),
    })
    rfi3.action_issue()

    # Defects / QA items
    Defect = env['construction.defect']
    Defect.create([
        {'project_id': job.id, 'title': 'Slab edge honeycombing at north-east corner', 'defect_type': 'qa',
         'location': 'Slab NE corner', 'cost_code_id': code('05').id, 'responsible_partner_id': subs['05'].id,
         'priority': '2', 'date_due': ago(40), 'stage': 'closed'},
        {'project_id': job.id, 'title': 'Missing noggings behind vanity', 'defect_type': 'qa',
         'location': 'Level 1 – Bathroom 2', 'cost_code_id': code('09').id, 'priority': '1',
         'date_due': today + timedelta(days=5), 'stage': 'in_progress'},
        {'project_id': job.id, 'title': 'Window W07 flashing not lapped correctly', 'defect_type': 'qa',
         'location': 'Level 1 – Bed 3', 'cost_code_id': code('11').id, 'priority': '2',
         'date_due': today + timedelta(days=2), 'stage': 'open'},
    ])

    # WHS
    env['construction.safety.incident'].create({
        'project_id': job.id, 'title': 'Unsecured sheet of plywood lifted by wind', 'incident_type': 'near_miss',
        'severity': 'medium', 'date': fields.Datetime.now() - timedelta(days=9), 'location': 'Level 1 deck',
        'description': '<p>A sheet of formply on the L1 deck was lifted by a wind gust and landed inside the site fence. Nobody was hit.</p>',
        'immediate_action': '<p>Area cleared, all loose sheets strapped down.</p>',
        'corrective_action': '<p>Toolbox talk on securing materials at height; wind check added to daily pre-start.</p>',
        'state': 'closed',
    })
    talk = env['construction.toolbox.talk'].create({
        'project_id': job.id, 'name': 'Securing materials at height and wind', 'date': ago(8),
        'presenter_id': site_manager.id,
        'content': '<p>Following near miss INC: strap sheet materials, check BOM wind forecast at pre-start, exclusion zones below.</p>',
        'attendee_ids': [Command.create({'name': name, 'partner_id': partner.id if partner else False, 'signed': True})
                         for name, partner in [("Liam O'Brien", None), ('Josh Tran', None), ('Ella Morris', None),
                                               ('Ravi (Sparky Electrical)', subs['14']), ('Tom (Bayside Plumbing)', subs['13'])]],
    })
    talk.message_post(body="Attendance sheet scanned and filed.")

    # ------------------------------------------------------------------
    # Job 2: Harbour Townhouses (practical completion, retention held, DLP defects)
    # ------------------------------------------------------------------
    job2 = env['project.project'].create({
        'name': 'Harbour Townhouses – 6 Units',
        'is_construction_job': True,
        'partner_id': harbour.id,
        'contract_type': 'design_construct',
        'contract_reference': 'AS 4902-2000 D&C',
        'contract_sum': 2380000,
        'site_street': '88-92 Station Street',
        'site_city': 'Wentworthville',
        'site_state_id': state_nsw.id,
        'site_zip': '2145',
        'date_start': ago(420),
        'practical_completion_date': ago(20),
        'retention_percent': 10.0,
        'retention_cap_percent': 5.0,
        'claim_payment_days': 15,
        'superintendent_id': architect.id,
        'construction_phase': 'construction',
    })
    budget2 = [('01', 165000), ('05', 310000), ('07', 120000), ('09', 285000), ('10', 98000), ('11', 142000),
               ('13', 188000), ('14', 156000), ('17', 126000), ('18', 160000), ('19', 88000), ('20', 74000),
               ('22', 95000)]
    env['construction.budget.line'].create([
        {'project_id': job2.id, 'cost_code_id': code(number).id, 'name': code(number).name, 'original_budget': amount}
        for number, amount in budget2
    ])
    contract_total = 2380000
    budget_total = sum(amount for _number, amount in budget2)
    env['construction.contract.item'].create([
        {'project_id': job2.id, 'cost_code_id': code(number).id, 'name': code(number).name,
         'sequence': int(number), 'amount': round(amount * contract_total / budget_total, 2)}
        for number, amount in budget2
    ])
    item_total = sum(job2.contract_item_ids.mapped('amount'))
    job2.contract_item_ids[-1:].amount += contract_total - item_total

    for days_back, percent in [(300, 25), (210, 55), (120, 85), (25, 100)]:
        claim = Claim.create({'project_id': job2.id, 'claim_date': ago(days_back), 'period_end': ago(days_back)})
        claim.line_ids.percent_complete = percent
        claim.action_submit()
        claim.action_certify()
        claim.action_create_invoice()
        claim.invoice_id.action_post()
    # Actual costs for job 2 as summarised supplier bills per trade
    for number, amount in budget2:
        variance = {'05': 1.06, '13': 1.09, '18': 0.97}.get(number, 1.0)
        env['account.move'].create({
            'move_type': 'in_invoice',
            'partner_id': supplier.id,
            'invoice_date': ago(30),
            'invoice_line_ids': [Command.create({
                'name': f'{code(number).name} – final account', 'quantity': 1, 'price_unit': round(amount * variance, 2),
                'tax_ids': [Command.set(company.account_purchase_tax_id.ids)],
                'construction_job_id': job2.id, 'construction_cost_code_id': code(number).id,
            })],
        }).action_post()
    job2.action_phase_practical_completion()
    job2.actual_practical_completion_date = ago(18)
    job2.action_phase_defects_liability()
    Defect.create([
        {'project_id': job2.id, 'title': 'Sticking sliding door Unit 3', 'defect_type': 'dlp', 'location': 'Unit 3 – Living',
         'cost_code_id': code('11').id, 'priority': '1', 'date_due': today + timedelta(days=14), 'stage': 'open'},
        {'project_id': job2.id, 'title': 'Hairline crack in cornice Unit 5', 'defect_type': 'dlp', 'location': 'Unit 5 – Bed 1',
         'cost_code_id': code('17').id, 'responsible_partner_id': subs['17'].id, 'priority': '0',
         'date_due': today + timedelta(days=21), 'stage': 'ready'},
        {'project_id': job2.id, 'title': 'Leaking shower screen seal Unit 1', 'defect_type': 'dlp', 'location': 'Unit 1 – Ensuite',
         'cost_code_id': code('13').id, 'responsible_partner_id': subs['13'].id, 'priority': '2',
         'date_due': today + timedelta(days=3), 'stage': 'in_progress'},
    ])
