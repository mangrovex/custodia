# Custodia 19.0.1.10.0

El paquete conserva los quince addons del Sprint 9 e incorpora `cst_personnel` y `cst_training`. Reutiliza los patrones de verificación por etapa, aprobación, vigencia por meses y asignación de temas de capacitación. Las pantallas, reglas y catálogos son genéricos. Los escenarios incluidos en la suite usan datos sintéticos.

## Seguridad del personal

- Registrar verificaciones de incorporación, revisión periódica y desvinculación sobre empleados de Odoo.
- Documentar política, alcance, resultado, seguimiento y evidencia aprobada clasificada como restringida.
- Confirmar la revisión de accesos para una desvinculación. El módulo registra la comprobación y no ejecuta cambios de permisos en otros sistemas.
- Separar el registro y la confirmación. El empleado evaluado, el autor, el responsable y quien presenta el registro quedan excluidos de confirmar.
- Consultar pendientes, vencidos y renovaciones. Un resultado con seguimiento requerido no otorga vigencia.

Registrar solo la comprobación operativa y su evidencia mínima. Los modelos no incluyen campos para antecedentes, visitas domiciliarias ni datos familiares. La parametrización de políticas queda a cargo de cada organización.

## Capacitación

- Crear cursos por compañía y asignarlos a empleados con responsable y vencimiento.
- Registrar culminación, resultado y evidencia, con confirmación independiente.
- Preservar el nombre y la vigencia configurados al asignar el curso. Para resultados aprobados, la vigencia se cuenta desde la fecha de culminación. Un resultado reprobado conserva su registro histórico y carece de vigencia.
- Usar filtros de vencimiento y renovación. Las asignaciones son manuales y el addon no imparte cursos ni emite alertas por correo.

Asignar los roles Custodia Personnel Security Operator y Reviewer o Custodia Training Operator y Reviewer según cada función. Los roles se aplican por compañías habilitadas. El acceso a empleados y a evidencias restringidas se administra por separado.

## Núcleo y futura vertical

Los módulos de personal y capacitación trabajan con empleados, políticas y cursos genéricos. La futura vertical freight forwarder podrá agregar perfiles operativos, requisitos de capacitación y adaptadores de operaciones sobre estos servicios. Sus modelos y catálogos sectoriales se mantendrán en addons separados.

## Instalación

Se validó una instalación limpia de los diecisiete addons en contenedores de Odoo Community 19.0-20261203 y PostgreSQL 17.12. La suite acumulativa ejecutó 31 pruebas con 0 fallos y 0 errores. Los casos nuevos cubren la revisión de accesos en desvinculación, la confirmación independiente, los permisos y la vigencia de capacitación desde la fecha de culminación. Enterprise y las migraciones de bases existentes quedaron fuera de la validación.

Agregar la carpeta addons a addons_path. En una base de pruebas nueva de Odoo 19 con HTTP habilitado:

```sh
odoo -d custodia_sprint10 -i cst_document,cst_governance,cst_management,cst_training \
  --without-demo=all --test-enable \
  --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control,/cst_assessment,/cst_third_party,/cst_incident,/cst_internal_audit,/cst_capa,/cst_management,/cst_personnel,/cst_training \
  --stop-after-init
```
