# Flujo de solicitudes de cambio y trazabilidad

## 1. Objetivo

Establecer un procedimiento para registrar, evaluar, aprobar, implementar y cerrar las solicitudes de cambio del Sistema de Gestión y Venta de Pasajes Interprovinciales del Ecuador, garantizando la trazabilidad mediante Jira, Git y GitHub.

## 2. Registro de solicitudes

Cada solicitud de cambio deberá registrarse en Jira e incluir los siguientes datos:

- Identificador de la solicitud.
- Título y descripción del cambio.
- Tipo de gestión del cambio en Jira: Standard, Normal o Emergency.
- Naturaleza del cambio: correctivo, adaptativo, perfectivo o preventivo;
  esta clasificación complementa el tipo de gestión.
- Prioridad e impacto.
- Responsable asignado.
- Fecha de creación.
- Estado de la solicitud.
- Evidencias y observaciones.

## 3. Flujo de control de cambios

El proceso de gestión de cambios comprende las siguientes etapas:

1. **Solicitud:** se registra el cambio en Jira.
2. **Evaluación:** se analiza su impacto, prioridad y viabilidad.
3. **Aprobación:** los responsables autorizan o rechazan el cambio.
4. **Implementación:** se desarrolla el cambio en una rama independiente.
5. **Verificación:** se realizan pruebas y revisiones del código.
6. **Cierre:** se documentan los resultados y se actualiza el estado en Jira.

### Cambios de emergencia

Una emergencia requiere justificar la necesidad de actuar inmediatamente y el
riesgo de esperar. El tipo `Emergency` permite acelerar la evaluación y la
autorización; conserva las decisiones humanas, las pruebas pertinentes y la
trazabilidad. El responsable debe coordinar la disponibilidad de la autoridad
de emergencia, sin esperar una reunión ordinaria para atender la solicitud.

En Jira BUS se utiliza **Solicitar un cambio de emergencia**. Su recorrido
abreviado es:

**Registrado → Solicitar aprobación de emergencia → Pendiente de aprobación
→ Aprobado → En implementación → En validación → Implementado → Cerrado.**

- Evaluar rápidamente en Registrado: motivo de emergencia, riesgo e impacto,
  urgencia, alcance, pruebas, reversión y riesgo de esperar. Completar y enviar
  los formularios técnico y operativo existentes; no crear campos duplicados.
- Registrar responsable, evaluador, resultado operativo, aprobadores e inicio
  y fin previstos. La transición abreviada es exclusiva de `Emergency` y exige
  datos completos y todos los formularios adjuntos enviados.
- Obtener una decisión real de los aprobadores. Se conserva el bloqueo de
  transición hasta resolver la aprobación y se exige resultado operativo
  **Favorable** para iniciar la implementación. No reemplazar una evaluación
  pendiente por una decisión automática.
- Desarrollar el hotfix desde `main`, vincular BUS y obtener las dos revisiones
  técnicas exigidas por CONTRIBUTING.md. Integrar mediante PR a `main` y
  reintegrar a `develop`; publicar el tag sobre el commit final aprobado.
- Validar el resultado o ejecutar la reversión cuando corresponda. Al alcanzar
  Implementado, la automatización adjunta el registro existente de ejecución y
  revisión posterior. Completarlo y enviar todos los formularios antes del
  cierre, junto con evidencias e inicio y fin reales.

El objetivo configurado de primera respuesta para Emergency es **15 minutos,
24/7**. Es una meta operativa del proyecto, no un plazo impuesto por ITIL ni una
aprobación garantizada. Si los correos de Jira no están disponibles, coordinar
la atención por los canales operativos habituales y registrar las decisiones
en la solicitud.

Referencia del criterio de atención urgente:
[tipos de cambios de Atlassian](https://www.atlassian.com/itsm/change-management/types).

## 4. Trazabilidad de cambios

Para garantizar el seguimiento de cada cambio, se establecerá una relación entre los siguientes elementos:

**Solicitud Jira → Rama Git → Commit → Pull Request → Revisión → Merge → Cierre**

Cada Pull Request deberá identificar la solicitud de Jira relacionada y contar con las revisiones establecidas por el equipo.

## 5. Matriz de seguimiento de cambios

La siguiente tabla constituye una plantilla que deberá completarse con las solicitudes reales registradas en Jira.

| ID Jira | Descripción | Responsable | Prioridad | Estado | Pull Request |
|---|---|---|---|---|---|
| Por registrar | Por registrar | Por asignar | Por definir | Pendiente | Por vincular |

## 6. Evidencias

Las evidencias del proceso podrán incluir:

- Capturas de las solicitudes registradas en Jira.
- Historial de commits de Git.
- Pull Requests y revisiones realizadas en GitHub.
- Resultados de las pruebas.
- Registro de aprobación y cierre de los cambios.

## 7. Conclusión

La aplicación de un flujo estructurado de solicitudes de cambio permite mantener el control sobre las modificaciones realizadas al sistema, mejorar la colaboración entre los integrantes y garantizar la trazabilidad de cada actividad durante el desarrollo del proyecto.
