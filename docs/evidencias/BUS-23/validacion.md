# BUS-23: validación de Google Wallet

## Integración con develop — 2 de diciembre de 2026

- Rama activa: `feature/BUS-23-google-wallet`; `origin/develop` integrado hasta `303c2a1` (PR #47).
- Cambios locales de Wallet conservados y restaurados sin conflictos; stash de respaldo `e40690c` conservado.
- Backend combinado: 124 aprobadas y 7 omitidas por requerir MySQL; incluye 22 pruebas de Wallet.
- Frontend combinado: 61 aprobadas y compilación correcta.
- Verificación en contenedores separados; sin reemplazar servicios activos ni acceder a su base de datos.
- Preparación de la clase: comando administrativo documentado, con reintentos que conservan clases existentes y errores sin credenciales.
- Configuración real verificada: JSON de la cuenta BUS identificado, firma RSA válida y OAuth autorizado; clase `3388000000023257307.boletos_bus_demo` creada y aprobada por Google para BusCompany.
- El endpoint respondió HTTP 200 con una compra sintética en SQLite en memoria; el objeto de transporte fue creado y consultado en Google con estado activo y QR presente. No se usaron pasajeros reales ni la base activa. Detalle en `configuracion-demo.json`.
- Regresiones tras configurar: 22 pruebas de Wallet aprobadas, informe `wallet-configuracion.xml`.
- Despliegue local: frontend y backend de BUS-23 activos en `http://localhost:8080`, conservando la configuración, el volumen de datos y las compras anteriores. Se añadieron los escenarios sintéticos de la fecha con el cargador de demo, sin restablecer cuentas ni compras.
- Prueba completa de cliente: filtrar el boleto demo vigente #16, preparar su pase desde Mis compras, elegir la cuenta Google de prueba autorizada y pulsar Agregar. Google confirmó el guardado y abrió Detalles del pase: BusCompany, Ambato a Quito, 3 de diciembre de 2026 a las 10:00, asiento 2, USD 2.50 y QR. Evidencias: `cliente-wallet-local.png` y `google-wallet-guardado.png`. También se verificó el rechazo de viajes finalizados.
- Frontend después del ajuste visual de las acciones: 61 pruebas aprobadas y compilación correcta.
- Backend final antes de commits: 124 aprobadas y 7 omitidas por requerir MySQL; informe `backend-integrado.xml`.
- Pendiente operativo: comprobar abordaje con el pase guardado. La firma, el QR y el abordaje de un solo uso tienen regresiones automatizadas. No se ha solicitado acceso de publicación.

## Validación inicial antes de integrar BUS-21

- Backend completo: 99 aprobadas, 6 omitidas (4 migraciones y 2 concurrencia MySQL).
- Wallet backend: 17 aprobadas; firma RSA real con claves temporales, OAuth/API simulados, propiedad, pago, QR/abordaje, reintentos y fallos.
- Frontend: 35 aprobadas, incluidas 4 de Google Wallet; compilación Vite correcta.
- Suites ejecutadas en contenedores aislados sin red ni acceso a la base activa.
- Base de rama: develop 552cd2d. Las pruebas de BUS-21 no pertenecen a esta rama.
- Formulario técnico: 14 campos enviados y verificados tras recarga; clasificación y responsables registrados.
- Pendiente: guardar un pase en una cuenta Google real con emisor, clase TransitClass y credenciales configuradas. Esta rama no se ha desplegado en localhost.

Comandos en el entorno de pruebas con dependencias instaladas:

```sh
cd backend
DATABASE_URL=sqlite:// python -m pytest -q --junitxml=reports/backend.xml
cd ../frontend
npm test
npm run build
```
