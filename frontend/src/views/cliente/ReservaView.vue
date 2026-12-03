<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import MapaAsientos from '../../components/cliente/MapaAsientos.vue'
import AppIcon from '../../components/ui/AppIcon.vue'
import { useAuthStore } from '../../stores/auth'
import { useReservaStore } from '../../stores/reserva'
import { guardarPasajeros } from '../../services/compras'
import { consultarPasajeroRegistrado } from '../../services/ventas'
import { MAX_PASAJEROS, TIPOS_PASAJERO, calcularTarifa, crearReservas, obtenerDisponibilidad } from '../../services/reservas'
import { validarCedula, validarCorreo, validarNombres } from '../../utils/validaciones'

const auth = useAuthStore()
const reserva = useReservaStore()
const router = useRouter()

const paso = ref(1)
const errores = ref([])
const consultas = ref({})
const aviso = ref('')
const cargando = ref(false)
const disp = ref({ capacidad: 0, ocupados: [] })
const tarifa = ref(null)
const tipoAsiento = ref('')
const finalizada = ref(false)

const libres = computed(() => (disp.value.capacidad ? disp.value.capacidad - disp.value.ocupados.length : MAX_PASAJEROS))
const maxPasajeros = computed(() => Math.max(1, Math.min(MAX_PASAJEROS, libres.value)))
const seleccionados = computed(() => reserva.pasajeros.map((p) => p.asiento).filter(Boolean))
const etiquetaTipo = (v) => TIPOS_PASAJERO.find((t) => t.valor === v)?.etiqueta || v
const dinero = (n) => `$${Number(n).toFixed(2)}`
const destinoPago = computed(() => ({ name: 'compras', query: { pagar: reserva.creadas.map(r => r.id).join(',') } }))
const asientosCompletos = computed(() => reserva.pasajeros.length > 0 && seleccionados.value.length === reserva.pasajeros.length)
const faltanAsientos = computed(() => disp.value.capacidad > 0 && libres.value < reserva.pasajeros.length)
const volverViajes = computed(() => ({
  name: 'viajes',
  query: { origen: reserva.viaje?.origen, destino: reserva.viaje?.destino, fecha: reserva.viaje?.fecha,
    asientos: reserva.pasajeros.length },
  state: { tiposPasajero: reserva.pasajeros.map(p => p.tipo) },
}))

function manejarError(e) {
  if (e.status === 401) {
    auth.logout({ expirada: true })
    router.push({ name: 'login', query: { redirect: '/reservar' } })
    return
  }
  aviso.value = e.message
}

async function cargarDisponibilidad() {
  try {
    disp.value = await obtenerDisponibilidad(reserva.viaje)
    reserva.pasajeros.forEach((p) => {
      if (p.asiento > disp.value.capacidad || disp.value.ocupados.includes(p.asiento)) p.asiento = null
    })
  } catch (e) {
    manejarError(e)
  }
}

onMounted(async () => {
  if (!reserva.viaje) return router.replace({ name: 'viajes' })
  if (reserva.creadas.length) return router.replace(destinoPago.value)
  if (auth.usuario && !auth.usuario.cedula) await auth.refrescarUsuario()
  const comprador = reserva.pasajeros[0]
  if (comprador && auth.usuario) {
    if (!comprador.nombres) comprador.nombres = auth.usuario.nombre
    if (!comprador.correo) comprador.correo = auth.usuario.correo
    if (!comprador.cedula && auth.usuario.cedula) comprador.cedula = auth.usuario.cedula
  }
  await cargarDisponibilidad()
})
watch(() => reserva.pasajeros, () => reserva.guardar(), { deep: true })

function cambiarCantidad(delta) {
  const n = delta < 0 ? Math.max(1, reserva.pasajeros.length - 1) : Math.min(maxPasajeros.value, reserva.pasajeros.length + 1)
  reserva.fijarCantidad(n)
}

function validarPasajeros() {
  const vistas = new Set()
  errores.value = reserva.pasajeros.map((p, i) => {
    const e = {}
    if (!validarNombres(p.nombres)) e.nombres = 'Ingresa nombres y apellidos válidos.'
    if (!validarCedula(p.cedula)) e.cedula = 'Cédula ecuatoriana inválida (10 dígitos).'
    else if (vistas.has(p.cedula)) e.cedula = 'Esta cédula ya está en otro pasajero.'
    if (!validarCorreo(p.correo)) e.correo = 'Ingresa un correo electrónico válido.'
    vistas.add(p.cedula)
    return e
  })
  return errores.value.every((e) => Object.keys(e).length === 0)
}

