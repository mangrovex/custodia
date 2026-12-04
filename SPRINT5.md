# Custodia 19.0.1.5.0

El paquete conserva los diez addons del Sprint 4 e incorpora `cst_third_party`. El addon registra terceros por compañía, vincula riesgos de Custodia y mantiene un historial de evaluaciones y decisiones de debida diligencia.

El módulo utiliza modelos y pantallas genéricos de Custodia. Los ejemplos de prueba son sintéticos.

## Uso

1. Asignar Custodia Third-Party Analyst a quienes registran los expedientes y Custodia Third-Party Reviewer a quienes deciden. Las evidencias restringidas requieren además el acceso previsto por Evidence.
2. Crear una ficha para el contacto y la compañía, asignar un propietario y vincular los riesgos pertinentes.
3. Abrir una revisión. Registrar verificaciones, fecha y referencia de screening, certificado o acuerdo, evidencia aprobada y fecha de reevaluación. Las verificaciones se documentan manualmente y se conserva su referencia, sin importar datos de listas ni identidades de beneficiarios al modelo.
4. Enviar a revisión. Un revisor independiente puede aprobar, restringir con motivo documentado o devolver a borrador. Se prohíbe aprobar una revisión con alerta. Una revisión en curso conserva la decisión anterior hasta que se emita otra.
5. El filtro Reviews due muestra los vencimientos. La aprobación se muestra como vencida en la fecha de reevaluación. Las decisiones anteriores conservan su estado histórico.

Las decisiones quedan en Custodia. No bloquean automáticamente órdenes de compra ni modifican los contactos de Odoo.

## Instalación

Se validó una instalación limpia de los once addons en Odoo Community 19.0-20261203 y PostgreSQL 17.12 en contenedores aislados. La suite registró 18 pruebas, 0 fallos y 0 errores. Las tres pruebas nuevas cubren acceso por rol, aprobación independiente con evidencia y acuerdo, vencimiento, reevaluación, conservación del historial y restricción con análisis de alertas. Enterprise y las migraciones quedan fuera de esta validación.

Agregar la carpeta addons a addons_path. Ejecutar en una base de pruebas de Odoo 19 con HTTP habilitado:

```sh
odoo -d custodia_sprint5 -i cst_document,cst_governance,cst_assessment,cst_third_party \
  --without-demo=all --test-enable \
  --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control,/cst_assessment,/cst_third_party \
  --stop-after-init
```
