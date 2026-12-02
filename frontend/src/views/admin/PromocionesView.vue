<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PanelLayout from '../../components/panel/PanelLayout.vue'
import AppModal from '../../components/ui/AppModal.vue'
import { useAuthStore } from '../../stores/auth'
import { leerImagen, request } from '../../services/http'

const auth = useAuthStore()
const route = useRoute(), router = useRouter()
const admin = computed(() => auth.rolFront === 'ADMINISTRADOR')
const hoy = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Guayaquil' })
const condiciones = ref({ precio_diario: 0, instrucciones: '' })
const rutas = ref([])
const promociones = ref([])
const filtro = ref('')
const cargando = ref(true)
const ocupado = ref(false)
const error = ref('')
const aviso = ref('')
const errorModal = ref('')
const modalidad = ref('')
const solicitud = reactive({ ruta_id: '', desde: hoy, hasta: hoy, referencia: '' })
const archivo = ref(null)
const cooperativaSeleccionada = ref(null)
const cooperativaPublicada = ref('')
const rutasPublicadas = ref([])
const cooperativasDisponibles = computed(() => [...new Map(rutas.value.map(r =>
  [r.cooperativa_id, {id:r.cooperativa_id,nombre:r.cooperativa}])).values()])
const rutasDisponibles = computed(() => rutas.value.filter(r => r.cooperativa_id === cooperativaPublicada.value))
watch(cooperativaPublicada, () => { rutasPublicadas.value = [] })
const ajustes = reactive({ precio_diario: 0, instrucciones: '' })
const revisada = ref(null)
const comprobante = ref('')
const verificado = ref(false)
const motivo = ref('')
const pagina = ref(1)
watch([cooperativaSeleccionada, filtro], () => { pagina.value = 1 })

const dias = computed(() => (Date.parse(solicitud.hasta) - Date.parse(solicitud.desde)) / 86400000 + 1)
const vigenciaValida = computed(() => solicitud.desde >= hoy && dias.value >= 1 && dias.value <= 30)
const total = computed(() => vigenciaValida.value ? Math.round(condiciones.value.precio_diario * 100) * dias.value / 100 : 0)
const estados = ['PENDIENTE', 'APROBADA', 'RECHAZADA', 'RETIRADA']
const filtradas = computed(() => promociones.value.filter(p =>
  (!filtro.value || p.estado === filtro.value) && (!admin.value || !cooperativaSeleccionada.value || p.cooperativa_id === cooperativaSeleccionada.value)))
const cooperativasPromocion = computed(() => {
  const grupos = new Map()
  for (const p of filtradas.value) {
    if (!grupos.has(p.cooperativa_id)) grupos.set(p.cooperativa_id,{id:p.cooperativa_id,nombre:p.cooperativa,rutas:new Set(),vigentes:new Set()})
    const grupo=grupos.get(p.cooperativa_id)
    grupo.rutas.add(p.ruta_id)
    if (p.estado==='APROBADA' && p.desde<=hoy && p.hasta>=hoy) grupo.vigentes.add(p.ruta_id)
  }
  return [...grupos.values()].sort((a,b)=>a.nombre.localeCompare(b.nombre))
})
const nombreCooperativa = computed(() => promociones.value.find(p=>p.cooperativa_id===cooperativaSeleccionada.value)?.cooperativa || '')
const paginas = computed(() => Math.max(1, Math.ceil(filtradas.value.length / 10)))
const filas = computed(() => filtradas.value.slice((pagina.value - 1) * 10, pagina.value * 10))
const usd = valor => `USD ${Number(valor).toFixed(2)}`

function etiqueta(p) {
  if (p.estado === 'APROBADA') {
    if (p.hasta < hoy) return 'Finalizada'
    return p.desde > hoy ? 'Programada' : 'Aprobada'
  }
  return { PENDIENTE: 'En revisión', RECHAZADA: 'Rechazada', RETIRADA: 'Retirada' }[p.estado]
}

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    const [lista, terminos, opciones] = await Promise.all([
      request('/promociones'), request('/promociones/condiciones'),
      admin.value ? request('/promociones/rutas') : request('/panel/opciones'),
    ])
    promociones.value = lista
    condiciones.value = terminos
    rutas.value = admin.value ? opciones : opciones?.rutas_promocion || []
    pagina.value = Math.min(pagina.value, paginas.value)
  } catch (e) { error.value = e.message }
  finally { cargando.value = false }
}
onMounted(cargar)
watch([() => route.query.configurar, cargando], ([configurar, pendiente]) => {
  if (admin.value && configurar === '1' && !pendiente && !error.value) abrir('condiciones')
})

function cerrarModal() {
  modalidad.value = ''
  if (route.query.configurar === '1') router.replace('/promociones')
}