async function buscarPasajero(pasajero, indice) {
  const { cedula } = pasajero
  if (!validarCedula(cedula)) {
    consultas.value[indice] = { error: true, mensaje: 'Ingresa una cédula ecuatoriana válida.' }
    return
  }
  consultas.value[indice] = { pendiente: true }
  try {
    const { nombre, correo } = await consultarPasajeroRegistrado(cedula)
    pasajero.nombres = nombre
    pasajero.correo = correo || ''
    if (errores.value[indice]) {
      delete errores.value[indice].nombres
      delete errores.value[indice].correo
    }
    consultas.value[indice] = { nombre, correo, mensaje: 'Pasajero encontrado. Revisa sus datos antes de continuar.' }
  } catch (e) {
    consultas.value[indice] = { error: true, mensaje: e.message }
  }
}

function cambiarCedula(pasajero, indice) {
  const consulta = consultas.value[indice]
  if (consulta?.nombre === pasajero.nombres) pasajero.nombres = ''
  if (consulta?.correo === pasajero.correo) pasajero.correo = ''
  delete consultas.value[indice]
}

function irAPasajeros() {
  aviso.value = ''
  if (asientosCompletos.value) paso.value = 2
  else aviso.value = 'Elige un asiento para cada pasajero.'
}

function alternar(n) {
  aviso.value = ''
  const dueno = reserva.pasajeros.find((p) => p.asiento === n)
  if (dueno) { dueno.asiento = null; return }
  const libre = reserva.pasajeros.find((p) => !p.asiento)
  if (!libre) { aviso.value = 'Ya elegiste un asiento para cada pasajero. Toca uno elegido para cambiarlo.'; return }
  libre.asiento = n
}

async function irAResumen() {
  if (cargando.value) return
  aviso.value = ''
  if (seleccionados.value.length < reserva.pasajeros.length) { aviso.value = 'Elige un asiento para cada pasajero.'; return }
  if (!validarPasajeros()) { aviso.value = 'Revisa los datos de los pasajeros.'; return }
  cargando.value = true
  try {
    tarifa.value = await calcularTarifa(reserva.viaje, reserva.pasajeros.map((p) => p.tipo))
    paso.value = 3
  } catch (e) {
    manejarError(e)
  } finally {
    cargando.value = false
  }
}

async function confirmar() {
  if (cargando.value || finalizada.value) return
  aviso.value = ''
  cargando.value = true
  try {
    reserva.creadas = await crearReservas(reserva.viaje, reserva.pasajeros)
    guardarPasajeros(reserva.creadas, reserva.pasajeros)
    reserva.guardar()
    finalizada.value = true
    await router.replace(destinoPago.value)
  } catch (e) {
    if (e.status === 409) {
      reserva.pasajeros.forEach((p) => (p.asiento = null))
      paso.value = 1
      await cargarDisponibilidad()
      aviso.value = 'Alguno de los asientos acaba de ser ocupado. Elige nuevamente.'
    } else manejarError(e)
  } finally {
    cargando.value = false
  }
}

function terminar() {
  reserva.limpiar()
  router.push({ name: 'inicio' })
}
</script>

