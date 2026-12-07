# Construction ERP on Odoo 20

A construction-focused ERP built **on top of** Odoo 20 Community. Odoo's code is not modified anywhere: everything lives
in this `construction_addons/` folder as separate modules, which is what keeps upgrades possible.

```
odoo-erp/
├── odoo/, addons/          ← upstream Odoo 20.0 (untouched)
└── construction_addons/    ← this ERP
    ├── construction/               core: jobs, cost codes, estimates, budgets, job costing
    ├── construction_contract/      head contract: schedule of values, variations, progress claims, retention
    ├── construction_subcontract/   subcontracts, subcontractor claims, retention held, compliance
    ├── construction_site/          site diaries, RFIs, defects, WHS incidents, toolbox talks
    ├── construction_erp/           the "profile": installs all of the above + construction defaults
    ├── construction_demo/          realistic sample data (2 jobs, 3 tenders) + browser UI test
    └── scripts/setup_demo_db.sh    one-command database setup
```

## Quick start

```bash
# PostgreSQL >= 16 is required by Odoo 20 (this machine: postgresql@18 on port 5433)
construction_addons/scripts/setup_demo_db.sh construction_erp      # ~1 minute
../odoo-venv/bin/python odoo-bin -d construction_erp --db_host=/tmp --db_port=5433 --db_user=odoo \
    --addons-path=addons,construction_addons --http-port=8070
# open http://localhost:8070 → admin / admin  (lands on the Jobs board)
```

`WITH_DEMO=0 construction_addons/scripts/setup_demo_db.sh my_client` gives the same system with no sample data.

## What construction ERPs do (research summary)

Construction ERPs (Procore, Viewpoint Vista, Jobpac, Access COINS, Archdesk, ProjectPro on Business Central) differ
from a generic ERP in that **the job is the centre of everything**, not the sales order. Common capabilities:

| Area | What it means | Where it lives here |
|---|---|---|
| Estimating / tendering | Bill of quantities by trade, markup, tender price, win/loss | `construction` → Estimating |
| Job costing | Budget vs committed vs actual vs forecast, by cost code | `construction` → Job budget, Job Cost Report |
| Cost codes | Trade breakdown used across estimates, budgets, POs, bills, timesheets | `construction` → Configuration |
| Commitments | POs and subcontracts commit cost before it is billed | `construction` + `construction_subcontract` |
| Variations / change orders | Priced scope changes that adjust contract sum, budget and programme (EOT) | `construction_contract` |
| Progress claims | Claim % complete against a schedule of values; previous claims carried forward | `construction_contract` |
| Retention | Withheld % per claim up to a cap; released at practical completion and end of DLP | `construction_contract`, `construction_subcontract` |
| Security of Payment (AU) | Payment claims, payment schedules, due dates, reasons for withholding | Claims endorse SOPA; payment schedule amount + reasons |
| GST on claims (AU) | GST payable on the full claim even when retention is withheld | Retention lines carry no GST; GST is on the gross claim |
| Subcontractor management | Subcontract packages, sub claims, retention held, licence & insurance compliance | `construction_subcontract` |
| Field / site | Daily logs, RFIs, punch lists/defects, safety | `construction_site` |
| Defects liability | DLP tracking after practical completion | Job phases + DLP dates + DLP defects |

Reviewers often describe Procore as strong in the field but weaker on financials, and Vista as the reverse. Many
contractors run both together. Here, both sides share one database: a site diary, a subcontractor claim and the job
P&L sit on the same job record.

