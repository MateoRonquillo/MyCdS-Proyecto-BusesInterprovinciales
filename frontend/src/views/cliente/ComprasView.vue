<script setup>
import { computed, inject, onMounted, onUnmounted, ref } from 'vue'
import { routeLocationKey } from 'vue-router'
import GoogleWalletButton from '../../components/cliente/GoogleWalletButton.vue'
import AppModal from '../../components/ui/AppModal.vue'
import AppIcon from '../../components/ui/AppIcon.vue'
import StatusBadge from '../../components/ui/StatusBadge.vue'
import { request, descargar, leerImagen } from '../../services/http'
const formatoFecha=valor=>new Date(/Z$|[+-]\d{2}:\d{2}$/.test(valor)?valor:valor+'Z').toLocaleString('es-EC',{timeZone:'America/Guayaquil'})
const props=defineProps({oficina:Boolean,vistaInicial:{type:String,default:'reservas'}})
const route = inject(routeLocationKey, null)
const reservas=ref([]),pagos=ref([]),avisos=ref([]),error=ref(''),aviso=ref(''),ocupado=ref(false),cargando=ref(true),tab=ref(props.vistaInicial)
const busqueda=ref(''),filtroEstado=ref(''),pagina=ref(1),seleccion=ref(null),metodo=ref('TRANSFERENCIA'),referencia=ref(''),comprobante=ref(null),errorModal=ref('')
const pagoSeleccionado=ref(null),motivo=ref(''),respaldo=ref(false),vistaComprobante=ref(''),comprobanteAbierto=ref(false),cancelacion=ref(null)
const reservasPorId=computed(()=>new Map(reservas.value.map(r=>[r.reserva_id,r])))
const filtrados=computed(()=>reservas.value.filter(r=>(!filtroEstado.value||r.estado===filtroEstado.value)&&[r.reserva_id,r.pasajero_nombre,r.pasajero_cedula,r.origen,r.destino].some(v=>String(v??'').toLowerCase().includes(busqueda.value.toLowerCase()))))
const paginas=computed(()=>Math.max(1,Math.ceil(filtrados.value.length/8)))
const filas=computed(()=>filtrados.value.slice((Math.min(pagina.value,paginas.value)-1)*8,Math.min(pagina.value,paginas.value)*8))
const pendientes = computed(() => {
  const grupos = new Map()
  for (const pago of pagos.value.filter(p => p.estado === 'PENDIENTE')) {
    const clave = pago.lote_id || pago.id
    if (!grupos.has(clave)) grupos.set(clave, { ...pago, items: [] })
    grupos.get(clave).items.push({ pago, reserva: reservasPorId.value.get(pago.reserva_id) })
  }
  return [...grupos.values()].map(grupo => ({
    ...grupo,
    total: grupo.items.reduce((suma, { pago }) => suma + Math.round(pago.monto * 100), 0) / 100,
  }))
})
const requiereRespaldo = computed(() => pagoSeleccionado.value?.items.some(
  ({ reserva }) => reserva && reserva.tipo_pasajero !== 'GENERAL',
))
const lotePago = ref([])
const reloj = ref(Date.now())
let intervalo
const montoPago = computed(() => lotePago.value.reduce((suma, r) => suma + Math.round(r.precio * 100), 0) / 100)
const restante = computed(() => {
  const plazos = lotePago.value.filter(r => r.vence_en).map(r => Date.parse(r.vence_en))
  return plazos.length ? Math.max(0, Math.ceil((Math.min(...plazos) - reloj.value) / 1000)) : null
})
const tiempoPago = computed(() => restante.value === null ? '' :
  `${Math.floor(restante.value / 60)}:${String(restante.value % 60).padStart(2, '0')}`)