<template>
  <div v-if="reserva.viaje" class="reserva page-container">
    <div class="page-heading">
      <RouterLink class="breadcrumb" :to="volverViajes">← Volver a los viajes</RouterLink>
      <p class="journey-label"><AppIcon name="bus" :size="19" /> Reserva tu viaje</p>
      <h1>{{ reserva.viaje.origen }} → {{ reserva.viaje.destino }}</h1>
      <p>{{ reserva.viaje.cooperativa?.nombre }} · {{ reserva.viaje.fecha }} · salida {{ reserva.viaje.hora_salida }}</p>
    </div>

    <!-- Reserva creada -->
    <section v-if="finalizada" class="tarjeta exito">
      <h2>¡Reserva creada!</h2>
      <p>Tus asientos quedaron reservados con estado <strong>pendiente de pago</strong>. Puedes registrar el pago y descargar tus boletos desde Mis compras.</p>
      <ul class="lista-resumen">
        <li v-for="(p, i) in reserva.pasajeros" :key="i"><span>{{ p.nombres }} · asiento {{ p.asiento }}</span><b>{{ dinero(reserva.creadas[i]?.precio ?? 0) }}</b></li>
      </ul>
      <RouterLink class="btn" :to="destinoPago">Continuar al pago</RouterLink><button class="btn sec" type="button" @click="terminar">Comprar otro boleto</button>
    </section>

    <template v-else>
      <ol class="pasos" aria-label="Progreso de la reserva">
        <li v-for="(etiqueta, i) in ['Asientos', 'Pasajeros', 'Resumen']" :key="etiqueta"
          :class="{ activo: paso === i + 1, hecho: paso > i + 1 }" :aria-current="paso === i + 1 ? 'step' : undefined">
          <span>{{ i + 1 }}</span>{{ etiqueta }}
        </li>
      </ol>
      <p v-if="aviso" class="aviso" role="alert">{{ aviso }}</p>

      <!-- Paso 1 -->
      <section v-if="paso === 2" class="tarjeta">
        <h2>Datos de los pasajeros</h2>
        <fieldset v-for="(p, i) in reserva.pasajeros" :key="i" class="pasajero" :disabled="consultas[i]?.pendiente">
          <legend>Pasajero {{ i + 1 }} · Asiento {{ p.asiento }}</legend>
          <label>Nombres y apellidos
            <input v-model.trim="p.nombres" autocomplete="off" :class="{ malo: errores[i]?.nombres }" />
            <small v-if="errores[i]?.nombres">{{ errores[i].nombres }}</small>
          </label>
          <label>Cédula
            <input v-model.trim="p.cedula" inputmode="numeric" maxlength="10" autocomplete="off" :class="{ malo: errores[i]?.cedula }" @input="cambiarCedula(p, i)" />
            <small v-if="errores[i]?.cedula">{{ errores[i].cedula }}</small>
          </label>
          <label>Correo electrónico
            <input v-model.trim="p.correo" type="email" required maxlength="100" autocomplete="off" :class="{ malo: errores[i]?.correo }" />
            <small v-if="errores[i]?.correo">{{ errores[i].correo }}</small>
            <small v-else class="nota">Enviaremos aquí el boleto de este pasajero.</small>
          </label>
          <label>Tipo de pasajero
            <select v-model="p.tipo">
              <option v-for="t in TIPOS_PASAJERO" :key="t.valor" :value="t.valor">{{ t.etiqueta }}{{ t.descuento ? ` (${t.descuento}% desc.)` : '' }}</option>
            </select>
            <small v-if="p.tipo !== 'GENERAL'" class="nota">El chofer verificará el documento que respalda el descuento al abordar.</small>
          </label>
          <div class="buscar-pasajero full-width">
            <button class="btn sec" type="button" @click="buscarPasajero(p, i)">
              {{ consultas[i]?.pendiente ? 'Buscando…' : 'Buscar pasajero registrado' }}
            </button>
            <small v-if="consultas[i]?.mensaje" :class="{ nota: !consultas[i].error }" :role="consultas[i].error ? 'alert' : 'status'">{{ consultas[i].mensaje }}</small>
            <small v-else class="nota">Ingresa la cédula para completar el nombre y el correo.</small>
          </div>
        </fieldset>
        <div class="acciones">
          <button class="btn sec" type="button" :disabled="cargando || Object.values(consultas).some(c => c.pendiente)" @click="paso = 1">← Asientos</button>
          <button class="btn" type="button" :disabled="cargando || Object.values(consultas).some(c => c.pendiente)" @click="irAResumen">{{ cargando ? 'Calculando…' : 'Ver resumen →' }}</button>
        </div>
      </section>

      <!-- Paso 2 -->
      <section v-else-if="paso === 1" class="tarjeta">
        <h2>Elige tus asientos</h2>
        <p v-if="faltanAsientos" class="alert warning" role="status">Quedan {{ libres }} asientos libres. Reduce el grupo o vuelve a buscar otra salida.</p>
        <div class="cantidad">
          <span>Cantidad de pasajeros</span>
          <button type="button" aria-label="Quitar pasajero" :disabled="reserva.pasajeros.length <= 1" @click="cambiarCantidad(-1)">−</button>
          <b>{{ reserva.pasajeros.length }}</b>
          <button type="button" aria-label="Agregar pasajero" :disabled="reserva.pasajeros.length >= maxPasajeros" @click="cambiarCantidad(1)">+</button>
        </div>
        <div class="seat-layout">
          <div class="seat-stage">
            <label class="form-field">Tipo de asiento
              <select v-model="tipoAsiento"><option value="">Todos</option><option value="NORMAL">Normal</option><option value="VIP">VIP</option><option v-for="tipo in disp.distribucion?.tipos || []" :key="tipo" :value="tipo">{{ tipo }}</option></select>
            </label>
            <MapaAsientos :vip="reserva.viaje.asientos_vip || []" :distribucion="disp.distribucion" :tipo="tipoAsiento" :capacidad="disp.capacidad" :ocupados="disp.ocupados" :seleccionados="seleccionados" @alternar="alternar" />
          </div>
          <aside class="seat-summary">
            <h3>Tu selección</h3>
            <p class="ayuda" role="status">{{ seleccionados.length }} de {{ reserva.pasajeros.length }} seleccionados. Los asientos se asignan en orden.</p>
            <ul class="lista-resumen">
              <li v-for="(p, i) in reserva.pasajeros" :key="i"><span>{{ p.nombres || `Pasajero ${i + 1}` }} · {{ etiquetaTipo(p.tipo) }}</span><b>{{ p.asiento ? `Asiento ${p.asiento}` : 'Sin asiento' }}</b></li>
            </ul>
          </aside>
        </div>
        <div class="acciones">
          <button class="btn" type="button" :disabled="!asientosCompletos" @click="irAPasajeros">Continuar a pasajeros →</button>
        </div>
      </section>

      <!-- Paso 3 -->
      <section v-else class="tarjeta">
        <h2>Resumen de tu reserva</h2>
        <div class="table-scroll"><table class="tabla">
          <thead><tr><th>Boleto</th><th>Asiento</th><th>Tipo</th><th>Precio unitario</th><th>Descuento</th><th>Total</th></tr></thead>
          <tbody>
            <tr v-for="(p, i) in reserva.pasajeros" :key="i">
              <td>{{ p.nombres }}<small>{{ p.cedula }}</small></td><td>{{ p.asiento }}</td><td>{{ etiquetaTipo(p.tipo) }}</td>
              <td>{{ dinero(tarifa.detalle[i].precio_unitario) }}</td>
              <td>{{ tarifa.detalle[i].descuento ? `${tarifa.detalle[i].descuento_porcentaje}% (−${dinero(tarifa.detalle[i].descuento)})` : '—' }}</td><td>{{ dinero(tarifa.detalle[i].total) }}</td>
            </tr>
          </tbody>
        </table></div>
        <dl class="totales">
          <div><dt>Subtotal</dt><dd>{{ dinero(tarifa.subtotal) }}</dd></div>
          <div><dt>Descuentos</dt><dd>−{{ dinero(tarifa.descuento_total) }}</dd></div>
          <div><dt>IVA (0%)</dt><dd>{{ dinero(tarifa.impuestos) }}</dd></div>
          <div class="total"><dt>Total a pagar</dt><dd>{{ dinero(tarifa.total) }}</dd></div>
        </dl>
        <div class="acciones">
          <button class="btn sec" type="button" :disabled="cargando" @click="paso = 2">← Pasajeros</button>
          <button class="btn" type="button" :disabled="cargando" @click="confirmar">{{ cargando ? 'Reservando…' : 'Reservar y continuar al pago' }}</button>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.reserva { max-width: 980px; padding-top: 12px; padding-bottom: 56px; }
