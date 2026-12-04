# Custodia Essentials para Odoo 19

Custodia Essentials es la ficha gratuita de `cst_core`. Conserva los identificadores técnicos, permisos, tablas y registros del núcleo. La primera instalación solo incorpora las dependencias estándar de Odoo necesarias para el catálogo de instalaciones y procesos.

| Aplicación | Addon técnico | Precio | Editor |
|---|---|---:|---|
| Custodia Essentials | `cst_core` | USD 0 | mangrovex |
| Custodia Core Suite | `cst_suite` | USD 199 | mangrovex |
| Custodia Freight | `cst_freight_forwarder` | USD 99 | mangrovex |

## Instalación y ampliación

1. Agregar la raíz del paquete al addons_path de Odoo 19 y actualizar la lista de aplicaciones.
2. Instalar Custodia Essentials. Asignar Custodia Administrator para mantener el catálogo y Custodia User para consulta. Crear establecimientos y procesos, con responsables, jerarquía y vínculos a establecimientos.
3. Para ampliar la instalación, instalar Custodia Core Suite en la misma base, sin desinstalar Essentials. Core Suite incorpora los módulos funcionales y usa los registros existentes de instalaciones y procesos. Freight continúa como extensión separada.

Esta entrega prepara la nueva ficha e incluye descripción en inglés, icono, portada y documentación. La publicación de Essentials se gestiona por separado en Odoo Apps.

## Validación

En Odoo 19 Community y PostgreSQL 17.12 se instaló Essentials en una base nueva y fue el único addon de Custodia instalado. Tras crear un establecimiento y dos procesos con jerarquía, se instaló Core Suite en esa misma base. Se compararon antes y después los IDs, UUID, nombres, compañías, responsables, jerarquía, criticidad y vínculo al establecimiento. Los registros coincidieron y Freight permaneció sin instalar. Una instalación limpia separada del paquete completo pasó 34 pruebas acumulativas, con cero fallos y cero errores.