function abrir(tipo, item = null) {
  errorModal.value = ''
  revisada.value = item
  comprobante.value = ''
  verificado.value = false
  motivo.value = ''
  if (tipo === 'condiciones') Object.assign(ajustes, condiciones.value)
  if (tipo === 'publicacion') {
    Object.assign(solicitud, { desde:hoy, hasta:hoy })
    cooperativaPublicada.value = cooperativasDisponibles.value.some(c=>c.id===cooperativaSeleccionada.value) ? cooperativaSeleccionada.value : ''
    rutasPublicadas.value = []
  }
  if (tipo === 'solicitud') {
    Object.assign(solicitud, { ruta_id: '', desde: hoy, hasta: hoy, referencia: '' })
    archivo.value = null
  }
  modalidad.value = tipo
}

async function mostrarComprobante() {
  if (ocupado.value) return
  ocupado.value = true
  errorModal.value = ''
  try {
    comprobante.value = (await request(`/promociones/${revisada.value.id}/comprobante`)).comprobante
  } catch (e) { errorModal.value = e.message }
  finally { ocupado.value = false }
}

async function guardar(estado) {
  if (ocupado.value) return
  ocupado.value = true
  errorModal.value = ''
  try {
    if (modalidad.value === 'condiciones') {
      await request('/promociones/condiciones', { method: 'PUT', body: JSON.stringify(ajustes) })
      aviso.value = 'Condiciones actualizadas.'
    } else if (modalidad.value === 'publicacion') {
      if (!vigenciaValida.value || !cooperativaPublicada.value || !rutasPublicadas.value.length) throw new Error('Selecciona una cooperativa, una o más rutas y una vigencia de 1 a 30 días.')
      await request('/promociones/publicar', { method:'POST', body:JSON.stringify({
        cooperativa_id:cooperativaPublicada.value, ruta_ids:[...rutasPublicadas.value],
        desde:solicitud.desde, hasta:solicitud.hasta,
      }) })
      cooperativaSeleccionada.value = cooperativaPublicada.value
      aviso.value = 'Promoción creada para las rutas seleccionadas de la cooperativa.'
    } else if (modalidad.value === 'solicitud') {
      if (!vigenciaValida.value || !archivo.value) throw new Error('Selecciona una vigencia de 1 a 30 días y adjunta el comprobante.')
      const imagen = await leerImagen(archivo.value)
      await request('/promociones', {
        method: 'POST', body: JSON.stringify({ ...solicitud, monto: total.value, comprobante: imagen }),
      })
      aviso.value = 'Solicitud enviada. La promoción se publicará si se aprueba y empieza su vigencia.'
    } else {
      if (estado !== 'APROBADA' && !motivo.value.trim()) throw new Error('Indica el motivo del cambio.')
      await request(`/promociones/${revisada.value.id}`, {
        method: 'PATCH', body: JSON.stringify({ estado, motivo: motivo.value, comprobante_verificado: verificado.value }),
      })
      aviso.value = 'Estado de la promoción actualizado.'
    }
    cerrarModal()
    await cargar()
  } catch (e) { errorModal.value = e.message }
  finally { ocupado.value = false }
}
</script>

