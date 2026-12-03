# Política de Seguridad del Sistema

La integridad, confidencialidad y disponibilidad de la información operativa y de pasajeros son prioridades en el ciclo de vida del sistema **MyCdS — Pasajes Interprovinciales (UTA - FISEI)**.

## Versiones Soportadas

El mantenimiento preventivo y los parches de seguridad siguen la evolución del modelo de ramas del repositorio:

- **Fase 1 (`v0.1.0` – `v1.3.0`):** ciclo de construcción inicial bajo GitFlow (`develop` -> `release/*` -> `main`).
- **Fase 2 (post `v1.3.0` / operación continua):** flujo directo sobre `main` (`feature/BUS-XX-*` o `chore/BUS-XX-*` desde `main`, Pull Request hacia `main` con 2 aprobaciones de revisión y checks de `.github/workflows/ci.yml` en verde), seguido de *back-merge* (`main` -> `develop`) para mantener sincronizada la rama de integración.

| Rama / Versión | Soportada | Estado |
| -------------- | --------- | ------ |
| `main` (`v1.3.0+`) | :white_check_mark: | Línea base estable en operación continua y destino de PR (Fase 2) |
| `develop` | :white_check_mark: | Base histórica de Fase 1; sincronizada mediante *back-merge* (`main` -> `develop`) |
| Ramas `feature/BUS-XX-*` / `chore/BUS-XX-*` cerradas | :x: | Obsoletas tras su integración directa en `main` |

## Controles de Seguridad Implementados

1. **Gestión Segura de Variables de Entorno y Secretos:**
   - Las credenciales de base de datos (`MYSQL_PASSWORD`, `DATABASE_URL`), claves de autenticación (`JWT_SECRET_KEY`) y credenciales de correo (`SMTP_PASSWORD`, `GMAIL_SMTP_APP_PASSWORD`) nunca se versionan en Git.
   - Toda configuración sensible reside exclusivamente en archivos `.env` locales excluidos mediante `.gitignore`, dejando únicamente plantillas sin datos reales en `.env.example`.

2. **Control de Acceso Basado en Roles (RBAC) y Sesiones:**
   - Validación estricta de permisos por perfil operativo (`Administrador`, `Oficinista`, `Chofer`, `Ayudante` y `Cliente`) en cada endpoint de la API (`FastAPI`).
   - Restricción de alcance por cooperativa para evitar el acceso o modificación cruzada de flota, frecuencias, reservas o boletos entre distintas operadoras.

3. **Validación de Entradas y Archivos Adjuntos:**
   - Sanitización y validación de tipos de datos mediante esquemas `Pydantic` en el backend.
   - Restricción de formato MIME (`PNG`, `JPG`) y límite máximo de tamaño (`500 KB`) en la carga de fotografías de flota y comprobantes de pago para prevenir desbordamientos o carga de archivos maliciosos.

## Reporte de Incidentes y Gestión ITIL (CAB)

Si detectas una vulnerabilidad de seguridad, fuga de credenciales o fallo en el control de acceso:

1. **Divulgación Privada:** **No abras un Issue público** en GitHub para evitar exponer la vulnerabilidad antes de su corrección. Repórtalo mediante la pestaña **Security → Advisories** del repositorio o notifícalo directamente al **Líder SCM** y al **Presidente del CAB** por canal interno.
2. **Clasificación y Tiempo de Respuesta (SLA):**

| Severidad | Ejemplos | Tiempo de Evaluación | Tratamiento ITIL |
| --------- | -------- | -------------------- | ---------------- |
| **Crítica / Alta** | Exposición de credenciales, bypass de autenticación o alteración de pagos | < 24 horas | **Cambio de Emergencia (Hotfix)** aprobado por el CAB |
| **Media / Baja** | Validaciones de interfaz o exposición de metadatos no sensibles | < 72 horas | **Cambio Normal** planificado en Jira |

3. **Mitigación y Cierre:** Todo parche de seguridad debe incluir pruebas automatizadas de regresión (`pytest` y `vitest`), superar los checks de `.github/workflows/ci.yml` y la revisión de dos integrantes, y documentarse con sus evidencias en Jira antes de integrarse directamente a `main` (con posterior *back-merge* `main` -> `develop`).
