# Custodia 19.0.1.8.0

El Sprint 8 conserva los trece addons del Sprint 7 y añade `cst_capa`. El nuevo addon registra acciones correctivas, preventivas y de mejora desde la planificación hasta la verificación de eficacia.

El módulo utiliza modelos y pantallas genéricos de Custodia. Los ejemplos de prueba son sintéticos.

## Operación

1. Asignar Custodia CAPA Operator a responsables y Custodia CAPA Effectiveness Reviewer a verificadores. Las acciones ligadas a incidentes requieren acceso a incidentes restringidos. La evidencia conserva sus propios permisos.
2. Registrar el problema, responsable, vencimiento y tipo. Las acciones correctivas requieren un hallazgo, incidente o prueba de control. Las preventivas o de mejora pueden nacer sin un evento previo y se pueden vincular a un riesgo.
3. Documentar la causa, el plan y el criterio de éxito. Al iniciar la implementación queda fijo el criterio de verificación.
4. Registrar la ejecución y adjuntar evidencia aprobada. Un revisor independiente registra su observación y decide si se alcanzó el criterio. Un resultado ineficaz devuelve la acción a implementación y exige una evidencia distinta para reenviarla.
5. Vincular acciones a hallazgos mientras el hallazgo esté en borrador. Los hallazgos con CAPA pendiente no pasan a revisión ni cierran. La auditoría del Sprint 7 conserva su propio requisito de cierre de hallazgos.

Los vínculos con incidentes, pruebas de control y riesgos facilitan la trazabilidad. Sus workflows se gestionan en los módulos de origen. Los filtros permiten localizar acciones abiertas, vencidas y pendientes de verificación.

## Instalación

Se validó una instalación limpia de los catorce addons en contenedores de Odoo Community 19.0-20261203 y PostgreSQL 17.12. La suite acumulativa registró 26 pruebas, 0 fallos y 0 errores. Los casos nuevos cubren el ciclo ineficaz con reintento y conservación del historial, el bloqueo del hallazgo, la segregación de funciones y el acceso por rol. Enterprise y las migraciones quedan fuera de esta verificación.

Agregar la carpeta addons a addons_path. En una base de pruebas de Odoo 19 con HTTP habilitado:

```sh
odoo -d custodia_sprint8 -i cst_document,cst_governance,cst_capa \
  --without-demo=all --test-enable \
  --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control,/cst_assessment,/cst_third_party,/cst_incident,/cst_internal_audit,/cst_capa \
  --stop-after-init
```
