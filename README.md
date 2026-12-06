# Custodia para Odoo 19

Custodia es un conjunto modular para gobernanza, cumplimiento, riesgos y seguridad de mangrovex. La entrega del Sprint 17 contiene diecinueve addons y tres entradas de instalación: Custodia Essentials, Custodia Core Suite y Custodia Freight. Consultar `SPRINT17.md` para instalar Essentials y ampliar a Core Suite en la misma base.

El núcleo es genérico y los catálogos y políticas se configuran por compañía. La vertical de agentes de carga, `cst_freight_forwarder`, se instala de forma opcional y utiliza los servicios del núcleo.

Las licencias se declaran en los manifests de cada addon. Los textos de licencia incluidos se conservan en el paquete.

### Upgrading the Audit Trail technical name on Odoo 19

For an existing database, back up the database and test the upgrade on a copy.
Stop Odoo, deploy the updated add-ons, then run the following command with the
usual database and add-ons configuration before refreshing the Apps list or
starting the server normally. Use [Odoo Upgrade Utils](https://www.odoo.com/documentation/19.0/developer/reference/upgrades/upgrade_utils.html)
on the upgrade path.

```sh
./odoo-bin -c /path/to/odoo.conf -d DATABASE -u base,cst_audit_trail \
  --upgrade-path=/path/to/upgrade-util/src \
  --pre-upgrade-scripts=/path/to/custodia/tools/pre-rename-audit-trail.py \
  --stop-after-init
```

This migrates `cst_audittrail` to `cst_audit_trail` in place. Fresh databases
install the renamed add-on directly. Update any external integrations that
refer to the previous module name or its XML ID namespace.