const metricas=computed(()=>[['Reservas',reservas.value.length],['Por revisar',pendientes.value.length],['Boletos confirmados',reservas.value.filter(r=>r.estado==='CONFIRMADA').length],['Pendientes de pago',reservas.value.filter(r=>r.estado==='PENDIENTE').length]])
async function cargar(){cargando.value=true;error.value='';try{[reservas.value,pagos.value,avisos.value]=await Promise.all([request('/reservas/historial'),request('/pagos'),request('/notificaciones')])}catch(e){error.value=e.message}finally{cargando.value=false}}
onMounted(async () => {
  intervalo = setInterval(() => { reloj.value = Date.now() }, 1000)
  await cargar()
  if (props.oficina || typeof route?.query.pagar !== 'string') return
  const ids = [...new Set(route.query.pagar.split(',').map(Number))]
  const porPagar = ids.map(id => reservasPorId.value.get(id))
  if (ids.length <= 10 && porPagar.every(r => r?.estado === 'PENDIENTE')) abrirPago(porPagar[0], porPagar)
})
onUnmounted(() => clearInterval(intervalo))
async function ejecutar(fn,mensaje=''){if(ocupado.value)return;ocupado.value=true;error.value='';aviso.value='';try{await fn();if(mensaje)aviso.value=mensaje;await cargar()}catch(e){error.value=e.message}finally{ocupado.value=false}}
function abrirPago(r, grupo = [r]) {
  seleccion.value = r
  lotePago.value = r.compra_id ? reservas.value.filter(
    boleto => boleto.compra_id === r.compra_id && boleto.estado === 'PENDIENTE',
  ) : grupo
  reloj.value = Date.now()
  metodo.value = 'TRANSFERENCIA'
  referencia.value = ''
  comprobante.value = null
  errorModal.value = ''
}
async function registrar() {
  if (ocupado.value || restante.value === 0) return
  ocupado.value = true
  errorModal.value = ''
  try {
    const imagen = metodo.value === 'EFECTIVO' ? null : await leerImagen(comprobante.value)
    const porLote = lotePago.value.length > 1
    const ids = lotePago.value.map(r => r.reserva_id)
    await request(porLote ? '/pagos/lote' : '/pagos', {
      method: 'POST',
      body: JSON.stringify({
        ...(porLote ? { reserva_ids: ids } : { reserva_id: ids[0] }),
        metodo_pago: metodo.value, monto: montoPago.value, referencia: referencia.value || null, comprobante: imagen,
      }),
    })
    seleccion.value = null
    aviso.value = 'El comprobante quedó registrado para revisión.'
    await cargar()
  } catch (e) { errorModal.value = e.message }
  finally { ocupado.value = false }
}
function abrirRevision(p){pagoSeleccionado.value=p;respaldo.value=false;motivo.value='';vistaComprobante.value='';errorModal.value=''}
async function verComprobante(p){if(ocupado.value)return;ocupado.value=true;errorModal.value='';try{vistaComprobante.value=(await request(`/pagos/${p.id}/comprobante`)).comprobante}catch(e){errorModal.value=e.status===404?'Este pago en efectivo no tiene comprobante adjunto.':e.message}finally{ocupado.value=false}}
async function revisar(aprobar) {
  if (ocupado.value) return
  ocupado.value = true
  errorModal.value = ''
  const { id, items } = pagoSeleccionado.value
  try {
    await request(`/pagos/${id}/${aprobar ? 'aprobar' : 'rechazar'}`, {
      method: 'POST', body: JSON.stringify(aprobar ? { descuento_verificado: respaldo.value } : { motivo: motivo.value.trim() }),
    })
    pagoSeleccionado.value = null
    vistaComprobante.value = ''
    aviso.value = aprobar ? `Pago aprobado. Boletos emitidos: ${items.length}.` : 'Pago rechazado. El comprador puede volver a presentar el comprobante.'
    await cargar()
  } catch (e) { errorModal.value = e.message }
  finally { ocupado.value = false }
}
async function cancelar(){if(ocupado.value)return;ocupado.value=true;errorModal.value='';try{await request(`/reservas/${cancelacion.value.reserva_id}`,{method:'DELETE'});cancelacion.value=null;aviso.value='Reserva cancelada y asiento liberado.';await cargar()}catch(e){errorModal.value=e.message}finally{ocupado.value=false}}
</script>
<template><section :class="oficina?'':'page-container customer-purchases'">
<header v-if="!oficina" class="page-intro compras-heading">
  <div><p class="compras-label"><AppIcon name="ticket" :size="19"/> Pasajes</p><h1>Mis compras</h1><p class="intro-description">Consulta tus reservas, registra pagos y descarga tus boletos.</p></div>
  <RouterLink class="btn-primary" to="/viajes">Buscar viajes<AppIcon name="arrow" :size="16"/></RouterLink>
