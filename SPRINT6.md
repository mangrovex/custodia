# Custodia 19.0.1.6.0

El Sprint 6 conserva los once addons del Sprint 5 y añade `cst_incident`. El nuevo addon gestiona el reporte, la investigación, el tratamiento y el cierre independiente de incidentes de seguridad.

El módulo utiliza modelos y pantallas genéricos de Custodia. Los ejemplos de prueba son sintéticos.

## Uso

1. Asignar Custodia Incident Handler a quienes registran incidentes y Custodia Incident Reviewer a quienes revisan cierres. Los incidentes son restringidos por defecto. El grupo Custodia Restricted Incident Access concede acceso a esa clasificación dentro de las compañías permitidas. Las evidencias mantienen sus propios permisos.
2. Registrar fecha, tipo, severidad, propietario y descripción. Opcionalmente vincular un proceso, riesgo, control, tercero o hallazgo. El vínculo con terceros requiere el acceso del Sprint 5.
3. El propietario inicia la investigación, documenta el análisis y pasa a tratamiento. Antes de proponer el cierre, registra tratamiento, lecciones aprendidas y la decisión de comunicación. Si hubo comunicación, indica destinatario y fecha. Los incidentes altos y críticos requieren evidencia aprobada.
4. Un revisor independiente aprueba el cierre o devuelve el caso a tratamiento. El autor, el propietario y quien presentó el cierre quedan excluidos de aprobarlo. El cierre protege los campos y registra fecha, actor y evento de auditoría.

Los filtros separan los incidentes abiertos y vencidos. El registro de comunicaciones es manual y el addon no transmite avisos a terceros.

## Instalación

Se validó una instalación limpia de los doce addons en Odoo Community 19.0-20261203 y PostgreSQL 17.12 mediante contenedores aislados. La suite acumulativa registró 21 pruebas, 0 fallos y 0 errores. Las tres pruebas nuevas cubren cierre independiente y auditoría, evidencia y comunicaciones para incidentes de severidad alta, y acceso a incidentes restringidos. Enterprise y las migraciones de bases existentes quedan fuera de esta validación.

Agregar la carpeta addons a addons_path. En una base de pruebas con HTTP habilitado:

```sh
odoo -d custodia_sprint6 -i cst_document,cst_governance,cst_incident --without-demo=all \
  --test-enable --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control,/cst_assessment,/cst_third_party,/cst_incident \
  --stop-after-init
```