.reserva .page-heading { margin-bottom: 18px; }
.reserva .page-heading h1 { margin: 6px 0 8px; font-size: clamp(28px, 4vw, 40px); letter-spacing: -.045em; }
.reserva .breadcrumb { color: #5d7386; font-weight: 650; text-decoration: none; }
.journey-label { display: flex; align-items: center; gap: 8px; margin: 10px 0 0; color: #2f7cf6; font-weight: 700; }
.reserva .page-heading > p:last-child { color: #5d7386; }
.pasos { display: flex; gap: 8px; list-style: none; padding: 4px; margin: 0 0 16px; background: #fff; border-radius: 16px; border: 1px solid #e3eef6; }
.pasos li { flex: 1; display: flex; align-items: center; justify-content: center; gap: 6px; padding: 10px 4px; border: 0; border-radius: 12px; background: transparent; color: #6b7c8a; font-size: 13px; font-weight: 700; transition: background .16s ease, color .16s ease; }
.pasos li span { display: grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; background: #eef4f8; color: #173044; }
.pasos li.activo { background: #e8f3ff; color: #1d4f91; }
.pasos li.activo span { background: #2f7cf6; color: #fff; }
.pasos li.hecho { color: #1d4f91; }
.pasos li.hecho span { background: #d7e9ff; color: #1d4f91; }
.tarjeta { background: #fff; border: 1px solid #e3eef6; border-radius: 18px; padding: clamp(16px, 3vw, 24px); display: grid; gap: 18px; box-shadow: 0 12px 32px #0c4a7a10; }
.tarjeta h2, .seat-summary h3 { margin: 0; letter-spacing: -.035em; }
.seat-layout { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 18px; align-items: start; }
.seat-stage { display: grid; gap: 14px; }
.seat-summary { border: 1px solid var(--border); border-radius: 14px; padding: 16px; }
.aviso { background: var(--danger-bg); color: var(--danger); border: 1px solid var(--border); padding: 10px 14px; border-radius: 10px; font-size: 14px; }
.cantidad { display: flex; align-items: center; gap: 14px; font-weight: 600; color: var(--text); }
.cantidad span { margin-right: auto; }
.cantidad button { width: 34px; height: 34px; border-radius: 50%; border: 1px solid #2f7cf6; background: #fff; color: #2f7cf6; font-size: 18px; }
.reserva :deep(.bus) { background: #f7fbfe; border-color: #e3eef6; }
.reserva :deep(.asiento) { border-color: #2f7cf6; color: #1d4f91; }
.reserva :deep(.asiento.elegido) { background: #2f7cf6; border-color: #2f7cf6; color: #fff; }
.reserva :deep(.leyenda i) { border-color: #2f7cf6; }
.reserva :deep(.leyenda i.elegido) { background: #2f7cf6; }
.cantidad button:disabled { opacity: .4; cursor: not-allowed; }
.pasajero { border: 1px solid var(--color-borde); border-radius: 12px; padding: 14px 18px 18px; display: grid; grid-template-columns: 1fr 1fr; gap: 12px 16px; align-items: start; }
.pasajero legend { padding: 0 8px; font-weight: 700; color: var(--brand); }
.pasajero label { display: grid; align-content: start; gap: 5px; margin: 0; font-size: 13px; font-weight: 600; color: var(--text); }
.pasajero input, .pasajero select { margin: 0; width: 100%; box-sizing: border-box; padding: 10px 12px; border: 1px solid var(--border); border-radius: 9px; background: var(--surface); }
.pasajero input[readonly] { background: var(--surface-soft); color: var(--muted); }
.pasajero input.malo { border-color: var(--danger); }
.pasajero small { font-weight: 400; color: var(--danger); }
.pasajero small.nota { color: var(--muted); }
.buscar-pasajero { grid-column: 1 / -1; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.ayuda { color: var(--muted); }
.lista-resumen { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
.lista-resumen li { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 5px 12px; padding: 10px 14px; background: var(--surface-soft); border-radius: 9px; font-size: 14px; }
.acciones { display: flex; justify-content: space-between; gap: 12px; }
.btn { background: #2f7cf6; color: #fff; border: 0; border-radius: 12px; padding: 12px 22px; font-weight: 750; }
.btn:hover:not(:disabled) { background: #1d6ae4; }
.btn:disabled { opacity: .55; cursor: not-allowed; }
.btn.sec { background: #fff; color: #1d4f91; border: 1px solid #d7e6f2; }
.tabla { width: 100%; border-collapse: collapse; font-size: 14px; }
.tabla th { text-align: left; font-size: 12px; color: var(--muted); padding: 8px; border-bottom: 1px solid var(--color-borde); }
.tabla td { padding: 10px 8px; border-bottom: 1px solid var(--surface-soft); }
.tabla td small { display: block; color: var(--muted); font-size: 11px; }
.totales { margin: 0; display: grid; gap: 6px; justify-self: end; min-width: 240px; }
.totales div { display: flex; justify-content: space-between; gap: 24px; }
.totales dt { color: var(--muted); }
.totales dd { margin: 0; font-weight: 700; }
.totales .total { font-size: 18px; padding-top: 8px; border-top: 1px solid var(--color-borde); color: #1d4f91; }
.exito h2 { color: var(--success); }
@media (max-width: 640px) { .pasajero, .seat-layout { grid-template-columns: 1fr; } .tabla { font-size: 12px; } }
</style>