</header>
<div v-if="aviso" class="alert success" role="status">{{ aviso }}</div><div v-if="error" class="alert error" role="alert">{{ error }}</div>
<div v-if="oficina&&!cargando" class="metric-grid"><article v-for="[titulo,valor] in metricas" :key="titulo" class="card metric-card"><span class="metric-label">{{ titulo }}</span><strong class="metric-value">{{ valor }}</strong></article></div>
<nav class="tabs" aria-label="Gestión de compras"><button class="tab" :aria-pressed="tab==='reservas'" @click="tab='reservas'">{{ oficina?'Reservas y boletos':'Compras y boletos' }}</button><button v-if="oficina" class="tab" :aria-pressed="tab==='pagos'" @click="tab='pagos'">Revisión de pagos <span class="tab-count">{{ pendientes.length }}</span></button><button class="tab" :aria-pressed="tab==='notificaciones'" @click="tab='notificaciones'">Notificaciones <span v-if="avisos.some(n=>!n.leida)" class="tab-count">{{ avisos.filter(n=>!n.leida).length }}</span></button></nav>
<div v-if="cargando" class="loading-state" role="status">Cargando reservas y pagos…</div>
<template v-else><template v-if="tab==='reservas'"><div class="toolbar"><div class="search-control"><AppIcon name="search" :size="17"/><input v-model="busqueda" class="control" :placeholder="oficina?'Buscar pasajero, cédula o reserva…':'Buscar reserva o destino…'" aria-label="Buscar reservas" @input="pagina=1"></div><div class="toolbar-controls"><select v-model="filtroEstado" class="control" aria-label="Estado de reserva" @change="pagina=1"><option value="">Todos los estados</option><option>PENDIENTE</option><option>PAGO_EN_REVISION</option><option>CONFIRMADA</option><option>CANCELADA</option><option>EXPIRADA</option></select><button class="icon-button" :disabled="ocupado" aria-label="Actualizar compras" @click="cargar"><AppIcon name="refresh"/></button></div></div>
<section class="card purchase-results"><div v-if="!filtrados.length" class="empty-state"><AppIcon name="ticket" :size="32"/><h3>No hay reservas que mostrar</h3><p>{{ busqueda||filtroEstado?'Prueba con otro filtro.':'Tus próximas compras aparecerán aquí.' }}</p></div><div v-else class="table-scroll"><table class="data-table" aria-label="Reservas y boletos"><thead><tr><th>Reserva y pasajero</th><th>Viaje</th><th>Importe</th><th>Estado</th><th>Acciones</th></tr></thead><tbody><tr v-for="r in filas" :key="r.reserva_id"><td><strong>#{{ r.reserva_id }} · {{ r.pasajero_nombre||'Pasajero' }}</strong><small>{{ r.pasajero_cedula }} · Asiento {{ r.asiento }}</small></td><td><strong>{{ r.origen }} → {{ r.destino }}</strong><small>{{ r.fecha_viaje }} · {{ r.hora_salida?.slice(0,5) }} · {{ r.cooperativa }}</small></td><td class="numeric">${{ r.precio.toFixed(2) }}<small>{{ r.tipo_pasajero.replaceAll('_',' ').toLowerCase() }}</small></td><td><StatusBadge :estado="r.estado"/></td><td><div class="table-actions"><template v-if="r.estado==='PENDIENTE'"><button class="btn-secondary" :disabled="ocupado" @click="abrirPago(r)">Registrar pago</button><button class="btn-quiet" :disabled="ocupado" @click="cancelacion=r;errorModal=''">Cancelar</button></template><template v-else-if="r.estado==='CONFIRMADA'"><button class="btn-secondary" :disabled="ocupado" @click="ejecutar(()=>descargar(`/boletos/${r.reserva_id}/descarga`,`boleto-${r.reserva_id}.pdf`))">Boleto PDF</button><button class="btn-quiet" :disabled="ocupado" @click="ejecutar(()=>descargar(`/boletos/${r.reserva_id}/qr`,`qr-${r.reserva_id}.png`))">QR</button><GoogleWalletButton v-if="!oficina" :reserva-id="r.reserva_id" :disabled="ocupado"/></template><span v-else class="small muted">{{ r.estado==='PAGO_EN_REVISION'?'Esperando revisión':'Sin acciones pendientes' }}</span></div></td></tr></tbody></table></div></section><div v-if="paginas>1" class="toolbar" style="margin-top:16px"><span class="small muted">Página {{ Math.min(pagina,paginas) }} de {{ paginas }}</span><div class="toolbar-controls"><button class="btn-secondary" :disabled="pagina<=1" @click="pagina--">Anterior</button><button class="btn-secondary" :disabled="pagina>=paginas" @click="pagina++">Siguiente</button></div></div>
</template>
<section v-else-if="tab==='pagos'&&oficina" class="card">
  <div class="card-heading">
    <div><h2>Pagos pendientes de revisión</h2><p>Revisa el comprobante y confirma todos los boletos de la compra.</p></div>
    <button class="icon-button" aria-label="Actualizar pagos" :disabled="ocupado" @click="cargar"><AppIcon name="refresh"/></button>
  </div>
  <div v-if="!pendientes.length" class="empty-state"><AppIcon name="check" :size="32"/><h3>La bandeja está al día</h3><p>No hay pagos pendientes de revisión.</p></div>
  <div v-else class="table-scroll">
    <table class="data-table">
      <thead><tr><th>Pago</th><th>Boletos</th><th>Método</th><th>Importe total</th><th></th></tr></thead>
      <tbody>
        <tr v-for="p in pendientes" :key="p.id">
          <td><strong>Pago #{{ p.id }}</strong><small>{{ p.items[0].reserva?.origen }} → {{ p.items[0].reserva?.destino }}</small></td>
          <td>{{ p.items.length }} {{ p.items.length === 1 ? 'boleto' : 'boletos' }}<small v-if="p.items.length === 1">{{ p.items[0].reserva?.pasajero_nombre }}</small></td>
          <td>{{ p.metodo_pago }}<small>{{ p.referencia || 'Ventanilla' }}</small></td>
          <td class="numeric">${{ p.total.toFixed(2) }}</td>
          <td><button class="btn-secondary" :disabled="ocupado" @click="abrirRevision(p)">Revisar pago</button></td>
        </tr>
      </tbody>
    </table>
  </div>