<template>
  <PanelLayout titulo="Promociones de rutas" descripcion="Promociones por cooperativa y rutas con prioridad en las búsquedas." etiqueta="Gestión de la operación">
    <template #acciones>
      <button v-if="admin" class="btn-primary" :disabled="cargando||!!error||!rutas.length" @click="abrir('publicacion')">Crear promoción</button>
      <button v-if="!admin" class="btn-primary" :disabled="cargando || !!error || !condiciones.precio_diario || !rutas.length" @click="abrir('solicitud')">Solicitar promoción</button>
    </template>
    <p v-if="!admin && !cargando && !error && !condiciones.precio_diario" class="information-note warning">Las solicitudes de promoción están deshabilitadas.</p>
    <p v-else-if="!admin && !cargando && !error && !rutas.length" class="information-note warning">Necesitas una ruta con frecuencias y buses activos para solicitar una promoción.</p>
    <p v-else-if="!admin && !cargando && !error" class="information-note">Tarifa vigente: {{ usd(condiciones.precio_diario) }} por día.</p>
    <div v-if="aviso" class="alert success" role="status">{{ aviso }}</div>
    <div v-if="error" class="alert error" role="alert">{{ error }} <button class="btn-quiet" @click="cargar">Reintentar</button></div>
    <div v-if="admin && cooperativaSeleccionada" class="toolbar detalle-cooperativa">
      <button type="button" class="btn-secondary" @click="cooperativaSeleccionada=null">← Todas las cooperativas</button>
      <strong>{{ nombreCooperativa }}</strong>
    </div>
    <section class="card">
      <div class="card-heading">
        <h2>{{ admin ? (cooperativaSeleccionada ? 'Rutas promocionadas' : 'Cooperativas con promociones') : 'Mis promociones' }}</h2>
        <select v-model="filtro" class="control" aria-label="Estado de la promoción" @change="pagina=1">
          <option value="">Todos los estados</option>
          <option v-for="estado in estados" :key="estado" :value="estado">{{ estado }}</option>
        </select>
      </div>
      <p v-if="cargando" class="loading-state" role="status">Cargando promociones…</p>
      <div v-else-if="admin && !cooperativaSeleccionada && cooperativasPromocion.length" class="table-scroll">
        <table class="data-table">
          <thead><tr><th>Cooperativa</th><th>Rutas registradas</th><th>Rutas con promoción vigente</th><th>Acciones</th></tr></thead>
          <tbody><tr v-for="c in cooperativasPromocion" :key="c.id">
            <td><button type="button" class="btn-quiet" @click="cooperativaSeleccionada=c.id">{{ c.nombre }}</button></td>
            <td>{{ c.rutas.size }}</td><td>{{ c.vigentes.size }}</td>
            <td><button type="button" class="btn-secondary" @click="cooperativaSeleccionada=c.id">Ver rutas</button></td>
          </tr></tbody>
        </table>
      </div>
      <div v-else-if="!filas.length" class="empty-state"><h3>No hay promociones para mostrar</h3></div>
      <div v-else class="table-scroll">
        <table class="data-table">
          <thead><tr><th>Ruta</th><th>Vigencia</th><th>Importe</th><th>Estado</th><th>Acciones</th></tr></thead>
          <tbody>
            <tr v-for="p in filas" :key="p.id">
              <td><strong>{{ p.origen }} → {{ p.destino }}</strong><small>{{ p.cooperativa }}</small></td>
              <td>{{ p.desde }} a {{ p.hasta }}</td>
              <td class="numeric">{{ p.monto ? usd(p.monto) : 'Publicación directa' }}</td>
              <td>{{ etiqueta(p) }}<small v-if="p.motivo">{{ p.motivo }}</small></td>
              <td><button class="btn-secondary" @click="abrir('revision', p)">{{ admin && p.estado === 'PENDIENTE' ? 'Revisar' : 'Ver detalle' }}</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <div v-if="paginas>1 && (!admin || cooperativaSeleccionada)" class="toolbar" style="margin-top:16px">
      <span class="muted">Página {{ pagina }} de {{ paginas }}</span>
      <div class="toolbar-controls">
        <button class="btn-secondary" :disabled="pagina===1" @click="pagina--">Anterior</button>
        <button class="btn-secondary" :disabled="pagina===paginas" @click="pagina++">Siguiente</button>
      </div>
    </div>

    <AppModal :abierto="!!modalidad" :titulo="{ condiciones:'Condiciones de promoción', solicitud:'Solicitar promoción', publicacion:'Crear promoción', revision:'Detalle de promoción' }[modalidad]" :ocupado="ocupado" @cerrar="cerrarModal">
      <p v-if="errorModal" class="alert error" role="alert">{{ errorModal }}</p>
      <form v-if="modalidad==='condiciones'" class="form-grid" @submit.prevent="guardar()">
        <label class="form-field full-width">Tarifa por día (USD)
          <input v-model.number="ajustes.precio_diario" type="number" min="0" max="10000" step="0.01" required>
          <small>USD 0 suspende las solicitudes nuevas.</small>
        </label>
        <label class="form-field full-width">Instrucciones de transferencia
          <textarea v-model.trim="ajustes.instrucciones" rows="4" maxlength="500" :required="ajustes.precio_diario>0"></textarea>
        </label>
        <div class="form-actions full-width"><button class="btn-primary" :disabled="ocupado">Guardar condiciones</button></div>
      </form>
      <form v-else-if="modalidad==='publicacion'" class="form-grid" @submit.prevent="guardar()">
        <label class="form-field full-width">Cooperativa
          <select v-model="cooperativaPublicada" required>
            <option value="" disabled>Seleccionar cooperativa</option>
            <option v-for="c in cooperativasDisponibles" :key="c.id" :value="c.id">{{ c.nombre }}</option>
          </select>
        </label>
        <fieldset class="form-field full-width rutas-promocion" :disabled="!cooperativaPublicada">
          <legend>Rutas de la cooperativa</legend>
          <p v-if="!cooperativaPublicada" class="muted">Selecciona una cooperativa para ver sus rutas.</p>
          <label v-for="r in rutasDisponibles" :key="r.ruta_id" class="check-label">
            <input v-model="rutasPublicadas" type="checkbox" :value="r.ruta_id"> {{ r.origen }} → {{ r.destino }}
          </label>
        </fieldset>
        <label class="form-field">Desde<input v-model="solicitud.desde" :min="hoy" type="date" required></label>
        <label class="form-field">Hasta<input v-model="solicitud.hasta" :min="solicitud.desde || hoy" type="date" required></label>
        <p class="muted full-width">Selecciona una o más rutas. Tendrán prioridad en las búsquedas durante la vigencia de 1 a 30 días.</p>
        <div class="form-actions full-width"><button class="btn-primary" :disabled="ocupado||!vigenciaValida||!cooperativaPublicada||!rutasPublicadas.length">Crear promoción para {{ rutasPublicadas.length }} ruta(s)</button></div>
      </form>
      <form v-else-if="modalidad==='solicitud'" class="form-grid" @submit.prevent="guardar()">
        <label class="form-field full-width">Ruta
          <select v-model="solicitud.ruta_id" required><option disabled value="">Seleccionar ruta</option><option v-for="ruta in rutas" :key="ruta.id" :value="ruta.id">{{ ruta.nombre }}</option></select>
        </label>
        <label class="form-field">Desde<input v-model="solicitud.desde" :min="hoy" type="date" required></label>
        <label class="form-field">Hasta<input v-model="solicitud.hasta" :min="solicitud.desde || hoy" type="date" required></label>
        <div class="information-note full-width"><strong v-if="vigenciaValida">{{ dias }} días · Total {{ usd(total) }}</strong><strong v-else>Selecciona entre 1 y 30 días.</strong><p class="instrucciones">{{ condiciones.instrucciones }}</p></div>
        <label class="form-field full-width">Referencia de transferencia<input v-model.trim="solicitud.referencia" maxlength="100" required></label>
        <label class="form-field full-width">Comprobante<input type="file" accept="image/png,image/jpeg" required @change="archivo=$event.target.files[0]"><small>PNG o JPEG, hasta 2 MB.</small></label>
        <div class="form-actions full-width"><button class="btn-primary" :disabled="ocupado || !vigenciaValida">Enviar a revisión</button></div>
      </form>
      <template v-else-if="modalidad==='revision' && revisada">
        <dl class="detail-list">
          <div><dt>Ruta</dt><dd>{{ revisada.origen }} → {{ revisada.destino }}</dd></div>
          <div><dt>Cooperativa</dt><dd>{{ revisada.cooperativa }}</dd></div>
          <div><dt>Vigencia</dt><dd>{{ revisada.desde }} a {{ revisada.hasta }}</dd></div>
          <div><dt>Referencia</dt><dd>{{ revisada.referencia }}</dd></div>
          <div v-if="revisada.monto"><dt>Total</dt><dd>{{ usd(revisada.monto) }}</dd></div>
          <div><dt>Estado</dt><dd>{{ etiqueta(revisada) }}</dd></div>
          <div v-if="revisada.motivo"><dt>Motivo</dt><dd>{{ revisada.motivo }}</dd></div>
        </dl>
        <div v-if="revisada.monto" class="adjunto">
          <button v-if="!comprobante" class="btn-secondary" :disabled="ocupado" @click="mostrarComprobante">Ver comprobante</button>
          <img v-else :src="comprobante" alt="Comprobante de transferencia de la promoción">
        </div>
        <template v-if="admin && (revisada.estado==='PENDIENTE' || revisada.estado==='APROBADA')">
          <label v-if="revisada.estado==='PENDIENTE'" class="check-label"><input v-model="verificado" type="checkbox" :disabled="!comprobante"> Verifiqué el abono de la transferencia.</label>
          <label class="form-field motivo">Motivo de rechazo o retiro<textarea v-model.trim="motivo" rows="2" maxlength="255"></textarea></label>
          <div class="form-actions">
            <button v-if="revisada.estado==='PENDIENTE'" class="btn-primary" :disabled="ocupado || !verificado || revisada.hasta<hoy" @click="guardar('APROBADA')">Aprobar promoción</button>
            <button class="btn-danger" :disabled="ocupado || !motivo" @click="guardar(revisada.estado==='PENDIENTE'?'RECHAZADA':'RETIRADA')">{{ revisada.estado==='PENDIENTE'?'Rechazar':'Retirar promoción' }}</button>
          </div>
        </template>
      </template>
    </AppModal>
  </PanelLayout>
</template>

<style scoped>
.detalle-cooperativa { margin-bottom:16px; }
.rutas-promocion { border:1px solid var(--border); border-radius:8px; padding:16px; }
.rutas-promocion .check-label { padding:8px 0; }
.instrucciones { margin: 6px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.adjunto { margin: 16px 0; }
.adjunto img { display: block; max-width: 100%; max-height: 350px; object-fit: contain; }
.motivo { margin: 16px 0; }
</style>