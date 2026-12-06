# Design

Use Odoo's `rename_module` utility before the module graph loads. Keep the existing model and table and migrate module metadata and external identifier ownership in place. A database where both technical names are registered needs review before migration to avoid merging unrelated metadata. Fresh installations require no migration.
