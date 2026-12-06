"""Run before Odoo updates the module graph for an existing installation."""

from odoo.upgrade import util


def migrate(cr, version):
    old_name = "cst_audittrail"
    new_name = "cst_audit_trail"
    cr.execute(
        "SELECT name FROM ir_module_module WHERE name IN (%s, %s)",
        (old_name, new_name),
    )
    existing_names = {name for (name,) in cr.fetchall()}
    if old_name not in existing_names:
        return
    if new_name in existing_names:
        raise RuntimeError(
            "Both Audit Trail module names are registered. Restore the backup "
            "from before the Apps list refresh and run the migration first."
        )
    util.rename_module(cr, old_name, new_name)
