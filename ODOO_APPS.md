# Custodia 19.0.1.14.0 para Odoo Apps

El paquete conserva los dieciocho addons anteriores y añade un instalador del núcleo. Los módulos funcionales mantienen sus identificadores técnicos. Sus manifests se alinearon a la versión de entrega. El repositorio debe contener todos los módulos de la carpeta `addons` para que el escáner de la tienda resuelva las dependencias.

| Ficha | Addon | Alcance |
|---|---|---|
| Custodia Core Suite | `cst_suite` | Instala el núcleo horizontal. La vertical queda disponible para instalarse por separado. |
| Custodia Freight | `cst_freight_forwarder` | Instala la vertical y requiere Core Suite. |

Ambas fichas incluyen descripción HTML en inglés, icono, portada original, documentación RST y una captura real de Odoo Community 19 en inglés con datos sintéticos. Las portadas son gráficos de producto separados. Los addons de soporte tienen categoría Hidden. Se conservaron las declaraciones LGPL-3 y GPL-3 y sus textos de licencia.

## Instalación local

Agregar la carpeta `addons` al `addons_path` del servidor. En una base nueva, instalar Custodia Core Suite para el núcleo o Custodia Freight para instalar el conjunto completo. En una base que ya tiene Core Suite se puede añadir la vertical después. Configurar los roles y compañías antes de cargar datos reales.

## Validación de la entrega

Se utilizó Odoo Community 19.0-20261203 y PostgreSQL 17.12 en contenedores aislados. La instalación nueva del Sprint 14 desde Custodia Freight instaló los 19 addons y pasó 34 pruebas, con 0 fallos y 0 errores. El Sprint 12 verificó además la instalación del núcleo por separado y la incorporación de Freight a esa misma base. Enterprise, la migración de bases de clientes y el escáner de la tienda quedan fuera de esta validación.

## Configuración comercial de mangrovex

| Ficha | Precio aprobado |
|---|---:|
| Custodia Core Suite | USD 199, pago único |
| Custodia Freight | USD 99 adicionales, pago único |
| Ambos para un comprador nuevo | USD 298 de precio acumulado antes de impuestos, si la tienda aplica la suma de la dependencia |

La moneda es USD. El dominio de soporte anuncia un servidor de correo. La recepción en el buzón dedicado sigue pendiente de confirmación. El campo de soporte debe añadirse cuando el operador confirme que el buzón recibe y asigna solicitudes. El objetivo interno propuesto es responder en dos días hábiles, en español o inglés.

Los manifiestos conservan sus licencias, incluyen los precios aprobados y declaran `mangrovex` como autor editorial.

## Preparación de la venta

1. Registrar `ssh://git@github.com/mangrovex/custodia#19.0` desde la cuenta vendedora de mangrovex. Un registro permite escanear ambas fichas. Verificar que la identidad del editor coincida con mangrovex antes de publicar.
2. Confirmar el buzón de soporte. El precio total de Freight puede agregar el precio de Core Suite como dependencia.
3. Revisar las capturas incluidas de riesgo y del expediente de agente de carga junto con sus descripciones.
4. Revisar las fichas con el escáner de Odoo Apps y verificar el resultado antes de activarlas. El ZIP es el entregable local. El registro de un repositorio y la publicación se realizan desde una cuenta vendedora.

Referencias oficiales:

- https://apps.odoo.com/apps/vendor-guidelines
- https://apps.odoo.com/apps/upload
- https://apps.odoo.com/apps/faq