</section>
<section v-else class="card"><div class="card-heading"><h2>Actividad y notificaciones</h2><button class="icon-button" aria-label="Actualizar notificaciones" :disabled="ocupado" @click="cargar"><AppIcon name="refresh"/></button></div><div v-if="!avisos.length" class="empty-state"><h3>Sin novedades por ahora</h3><p>Aquí encontrarás los cambios de estado de tus operaciones.</p></div><article v-for="n in avisos" :key="n.id" class="notification-row"><span class="notification-dot" :class="{leida:n.leida}"></span><div><p>{{ n.mensaje }}</p><small>{{ formatoFecha(n.creado_en) }}</small></div><button v-if="!n.leida" class="btn-quiet" :disabled="ocupado" @click="ejecutar(()=>request(`/notificaciones/${n.id}/leer`,{method:'PATCH'}))">Marcar leída</button></article></section></template>
<AppModal :abierto="!!seleccion" titulo="Registrar pago" :descripcion="`${lotePago.length} boleto${lotePago.length===1?'':'s'} · USD ${montoPago.toFixed(2)}`" :ocupado="ocupado" @cerrar="seleccion=null"><form @submit.prevent="registrar"><div v-if="seleccion && !oficina" class="payment-journey"><AppIcon name="bus"/><div><strong>{{ seleccion.origen }} → {{ seleccion.destino }}</strong><small>{{ seleccion.fecha_viaje }} · {{ lotePago.length === 1 ? 'Asiento' : 'Asientos' }} {{ lotePago.map(r => r.asiento).join(', ') }}</small></div></div><p v-if="restante!==null && restante>0" class="information-note">Tiempo para adjuntar el comprobante: <strong>{{ tiempoPago }}</strong></p><p v-else-if="restante===0" class="alert error" role="alert">Venció el plazo de pago. Vuelve a buscar una salida para reservar.</p><div v-if="errorModal" class="alert error" role="alert">{{ errorModal }}</div><div class="form-grid"><label class="form-field full-width">Medio de pago<select v-model="metodo" :disabled="ocupado"><option value="TRANSFERENCIA">Transferencia bancaria</option><option value="DEPOSITO">Depósito bancario</option><option v-if="!oficina" disabled>Tarjeta de débito · No disponible</option><option v-if="!oficina" disabled>PayPal · No disponible</option><option v-if="oficina" value="EFECTIVO">Efectivo en ventanilla</option></select></label><template v-if="metodo!=='EFECTIVO'"><label class="form-field full-width">Referencia bancaria<input v-model.trim="referencia" required maxlength="100" :disabled="ocupado"></label><label class="form-field full-width">Comprobante<input type="file" accept="image/png,image/jpeg" required :disabled="ocupado" @change="comprobante=$event.target.files[0]"><small>PNG o JPEG, hasta 2 MB. Solo tú y el personal de revisión podrán consultarlo.</small></label></template><div class="form-actions full-width"><button class="btn-secondary" type="button" :disabled="ocupado" @click="seleccion=null">Volver</button><button class="btn-primary" :disabled="ocupado||restante===0">{{ ocupado?'Enviando…':'Enviar para revisión' }}</button></div></div></form></AppModal>
<AppModal :abierto="!!pagoSeleccionado" :titulo="`Revisar pago #${pagoSeleccionado?.id}`" :ocupado="ocupado" ancho @cerrar="pagoSeleccionado=null">
  <template v-if="pagoSeleccionado">
    <div v-if="errorModal" class="alert error" role="alert">{{ errorModal }}</div>
    <dl class="detail-list">
      <div><dt>Medio y referencia</dt><dd>{{ pagoSeleccionado.metodo_pago }} · {{ pagoSeleccionado.referencia || 'Sin referencia' }}</dd></div>
      <div class="total"><dt>Importe total</dt><dd>USD {{ pagoSeleccionado.total.toFixed(2) }}</dd></div>
    </dl>
    <div class="table-scroll">
      <table class="data-table">
        <caption>{{ pagoSeleccionado.items.length }} {{ pagoSeleccionado.items.length === 1 ? 'boleto' : 'boletos' }} en este pago</caption>
        <thead><tr><th>Reserva</th><th>Pasajero</th><th>Tarifa</th></tr></thead>
        <tbody>
          <tr v-for="{ pago, reserva } in pagoSeleccionado.items" :key="pago.id">
            <td>#{{ pago.reserva_id }}<small v-if="reserva?.asiento">Asiento {{ reserva.asiento }}</small></td>
            <td>{{ reserva?.pasajero_nombre || 'Pasajero' }}<small>{{ reserva?.pasajero_cedula }}</small></td>
            <td>{{ reserva?.tipo_pasajero?.replaceAll('_', ' ').toLowerCase() }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="receipt-preview">
      <button v-if="!vistaComprobante" class="btn-secondary" :disabled="ocupado" @click="verComprobante(pagoSeleccionado)">Ver comprobante adjunto</button>
      <img v-else :src="vistaComprobante" alt="Comprobante bancario del pago seleccionado">
    </div>
    <label v-if="requiereRespaldo" class="check-label"><input v-model="respaldo" type="checkbox" :disabled="ocupado">Verifiqué la cédula y el respaldo de cada tarifa preferencial.</label>
    <label class="form-field" style="margin-top:20px">Motivo de rechazo<textarea v-model="motivo" maxlength="255" rows="2" :disabled="ocupado" placeholder="Completa este campo solo si necesitas rechazar el pago."></textarea></label>
    <div class="form-actions" style="margin-top:20px">
      <button class="btn-danger" :disabled="ocupado||!motivo.trim()" @click="revisar(false)">Rechazar pago</button>
      <button class="btn-primary" :disabled="ocupado||(requiereRespaldo&&!respaldo)" @click="revisar(true)">{{ ocupado ? 'Procesando…' : pagoSeleccionado.items.length === 1 ? 'Aprobar y emitir boleto' : `Aprobar y emitir ${pagoSeleccionado.items.length} boletos` }}</button>
    </div>
  </template>
</AppModal>
<AppModal :abierto="!!cancelacion" titulo="Cancelar reserva" :ocupado="ocupado" @cerrar="cancelacion=null"><p class="muted">Se cancelará la reserva #{{ cancelacion?.reserva_id }} y el asiento volverá a estar disponible.</p><p v-if="errorModal" class="alert error" role="alert">{{ errorModal }}</p><div class="form-actions"><button class="btn-secondary" :disabled="ocupado" @click="cancelacion=null">Conservar reserva</button><button class="btn-danger" :disabled="ocupado" @click="cancelar">Confirmar cancelación</button></div></AppModal>
</section></template>
<style scoped>.customer-purchases{padding-block:45px;max-width:1200px}.tab-count{display:inline-grid;place-items:center;min-width:17px;height:17px;border-radius:4px;padding:0 4px;margin-left:5px;background:var(--brand-soft);font-size:9px;color:var(--brand)}.notification-row{padding:20px 24px;display:flex;gap:14px;align-items:flex-start;border-bottom:1px solid var(--border)}.notification-row:last-child{border-bottom:0}.notification-row>div{flex:1}.notification-row p{font-size:12px;margin:0 0 6px}.notification-row small{color:var(--muted);font-size:10px}.notification-dot{width:7px;height:7px;flex-shrink:0;border-radius:50%;background:var(--brand);margin-top:6px}.notification-dot.leida{background:var(--border)}.receipt-preview{margin:24px 0;padding:16px;border:1px dashed var(--border);border-radius:6px;text-align:center;background:var(--surface-soft)}.receipt-preview img{max-width:100%;max-height:400px;object-fit:contain}@media(max-width:620px){.notification-row{flex-wrap:wrap}}</style>
<style scoped>
.compras-heading { padding: 8px 2px 18px; background: transparent; }
.compras-heading h1 { margin: 6px 0; letter-spacing: -.045em; font-size: clamp(28px, 4vw, 36px); }
.compras-label { display: flex; align-items: center; gap: 7px; color: #2f7cf6; font-weight: 700; margin: 0; }
.customer-purchases { padding-top: 28px; }
.customer-purchases .btn-primary { background: #2f7cf6; border-radius: 12px; color: #fff; }
.customer-purchases .btn-primary:hover { background: #1d6ae4; }
.customer-purchases .purchase-results { border-radius: 18px; overflow: hidden; border-color: #e3eef6; box-shadow: 0 12px 32px #0c4a7a10; }
.customer-purchases .tabs { width: fit-content; max-width: 100%; margin-bottom: 18px; padding: 4px; gap: 4px; border: 1px solid #e3eef6; border-radius: 999px; background: #fff; }
.customer-purchases .tab { border: 0; border-radius: 999px; padding: 8px 14px; }
.customer-purchases .tab[aria-pressed=true] { background: #e8f3ff; color: #1d4f91; border-bottom-color: transparent; }
.customer-purchases .search-control input,
.customer-purchases .toolbar select.control { border-radius: 12px; border-color: #d7e6f2; background: #fff; min-height: 42px; }
.customer-purchases .toolbar { gap: 10px; }
.customer-purchases .table-actions { align-items: center; flex-wrap: wrap; white-space: normal; }
.payment-journey { display: flex; align-items: center; gap: 12px; padding: 12px; margin-bottom: 16px; border-radius: 10px; background: var(--brand-soft); color: var(--text); }
.payment-journey small { display: block; margin-top: 4px; color: var(--muted); }
@media (max-width: 700px) {
  .customer-purchases .purchase-results { border: 0; background: transparent; overflow: visible; box-shadow: none; }
  .customer-purchases .table-scroll { overflow: visible; }
  .customer-purchases .data-table { display: block; min-width: 0; }
  .customer-purchases .data-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .customer-purchases .data-table tbody { display: grid; gap: 12px; }
  .customer-purchases .data-table tr { display: grid; grid-template-columns: 1fr auto; padding: 14px; border: 1px solid var(--border); border-radius: 14px; background: var(--surface); }
  .customer-purchases .data-table td { min-width: 0; padding: 5px 0; border: 0; white-space: normal; }
  .customer-purchases .data-table td:nth-child(1), .customer-purchases .data-table td:nth-child(2), .customer-purchases .data-table td:last-child { grid-column: 1 / -1; }
  .customer-purchases .data-table td:nth-child(2) { grid-row: 1; }
  .customer-purchases .data-table td:last-child { margin-top: 8px; padding-top: 10px; border-top: 1px solid var(--border); }
}
</style>
