# Custodia 19.0.1.3.0

El paquete parte del ZIP verificado del Sprint 2. Conserva sus siete addons e incorpora dos addons originales. La distribución excluye el código, los documentos y los catálogos BASC.

| Addon | Alcance |
|---|---|
| cst_risk | Registro de riesgos por compañía y proceso. Valoración inherente y residual, respuesta, justificación, fecha de revisión, aprobación independiente y reevaluación con historial. |
| cst_control | Biblioteca de controles vinculados a riesgos y requisitos. Planificación de pruebas, resultado, evidencia aprobada, acciones correctivas y verificación independiente. |

## Operación

1. Asignar Custodia User a los autores y Custodia Risk and Control Reviewer a los revisores. El acceso a evidencias restringidas requiere el grupo correspondiente del Sprint 2.
2. Registrar un riesgo y puntuar probabilidad e impacto de 1 a 5. La puntuación es el producto de ambos factores. La valoración residual se registra explícitamente. Los resultados de controles no la recalculan.
3. Seleccionar una respuesta, documentar la justificación y fijar la próxima revisión. El autor, el propietario y quien presenta el riesgo quedan excluidos de aprobarlo. Aprobar una reevaluación sustituye la evaluación anterior y conserva su historial.
4. Registrar controles preventivos, detectivos o correctivos y vincularlos con sus riesgos. La frecuencia es informativa y las pruebas se programan manualmente.
5. Registrar el resultado de la prueba y adjuntar una versión de evidencia aprobada. Un resultado parcial o ineficaz exige una acción correctiva documentada. Quien ejecutó la prueba y el propietario del control quedan excluidos de verificar el resultado.

## Instalación y pruebas

La instalación limpia de los nueve addons pasó en Odoo Community 19.0-20261203 con PostgreSQL 17.12. La suite acumulativa ejecutó 12 pruebas con 0 fallos y 0 errores. Las tres pruebas nuevas cubren la aprobación independiente y el historial, la verificación de controles con evidencia y acción correctiva, y el aislamiento por compañía. No se probó una migración de base existente ni Enterprise.

Agregar la carpeta addons al addons_path de Odoo 19 e instalar cst_document, cst_governance y cst_control. El resto se instala mediante dependencias. Para ejecutar la suite acumulativa en una base de prueba con HTTP habilitado:

```sh
odoo -d custodia_sprint3 -i cst_document,cst_governance,cst_control --without-demo=all \
  --test-enable --test-tags /cst_core,/cst_audittrail,/cst_integrity,/cst_standard,/cst_governance,/cst_evidence,/cst_document,/cst_risk,/cst_control \
  --stop-after-init
```
