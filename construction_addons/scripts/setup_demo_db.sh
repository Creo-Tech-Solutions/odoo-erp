#!/usr/bin/env bash
# Create a fresh Construction ERP database with Australian accounting (GST) and sample data.
#
# Usage: construction_addons/scripts/setup_demo_db.sh [db_name]
#
# Environment (defaults match a local Homebrew setup):
#   ODOO_PYTHON   python of the virtualenv with Odoo's requirements   (../odoo-venv/bin/python)
#   DB_HOST       PostgreSQL host or socket directory                  (/tmp)
#   DB_PORT       PostgreSQL port (Odoo 20 needs PostgreSQL >= 16)     (5433)
#   DB_USER       PostgreSQL user                                      (odoo)
#   WITH_DEMO     1 to load the sample jobs, 0 for an empty system     (1)
set -euo pipefail

DB_NAME="${1:-construction_erp}"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ODOO_PYTHON="${ODOO_PYTHON:-$REPO_DIR/../odoo-venv/bin/python}"
DB_HOST="${DB_HOST:-/tmp}"
DB_PORT="${DB_PORT:-5433}"
DB_USER="${DB_USER:-odoo}"
WITH_DEMO="${WITH_DEMO:-1}"

OPTS=(-d "$DB_NAME" --db_host="$DB_HOST" --db_port="$DB_PORT" --db_user="$DB_USER"
      --addons-path="$REPO_DIR/addons,$REPO_DIR/construction_addons")
ODOO=("$ODOO_PYTHON" "$REPO_DIR/odoo-bin" "${OPTS[@]}")
ODOO_SHELL=("$ODOO_PYTHON" "$REPO_DIR/odoo-bin" shell "${OPTS[@]}")

echo "==> Dropping $DB_NAME if it exists"
DROPDB="$(command -v dropdb || true)"
[ -x /opt/homebrew/opt/postgresql@18/bin/dropdb ] && DROPDB=/opt/homebrew/opt/postgresql@18/bin/dropdb
"$DROPDB" -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" --if-exists "$DB_NAME"

echo "==> Creating database with base"
"${ODOO[@]}" -i base --stop-after-init --log-level=warn

echo "==> Configuring the company for Australia (AUD, GST)"
"${ODOO_SHELL[@]}" --no-http --log-level=warn <<'PY'
company = env.company
aud = env.ref('base.AUD')
aud.active = True
company.write({
    'name': 'Creo Constructions Pty Ltd',
    'country_id': env.ref('base.au').id,
    'currency_id': aud.id,
    'state_id': env['res.country.state'].search([('code', '=', 'NSW'), ('country_id.code', '=', 'AU')], limit=1).id,
    'street': '1 Builder Way', 'city': 'Sydney', 'zip': '2000',
})
env.ref('base.user_admin').tz = 'Australia/Sydney'
env.cr.commit()
PY

echo "==> Installing accounting with the Australian chart of accounts"
"${ODOO[@]}" -i l10n_au --stop-after-init --log-level=warn
"${ODOO_SHELL[@]}" --no-http --log-level=warn <<'PY'
if not env.company.chart_template:
    env['account.chart.template'].try_loading('au', env.company, install_demo=False)
    env.cr.commit()
PY

MODULE=construction_erp
[ "$WITH_DEMO" = "1" ] && MODULE=construction_demo
echo "==> Installing $MODULE"
"${ODOO[@]}" -i "$MODULE" --stop-after-init --log-level=warn

echo "==> Done. Start the server with:"
echo "    ${ODOO[*]} --http-port=8070"
echo "    then open http://localhost:8070 and log in as admin / admin"
