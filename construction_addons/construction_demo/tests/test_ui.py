from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestConstructionUi(HttpCase):
    """ Open every construction screen on the sample data in a real browser: any JS error fails the test. """

    def _open(self, url, ready_selector='.o_view_controller'):
        code = f"""
            const until = Date.now() + 20000;
            const wait = () => {{
                if (document.querySelector('{ready_selector}') && !document.querySelector('.o_loading_indicator')) {{
                    setTimeout(() => console.log('test successful'), 500);
                }} else if (Date.now() > until) {{
                    console.error('Timeout waiting for {ready_selector} on {url}');
                }} else {{
                    setTimeout(wait, 100);
                }}
            }};
            wait();
        """
        self.browser_js(url, code, login='admin', timeout=60)

    def _action_url(self, xmlid, res_id=None):
        action = self.env.ref(xmlid)
        url = f'/odoo/action-{action.id}'
        return f'{url}/{res_id}' if res_id else url

    def test_construction_screens(self):
        job = self.env['project.project'].search([('name', 'like', 'Nguyen Residence')], limit=1)
        self.assertTrue(job, "Sample data must be installed")
        records = {
            'construction.construction_job_action': job,
            'construction.construction_estimate_action': self.env['construction.estimate'].search([('state', '=', 'won')], limit=1),
            'construction_contract.construction_variation_action': self.env['construction.variation'].search([], limit=1),
            'construction_contract.construction_progress_claim_action': self.env['construction.progress.claim'].search([('project_id', '=', job.id)], limit=1),
            'construction_subcontract.construction_subcontract_action': self.env['purchase.order'].search([('is_subcontract', '=', True)], limit=1),
            'construction_subcontract.construction_subcontract_claim_action': self.env['construction.subcontract.claim'].search([], limit=1),
            'construction_site.construction_site_diary_action': self.env['construction.site.diary'].search([], limit=1),
            'construction_site.construction_rfi_action': self.env['construction.rfi'].search([], limit=1),
            'construction_site.construction_defect_action': self.env['construction.defect'].search([], limit=1),
            'construction_site.construction_safety_incident_action': self.env['construction.safety.incident'].search([], limit=1),
            'construction_site.construction_toolbox_talk_action': self.env['construction.toolbox.talk'].search([], limit=1),
        }
        for xmlid, record in records.items():
            with self.subTest(screen=xmlid):
                self._open(self._action_url(xmlid))
                self.assertTrue(record, f"No sample record for {xmlid}")
                self._open(self._action_url(xmlid, record.id), '.o_form_view')
        for xmlid in [
            'construction.construction_job_cost_report_action',
            'construction.construction_budget_line_action',
            'construction.construction_cost_code_action',
            'construction.construction_timesheet_action',
            'construction.construction_purchase_order_action',
            'construction_subcontract.construction_subcontractor_action',
        ]:
            with self.subTest(screen=xmlid):
                self._open(self._action_url(xmlid))
