# Custodia 19.0.1.2.0

El paquete conserva los cinco addons recuperados e incorpora Evidence y Documents con código nuevo. La fuente de trabajo para los addons nuevos fue la especificación de Custodia y las interfaces de Foundation y Compliance. El contenido, las marcas, los catálogos y los recursos BASC quedan fuera de la distribución. El alcance de este paquete no requiere derechos sobre esos materiales.

## Decisiones P0

- BL-001 y BL-002. Procedencia separada. Se preservan los avisos del ZIP de Custodia y se excluye el legado. Un futuro paquete normativo requiere autorización independiente.
- BL-003. Evidence utiliza `cst.integrity.check._digest` y `cst.audit.event._record_event`. Las referencias a procesos y requisitos apuntan a `cst.process` y `cst.requirement`. Las versiones documentales referencian versiones de evidencia.
- BL-004. El acceso depende de las compañías seleccionadas y del grupo Restricted Content cuando aplica. Independent Reviewer habilita las decisiones y no concede acceso a contenido restringido.
- BL-005. PDF y PNG de hasta 10 MiB con comprobación de firma inicial. El binario se almacena en un modelo privado y se entrega por una ruta autenticada con control de permisos, registro de auditoría y respuesta sin caché. La purga manual requiere el rol Custodia Administrator, una fecha de conservación vencida y ausencia de retención legal. Las referencias documentales se conservan mediante restricciones de base de datos. La validación de firma inicial no sustituye el análisis antimalware.
- BL-006. Se auditan alta, transiciones, verificaciones, retención legal, exportaciones de manifiesto y publicación. Los autores no pueden aprobar sus propias versiones. La publicación exige una evidencia aprobada y conserva las versiones anteriores.

## Validación

Resultado del 4 de diciembre de 2026. Instalación limpia de los siete addons en Odoo Community 19.0-20261203 y PostgreSQL 17.12, con contenedores aislados y base temporal. Odoo terminó con código 0 y reportó 9 pruebas, 0 fallos y 0 errores. La prueba HTTP confirmó una descarga autorizada, su evento de auditoría, el rechazo de contenido restringido y el rechazo del acceso directo al binario privado.

Instalar en una base de pruebas de Odoo 19 con la carpeta addons del paquete en addons_path. Instalar cst_document y cst_governance para cargar el conjunto acumulativo. La prueba HTTP requiere que el servidor HTTP esté habilitado.

```sh
odoo -d custodia_sprint2 -i cst_document,cst_governance --without-demo=all \
  --test-enable --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document \
  --stop-after-init
```

## Uso

1. Asignar Custodia User a los autores, Independent Reviewer a los revisores y Restricted Content a quienes pueden acceder a esa clasificación.
2. Configurar categorías por compañía. Registrar una evidencia, sus referencias a procesos o requisitos y, cuando corresponda, su fecha de conservación.
3. Cargar una versión y enviarla a revisión. Otra persona la aprueba o rechaza. La versión dispone de acciones para verificar la huella, descargar el archivo y exportar el manifiesto JSON.
4. Crear un documento asociado a la evidencia. Vincular una versión aprobada y solicitar la publicación a un revisor independiente. El documento conserva el puntero a la versión vigente y el historial.
5. Registrar destinatarios autorizados en la versión vigente. Cada destinatario registra su propio acuse en Odoo. Esta distribución es interna y no envía copias ni correos.

La purga es manual y la fecha de conservación queda fijada en el alta. Se verificó Community. Enterprise y las migraciones de bases existentes requieren una validación separada.
