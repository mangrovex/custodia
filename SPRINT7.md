# Custodia 19.0.1.7.0

El Sprint 7 conserva los doce addons del Sprint 6 y añade `cst_internal_audit`. El módulo planifica auditorías internas, fija el alcance y la muestra, tramita la revisión independiente, emite un informe interno y permite seguir los hallazgos hasta el cierre.

El módulo utiliza modelos y pantallas genéricos de Custodia. Los ejemplos de prueba son sintéticos.

## Operación

1. Asignar Custodia Internal Auditor al equipo y Custodia Internal Audit Reviewer a quienes revisan informes. Todos los participantes deben pertenecer a la compañía. El auditado y el propietario del proceso quedan excluidos del equipo auditor y de la aprobación.
2. Crear una auditoría sobre un programa de evaluación existente. Registrar fechas, objetivo, método de muestreo, líder, equipo y auditado. Seleccionar las evaluaciones del mismo programa y justificar cada elemento de la muestra.
3. Iniciar el trabajo de campo. La muestra queda fija. Completar las evaluaciones y registrar las acciones correctivas en Assessments. Para presentar el informe, todas las evaluaciones de la muestra deben estar cerradas.
4. El revisor independiente puede devolver el informe o emitirlo. La emisión conserva una copia de la conclusión, la muestra, los resultados y las referencias a hallazgos. El informe se consulta como texto en Odoo.
5. Usar el filtro de seguimiento para revisar las auditorías emitidas. El revisor solo completa el cierre cuando se han cerrado los hallazgos vinculados a las evaluaciones de la muestra.

El muestreo es manual. El addon no genera un calendario recurrente ni distribuye informes fuera de Odoo.

## Instalación

Validación del 4 de diciembre de 2026. Instalación limpia de los trece addons en contenedores de Odoo Community 19.0-20261203 y PostgreSQL 17.12. La suite acumulativa reportó 24 pruebas, 0 fallos y 0 errores. Los casos nuevos cubren la congelación de muestra, emisión independiente, seguimiento hasta cierre, roles y rechazo de evaluaciones de otro programa. Enterprise y las migraciones de bases existentes quedaron fuera de esta validación.

Agregar la carpeta addons a addons_path. En una base de pruebas de Odoo 19 con HTTP habilitado:

```sh
odoo -d custodia_sprint7 -i cst_document,cst_governance,cst_incident,cst_internal_audit \
  --without-demo=all --test-enable \
  --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control,/cst_assessment,/cst_third_party,/cst_incident,/cst_internal_audit \
  --stop-after-init
```
