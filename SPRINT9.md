# Custodia 19.0.1.9.0

Sprint 9 conserva los catorce addons del Sprint 8 e incorpora `cst_management`. Añade un tablero operativo, actas de revisión por la dirección con indicadores congelados y seguimiento de decisiones.

El módulo utiliza modelos y pantallas genéricos de Custodia. Los ejemplos de prueba son sintéticos.

## Indicadores

| Indicador | Criterio |
|---|---|
| Riesgos residuales altos | Riesgos aprobados con puntuación residual de al menos 15 en la escala de 1 a 25. |
| Pruebas de control por verificar | Pruebas en revisión. |
| Evaluaciones vencidas | Evaluaciones abiertas con vencimiento anterior a hoy. |
| Renovaciones de terceros pendientes | Última decisión aprobada con fecha de reevaluación en el día de hoy o anterior. |
| Incidentes altos o críticos abiertos | Incidentes de nivel alto o crítico aún abiertos. |
| Auditorías en seguimiento | Auditorías emitidas con seguimiento sin cerrar. |
| CAPA vencidas | Acciones abiertas con plazo anterior a hoy. |

El tablero consulta una compañía habilitada y abre los registros filtrados de cada indicador. Los conteos respetan los permisos del usuario. Las áreas sin permiso aparecen como no disponibles. Los permisos de registro pueden reducir los resultados visibles.

## Revisión por la dirección

1. Asignar Custodia Management Coordinator al presidente y a los responsables de decisiones. Asignar Custodia Management Approver al aprobador independiente.
2. Registrar fecha, período, asistentes, insumos y conclusiones. Crear decisiones en el borrador con responsable, fecha y vínculo opcional a CAPA.
3. Para presentar un acta con un corte oficial, el presidente necesita además acceso a terceros, incidentes restringidos, auditorías internas y CAPA. El corte representa el momento del envío. Las fechas del período describen la reunión y no reconstruyen estados históricos.
4. El aprobador puede aprobar o devolver el acta. El acta aprobada conserva los valores del corte y se comparte como agregado con los usuarios de gestión de la compañía. Ese permiso no concede acceso a los registros fuente.
5. Los responsables registran el resultado y completan sus decisiones. Una CAPA vinculada debe estar cerrada. El aprobador cierra el seguimiento cuando se completan todas las decisiones. El filtro de vencidas facilita el seguimiento.

## Instalación

Se validó una instalación limpia de los quince addons en contenedores con Odoo Community 19.0-20261203 y PostgreSQL 17.12. La suite acumulativa registró 29 pruebas, 0 fallos y 0 errores. Los casos nuevos cubren conteos por compañía, permisos de consulta, requisitos del corte oficial, persistencia del corte, aprobación independiente y cierre de decisiones. Enterprise y las migraciones de bases existentes quedaron fuera de esta validación.

Agregar la carpeta addons a addons_path. En una base de pruebas con HTTP habilitado:

```sh
odoo -d custodia_sprint9 -i cst_document,cst_governance,cst_management --without-demo=all \
  --test-enable --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control,/cst_assessment,/cst_third_party,/cst_incident,/cst_internal_audit,/cst_capa,/cst_management \
  --stop-after-init
```
