## ADDED Requirements

### Requirement: Stable Audit Trail records across the technical rename

Audit Trail MUST use the technical name `cst_audit_trail` while preserving existing audit events and module-owned records during upgrade.

#### Scenario: COMP-001 Upgrade an existing installation

- **WHEN** the pre-upgrade script is run on a database with the previous Audit Trail module
- **THEN** the module and its external identifiers use the new namespace
- **AND** existing audit events and referenced records retain their IDs

#### Scenario: COMP-002 Install Custodia on a fresh database

- **WHEN** Custodia Core Suite is installed on a fresh database
- **THEN** its dependency graph installs `cst_audit_trail`
