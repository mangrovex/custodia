# Custodia 19.0.1.11.0

Sprint 11 conserva los diecisiete addons del Sprint 10 y añade `cst_freight_forwarder`, una extensión opcional para controlar expedientes documentales de agentes de carga. El módulo se integra con los terceros, las evidencias y los incidentes del núcleo. No se instala automáticamente con el núcleo.

## Operación

1. Asignar Custodia Forwarding Operator al equipo operativo y Custodia Forwarding Reviewer a quienes verifican. Esos roles incluyen el rol de analista de terceros. Los permisos de evidencia e incidentes conservan su propia configuración.
2. Abrir un expediente con compañía, responsable, modo de transporte, origen, destino y plazo. Seleccionar un cliente y un transportista o agente desde el registro de terceros.
3. Registrar la referencia de transporte y verificar reserva, instrucciones y documentación. Adjuntar una versión de evidencia aprobada. Los terceros deben tener una aprobación vigente.
4. Registrar y resolver discrepancias antes de verificar el expediente. Si hay una discrepancia, se exige un incidente vinculado y cerrado. Quienes tramiten el expediente necesitan acceso a ese incidente.
5. Enviar el expediente a revisión. Un revisor distinto del responsable, autor y remitente verifica el expediente o lo devuelve. La verificación conserva las referencias a las aprobaciones de terceros usadas. El propietario puede cerrar el expediente después de volver a comprobar la vigencia y la documentación.

El expediente es un control interno. No efectúa reservas, declaraciones aduaneras ni liberaciones físicas de carga. Las referencias, los ejemplos y las pruebas son sintéticos. La implementación no requiere material normativo de terceros.

## Instalación

Se validó una instalación limpia de los dieciocho addons en Odoo Community 19.0-20261203 y PostgreSQL 17.12, en contenedores aislados. La suite acumulativa ejecutó 34 pruebas con 0 fallos y 0 errores. Los casos nuevos verifican la admisión de terceros aprobados, el control documental, la segregación de funciones, el rechazo de discrepancias pendientes y el acceso por rol. Enterprise y las migraciones de bases existentes quedaron fuera de la validación.

Agregar la carpeta addons a addons_path. Instalar solo los módulos horizontales para usar el núcleo sin la vertical. En una base de pruebas nueva con HTTP habilitado, ejecutar lo siguiente para instalar y probar el paquete completo:

```sh
odoo -d custodia_sprint11 -i cst_document,cst_governance,cst_management,cst_training,cst_freight_forwarder \
  --without-demo=all --test-enable \
  --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control,/cst_assessment,/cst_third_party,/cst_incident,/cst_internal_audit,/cst_capa,/cst_management,/cst_personnel,/cst_training,/cst_freight_forwarder \
  --stop-after-init
```
