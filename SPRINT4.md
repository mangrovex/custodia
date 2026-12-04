# Custodia 19.0.1.4.0

Sprint 4 incorpora programas de evaluación, resultados por requisito, hallazgos y gestión de acciones correctivas. La guía anterior proponía evaluaciones como continuación del Sprint 2. Se adoptó ese alcance para conectar los marcos normativos, las evidencias y los controles ya disponibles. Los nueve addons del Sprint 3 se conservan íntegros.

El módulo utiliza modelos y pantallas genéricos de Custodia. Los ejemplos de prueba son sintéticos.

## Operación

1. Crear un programa por compañía para una versión publicada. El proceso es opcional y el alcance queda fijo al alta.
2. Registrar una evaluación por requisito, documentar la muestra y el resultado. Una conformidad exige evidencia aprobada. Una no conformidad exige un hallazgo. Una exclusión requiere un registro de aplicabilidad coherente con el alcance.
3. Enviar a revisión. El grupo Custodia Assessment Reviewer permite aprobar, cerrar o devolver el registro al borrador. El autor, el responsable y quien presentó el registro no pueden actuar como revisores.
4. Tratar cada hallazgo mediante una acción correctiva con responsable, vencimiento, causa, verificación de efectividad y evidencia. El hallazgo se revisa y cierra de forma independiente de la evaluación. Puede vincularse con un control del Sprint 3.

La programación y la selección de la muestra son manuales. El alcance de pruebas es una instalación nueva en Community.

## Instalación

Se instalaron los diez addons en una base nueva de Odoo Community 19.0-20261203 y PostgreSQL 17.12, en contenedores aislados. La suite acumulativa reportó 15 pruebas, 0 fallos y 0 errores. Las tres pruebas nuevas verifican el alcance por versión, la conformidad con evidencia y revisión independiente, y el cierre de hallazgos con acción correctiva. Enterprise y la migración de bases existentes quedan fuera de esta verificación.

Agregar la carpeta addons a addons_path. En una base de prueba de Odoo 19 con HTTP habilitado, ejecutar:

```sh
odoo -d custodia_sprint4 -i cst_document,cst_governance,cst_assessment --without-demo=all \
  --test-enable --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control,/cst_assessment \
  --stop-after-init
```