Sources: [Procore AU – construction ERP](https://www.procore.com/en-au/library/construction-erp),
[Procore AU – construction accounting](https://www.procore.com/en-au/library/construction-accounting),
[Steadfast – construction accounting guide for Australian builders](https://www.steadfastsolutions.com.au/insights/construction-accounting-software-guide-australian-builders/),
[Access Group – construction ERP AU](https://www.theaccessgroup.com/en-au/erp/software/construction/),
[Archdesk – ERP](https://archdesk.com/en-au/solutions/erp),
[BusinessHub – cloud ERP for construction](https://businesshub.com.au/erp/cloud-erp-for-construction-features),
[Build Australia – Payapps progress claims](https://www.buildaustralia.com.au/business_insight/payapps-streamlines-progress-claims-for-australian-construction/),
[TrustRadius – Procore vs Vista](https://www.trustradius.com/compare-products/procore-vs-vista-by-viewpoint),
[Capterra – Procore vs Vista](https://www.capterra.com/compare/56250-239335/Procore-vs-Vista).

## The end-to-end flow

```
 Estimate (BOQ by cost code, markup)
     │  Mark as Won
     ▼
 Job ──────────────► Budget (cost per cost code)            ◄── approved variation cost
  │                  Schedule of Values (sell per cost code) ◄── approved variation price
  │                  Contract sum                            ◄── approved variation price
  │
  ├─ Purchase orders / Subcontracts (job + cost code) ──► COMMITTED cost
  │       └─ Subcontractor claims (% complete, retention) ──► Vendor bill ──► ACTUAL cost
  ├─ Vendor bills without PO (plant hire, etc.) ──────────────────────────► ACTUAL cost
  ├─ Timesheets on programme tasks (task cost code × hourly cost) ────────► ACTUAL cost
  │
  ├─ Variations: draft → submitted → approved (contract sum, budget, EOT days)
  ├─ Progress claims: % complete → submit (SOPA) → payment schedule → tax invoice (retention line, GST on gross)
  ├─ Retention release wizard at practical completion (½) and end of DLP (balance)
  │
  └─ Site: diaries (weather, labour, delays for EOT), RFIs, defects, WHS incidents, toolbox talks

 Phases: Tender → Pre-Construction → Construction → Practical Completion → Defects Liability → Final Completion
```

### Job cost formulas (per job and cost code)

* **Revised budget** = original budget (from the estimate) + adjustments (approved variations and transfers)
* **Committed** = confirmed purchase orders and subcontracts (excl. GST)
* **Actual** = posted vendor bills (gross of retention) + timesheet cost
* **Forecast final cost** = manual override if set, otherwise `max(revised budget, committed + actual costs not covered by a commitment)`
* **Variance** = revised budget − forecast final cost (negative = overrun)
* **Forecast margin** = revised contract sum − forecast final cost

## How it extends Odoo (no core changes)

| Technique | Example |
|---|---|
| New models | `construction.estimate`, `construction.progress.claim`, `construction.variation`… |
| Inherit existing models (`_inherit`) | `project.project` becomes a job; `purchase.order` gets `is_subcontract`; `account.move.line` gets job and cost code |
| Override + `super()` | `purchase.order.line._prepare_account_move_line` carries job and cost code from PO to bill |
| Hooks between our own modules | `construction_contract` extends `construction.estimate._apply_won_estimate_to_contract` and `project._compute_revised_contract_sum` |
| View inheritance (XPath) | Job/cost code columns added to PO and bill lines; subcontractor tab on contacts |
| Dedicated views | A construction job form/kanban, independent of the generic project form |
| SQL view report | `construction.job.cost.report` unions budgets, PO lines, bill lines and timesheets |
| Profile module | `construction_erp` = module set + defaults (home screen, no OdooBot) |

The modules are layered. A client that only needs site records can install `construction_site` alone (which pulls
in `construction`). A client without subcontractors can skip `construction_subcontract`.

## Tests

```bash
# business logic (12 tests): costing, claims, retention cap, variations, invoices, subcontract claims → bills
../odoo-venv/bin/python odoo-bin -d cx_test --db_host=/tmp --db_port=5433 --db_user=odoo \
  --addons-path=addons,construction_addons -i construction_erp \
  --test-tags '/construction,/construction_contract,/construction_subcontract' --stop-after-init

# browser sweep: opens every construction screen (list + form) on the sample data in headless Chrome
# (needs `pip install websocket-client`, which is not in Odoo's requirements.txt)
../odoo-venv/bin/python odoo-bin -d construction_erp --db_host=/tmp --db_port=5433 --db_user=odoo \
  --addons-path=addons,construction_addons --test-tags '/construction_demo' --stop-after-init --http-port=8099
```

## Not built yet (sensible next steps)

* **Payroll / award interpretation** (Odoo Enterprise only). Timesheets cost at an employee hourly rate for now
* **Plant & equipment register** with internal hire rates charged to jobs
* **Gantt programme**: Gantt is an Enterprise view. Tasks have deadlines and cost codes; the [OCA](https://github.com/OCA) `web_timeline` module is a Community alternative
* **Client portal** for claims and variation approval. Odoo's portal can expose these models
* **Cash-flow forecast** (S-curve) from the programme and claim schedule
* **Document control**: drawing register and transmittals
* **Retention trust account** reporting where state law requires it (e.g. NSW for larger contracts)
* **PDF review**: the payment claim PDF report exists but needs `wkhtmltopdf` installed to print
* **Mobile/offline site app**: the web client works on mobile browsers; a dedicated offline app would be separate
