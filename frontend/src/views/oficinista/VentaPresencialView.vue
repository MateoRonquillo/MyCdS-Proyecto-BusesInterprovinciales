<script setup>
import { computed, ref, watch } from 'vue'
import PanelLayout from '../../components/panel/PanelLayout.vue'
import AppIcon from '../../components/ui/AppIcon.vue'
import SelectorDestino from '../../components/cliente/SelectorDestino.vue'
import MapaAsientos from '../../components/cliente/MapaAsientos.vue'
import { request, descargar } from '../../services/http'
import { TIPOS_PASAJERO } from '../../services/reservas'
import { consultarPasajeroRegistrado, nuevaClaveVenta } from '../../services/ventas'
import { validarCedula } from '../../utils/validaciones'
import { useDestinosStore } from '../../stores/destinos'
import { imagenCiudadUrl } from '../../services/api'
const destinos = useDestinosStore()
const imagenesFallidas = ref(new Set())
const ciudadDestino = computed(() => destinos.ciudades.find(c => c.valor === consulta.value.destino))
function imagenDestino(valor) { const c = destinos.ciudades.find(c => c.valor === valor); return c?.tiene_imagen && !imagenesFallidas.value.has(c.imagen_id) ? imagenCiudadUrl(c.imagen_id) : null }
const props = defineProps({ porAsignacion: Boolean })
const hoy=()=>new Date().toLocaleDateString('en-CA',{timeZone:'America/Guayaquil'})
const consulta=ref({origen:'',destino:'',fecha:hoy()}), viajes=ref([]), viaje=ref(null), mapa=ref(null), busquedaHecha=ref(false)
const pasajero=ref({nombre:'',cedula:'',correo:'',tipo:'GENERAL'}), asiento=ref(null), verificado=ref(false), tipoAsiento=ref(''), error=ref(''), ocupado=ref(false), resultado=ref(null), tarifa=ref(null), paso=ref(1)
const buscandoPasajero = ref(false)
const consultaPasajero = ref(null)
let clave=nuevaClaveVenta(), payloadPendiente=null, secuenciaTarifa=0
const seleccionado=computed(()=>!!viaje.value&&!!asiento.value)
watch(()=>pasajero.value.tipo,()=>{verificado.value=false;if(viaje.value)calcular()})
watch(tipoAsiento,()=>asiento.value=null)
async function calcular(){const n=++secuenciaTarifa;tarifa.value=null;try{const d=await request('/tarifas/calcular',{method:'POST',body:JSON.stringify({frecuencia_id:viaje.value.id,origen_orden:viaje.value.origen_orden,destino_orden:viaje.value.destino_orden,tipos_pasajero:[pasajero.value.tipo]})});if(n===secuenciaTarifa)tarifa.value=d}catch(e){if(n===secuenciaTarifa)error.value=e.message}}
async function ejecutar(fn){if(ocupado.value)return;ocupado.value=true;error.value='';try{await fn()}catch(e){error.value=e.message}finally{ocupado.value=false}}
async function buscar(){await ejecutar(async()=>{if(!consulta.value.origen||!consulta.value.destino||!consulta.value.fecha)throw new Error('Selecciona origen, destino y fecha.');if(props.porAsignacion)viajes.value=[]
 const params=new URLSearchParams(consulta.value)
 const asignadas=props.porAsignacion?await request(`/panel/mis-salidas?fecha=${params.get('fecha')}`):null
 if(asignadas?.length===0)throw new Error('No tienes una salida asignada para esa fecha.')
 const disponibles=(await request(`/viajes?${params}`)).items
 viajes.value=asignadas?disponibles.filter(v=>asignadas.includes(v.id)):disponibles;viaje.value=null;mapa.value=null;asiento.value=null;busquedaHecha.value=true;paso.value=1})}
async function elegir(v){await ejecutar(async()=>{mapa.value=await request(`/reservas/disponibilidad/${v.id}?fecha=${v.fecha}&origen_orden=${v.origen_orden}&destino_orden=${v.destino_orden}`);viaje.value=v;asiento.value=null;tipoAsiento.value='';paso.value=2;await calcular()})}
function continuar(){error.value='';if(!asiento.value){error.value='Selecciona un asiento disponible.';return}paso.value=3}
async function buscarPasajero() {
  if (!validarCedula(pasajero.value.cedula)) {
    consultaPasajero.value = { error: true, mensaje: 'Ingresa una cédula ecuatoriana válida.' }
    return
  }
  buscandoPasajero.value = true
  consultaPasajero.value = null
  try {
    const { nombre } = await consultarPasajeroRegistrado(pasajero.value.cedula)
    pasajero.value.nombre = nombre
    consultaPasajero.value = { nombre, mensaje: 'Pasajero encontrado. Revisa el nombre antes de continuar.' }
  } catch (e) {
    consultaPasajero.value = { error: true, mensaje: e.message }
  } finally {
    buscandoPasajero.value = false
  }
}
function cambiarCedula() {
  if (consultaPasajero.value?.nombre === pasajero.value.nombre) pasajero.value.nombre = ''
  consultaPasajero.value = null
  verificado.value = false
}
async function vender(){await ejecutar(async()=>{
 if(!payloadPendiente){
  if(!validarCedula(pasajero.value.cedula))throw new Error('Revisa la cédula ecuatoriana del pasajero.')
  if(pasajero.value.nombre.trim().length<3)throw new Error('Ingresa el nombre completo del pasajero.')
  if(pasajero.value.tipo!=='GENERAL'&&!verificado.value)throw new Error('Verifica la cédula y el respaldo del descuento.')
  if(!seleccionado.value||!tarifa.value)throw new Error('Selecciona un viaje y asiento y espera el cálculo de tarifa.')
  payloadPendiente={frecuencia_id:viaje.value.id,fecha_viaje:viaje.value.fecha,asiento:asiento.value,tipo_pasajero:pasajero.value.tipo,pasajero_nombre:pasajero.value.nombre.trim(),pasajero_cedula:pasajero.value.cedula,pasajero_correo:pasajero.value.correo||null,origen_orden:viaje.value.origen_orden,destino_orden:viaje.value.destino_orden,clave_operacion:clave,descuento_verificado:verificado.value}
 }
 try{resultado.value=await request('/ventas/presencial',{method:'POST',body:JSON.stringify(payloadPendiente)});payloadPendiente=null;paso.value=4}
 catch(e){if(e.status && e.status<500){payloadPendiente=null;if(e.status===409){mapa.value=await request(`/reservas/disponibilidad/${viaje.value.id}?fecha=${viaje.value.fecha}&origen_orden=${viaje.value.origen_orden}&destino_orden=${viaje.value.destino_orden}`);asiento.value=null;paso.value=2;clave=nuevaClaveVenta()}}throw e}
})}
function nuevaVenta(){resultado.value=null;viaje.value=null;mapa.value=null;asiento.value=null;pasajero.value={nombre:'',cedula:'',correo:'',tipo:'GENERAL'};consultaPasajero.value=null;verificado.value=false;error.value='';paso.value=1;clave=nuevaClaveVenta();payloadPendiente=null;busquedaHecha.value=false;viajes.value=[]}
</script>
<template><PanelLayout :titulo="porAsignacion ? 'Emitir boleto de mi ruta' : 'Venta presencial'" :descripcion="porAsignacion ? 'Busca el recorrido de tu salida asignada y registra el cobro para emitir el boleto.' : 'Elige el viaje, asigna un asiento y emite el boleto.'" etiqueta="Atención al pasajero">
<ol class="sale-steps" aria-label="Etapas de la venta"><li v-for="(nombre,i) in ['Viaje','Asiento','Pasajero y cobro','Boleto']" :key="nombre" :class="{actual:paso===i+1,completo:paso>i+1}" :aria-current="paso===i+1?'step':undefined"><span>{{ String(i+1).padStart(2,'0') }}</span>{{ nombre }}</li></ol>
<div v-if="error" class="alert error" role="alert">{{ error }}</div>
<div v-if="resultado" class="card sale-success"><span class="success-emblem"><AppIcon name="check" :size="32"/></span><p class="eyebrow-label">Venta completada</p><h2>El próximo viaje ya tiene su boleto.</h2><p class="muted">Reserva #{{ resultado.reserva_id }} · Asiento {{ resultado.asiento }} · USD {{ resultado.precio.toFixed(2) }}</p><p class="small muted">El cobro en efectivo y el boleto quedaron registrados correctamente.</p><p v-if="resultado.correo_estado==='PENDIENTE'" class="small muted" role="status">El boleto quedó en cola para enviarse al correo del pasajero.</p>
<p v-else-if="resultado.correo_estado==='ENVIADO'" class="small muted" role="status">El boleto se envió al correo del pasajero.</p>
<p v-else-if="resultado.correo_estado==='FALLIDO'" class="small muted" role="status">El envío por correo no se completó. Puedes descargar el boleto.</p>
<div class="success-actions"><button class="btn-primary" :disabled="ocupado" @click="ejecutar(()=>descargar(`/boletos/${resultado.reserva_id}/descarga`,`boleto-${resultado.reserva_id}.pdf`))">Descargar boleto PDF</button><button class="btn-secondary" :disabled="ocupado" @click="ejecutar(()=>descargar(`/boletos/${resultado.reserva_id}/qr`,`qr-${resultado.reserva_id}.png`))">Descargar QR</button><button class="btn-secondary" :disabled="ocupado" @click="nuevaVenta">Nueva venta</button></div></div>
<template v-else><section v-if="paso===1" class="card"><div class="card-heading"><div><h2>Encuentra la salida adecuada</h2><p>Busca una ciudad por su nombre y elige una conexión disponible.</p></div></div><form class="card-body counter-search" @submit.prevent="buscar"><SelectorDestino v-model="consulta.origen" etiqueta="Origen" compacto es-origen :disabled="ocupado"/><SelectorDestino v-model="consulta.destino" etiqueta="Destino" compacto :origen="consulta.origen" :disabled="ocupado"/><label class="form-field">Fecha de salida<input v-model="consulta.fecha" type="date" :min="hoy()" required :disabled="ocupado"></label><button class="btn-primary" :disabled="ocupado"><AppIcon name="search" :size="17"/>{{ ocupado?'Buscando…':'Buscar salidas' }}</button></form></section>
<section v-if="paso===1&&busquedaHecha" class="card" style="margin-top:22px"><div class="card-heading"><h2>Salidas disponibles</h2><span class="small muted">{{ viajes.length }} resultados</span></div><div v-if="!viajes.length" class="empty-state"><AppIcon name="route" :size="32"/><h3>No encontramos salidas</h3><p>Prueba otra fecha o una conexión distinta.</p></div><div v-else class="counter-trips"><article v-for="v in viajes" :key="v.id" class="counter-trip"><div class="trip-city"><img v-if="imagenDestino(consulta.destino)" :src="imagenDestino(consulta.destino)" :alt="v.destino" @error="imagenesFallidas.add(ciudadDestino?.imagen_id)"><AppIcon v-else name="route" :size="36"/><span>{{ v.destino }}</span></div><div class="trip-details"><p class="eyebrow-label">{{ v.cooperativa.nombre }} · {{ v.numero_disco }}</p><h3>{{ v.origen }} → {{ v.destino }}</h3><p class="numeric">{{ v.hora_salida }} — {{ v.hora_llegada }}</p><p class="muted small">{{ v.asientos_disponibles }} asientos disponibles · {{ v.fecha }}</p></div><div class="trip-purchase"><strong>USD {{ v.precio.toFixed(2) }}</strong><small class="muted">Tarifa general</small><button class="btn-primary" :disabled="ocupado||!v.asientos_disponibles" @click="elegir(v)">Elegir viaje</button></div></article></div></section>
<div v-if="viaje&&mapa&&paso>1" class="section-grid sale-layout"><section class="card"><div class="card-heading"><div><h2>{{ paso===2?'Elige un asiento':'Datos del pasajero' }}</h2><p>{{ viaje.origen }} → {{ viaje.destino }} · {{ viaje.fecha }} · {{ viaje.hora_salida }}</p></div><button class="btn-quiet" :disabled="ocupado||!!payloadPendiente" @click="paso=paso===2?1:2">Volver</button></div><div v-if="paso===2" class="card-body"><label class="form-field seat-filter">Tipo de asiento<select v-model="tipoAsiento"><option value="">Todos los asientos</option><option value="NORMAL">Normal</option><option value="VIP">VIP</option></select></label><MapaAsientos :vip="viaje.asientos_vip||[]" :tipo="tipoAsiento" :capacidad="mapa.capacidad_total" :ocupados="mapa.asientos_ocupados" :seleccionados="asiento?[asiento]:[]" @alternar="n=>asiento=asiento===n?null:n"/><div class="form-actions" style="margin-top:20px"><button class="btn-primary" :disabled="!asiento" @click="continuar">Continuar con el pasajero<AppIcon name="arrow" :size="17"/></button></div></div>
<form v-else class="card-body" @submit.prevent="vender"><fieldset :disabled="ocupado||buscandoPasajero||!!payloadPendiente" class="form-grid sale-fieldset"><label class="form-field">Cédula ecuatoriana<input v-model.trim="pasajero.cedula" required pattern="[0-9]{10}" maxlength="10" inputmode="numeric" @input="cambiarCedula"></label><div class="form-actions"><button type="button" class="btn-secondary" @click="buscarPasajero">{{ buscandoPasajero ? 'Buscando…' : 'Buscar pasajero registrado' }}</button></div><p v-if="consultaPasajero" class="full-width small" :role="consultaPasajero.error ? 'alert' : 'status'" :class="consultaPasajero.error ? 'alert error' : 'muted'">{{ consultaPasajero.mensaje }}</p><label class="form-field full-width">Nombre y apellido<input v-model.trim="pasajero.nombre" required minlength="3" maxlength="100" autocomplete="name"></label><label class="form-field full-width">Correo del pasajero (opcional)<input v-model.trim="pasajero.correo" type="email" maxlength="254" autocomplete="email" placeholder="pasajero@ejemplo.com"><small>El boleto se enviará a esta dirección.</small></label><label class="form-field">Tarifa del pasajero<select v-model="pasajero.tipo"><option v-for="t in TIPOS_PASAJERO" :key="t.valor" :value="t.valor">{{ t.etiqueta }}</option></select></label><label v-if="pasajero.tipo!=='GENERAL'" class="check-label full-width"><input v-model="verificado" type="checkbox" required>Verifiqué la cédula y los documentos que respaldan la tarifa preferencial.</label></fieldset><div v-if="payloadPendiente" class="alert info" role="status">No se recibió una confirmación. Reintenta para recuperar el resultado de esta misma venta.</div><p class="small muted" style="margin-top:24px">Confirma esta operación después de recibir el efectivo. El importe se calcula y verifica en el servidor.</p><button class="btn-primary" :disabled="ocupado||buscandoPasajero||!tarifa"><AppIcon name="ticket" :size="18"/>{{ ocupado?'Registrando venta…':payloadPendiente?'Reintentar la misma venta':'Confirmar cobro y emitir boleto' }}</button></form></section>
<aside class="card sale-summary"><div class="card-heading"><h2>Resumen de la venta</h2><AppIcon name="ticket"/></div><div class="card-body"><p class="receipt-tag">{{ viaje.cooperativa.nombre }}</p><h3 style="font-size:22px;font-weight:550;margin-bottom:25px">{{ viaje.origen }}<br><span class="muted">↓</span><br>{{ viaje.destino }}</h3><dl class="detail-list"><div><dt>Salida</dt><dd>{{ viaje.fecha }} · {{ viaje.hora_salida }}</dd></div><div><dt>Bus</dt><dd>{{ viaje.numero_disco }} · {{ viaje.placa }}</dd></div><div><dt>Asiento</dt><dd>{{ asiento||'Por seleccionar' }}{{ asiento&&viaje.asientos_vip?.includes(asiento)?' · VIP':'' }}</dd></div><div><dt>Medio de pago</dt><dd>Efectivo</dd></div><div v-if="tarifa?.descuento_total"><dt>Descuento</dt><dd>− USD {{ tarifa.descuento_total.toFixed(2) }}</dd></div><div class="total"><dt>Total a cobrar</dt><dd>{{ tarifa?`$${tarifa.total.toFixed(2)}`:'Calculando…' }}</dd></div></dl></div></aside></div></template>
</PanelLayout></template>
<style scoped>.counter-trips{padding:20px;display:grid;gap:16px}.counter-trip{display:flex;gap:22px;align-items:center;border:1px solid var(--border);border-radius:12px;padding:16px;flex-wrap:wrap}.trip-city{position:relative;width:140px;height:120px;background:var(--brand-soft);border-radius:9px;display:grid;place-items:center;overflow:hidden;color:var(--brand)}.trip-city img{width:100%;height:100%;object-fit:cover}.trip-city span{position:absolute;inset:auto 0 0;padding:6px 10px;background:#102b3ade;color:white;font-size:12px}.trip-details{flex:1;min-width:170px}.trip-details h3{font-size:18px;margin:8px 0}.trip-purchase{display:grid;gap:8px}.trip-purchase strong{font-size:20px}@media(max-width:620px){.trip-city{width:100%;height:130px}.trip-purchase{width:100%}}.sale-steps{list-style:none;padding:0;margin:0 0 28px;display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.sale-steps li{display:flex;gap:10px;align-items:center;border-bottom:2px solid var(--border);padding:12px 0;font-size:12px;color:var(--muted)}.sale-steps li span{font-size:10px;border:1px solid var(--border);border-radius:50%;width:26px;height:26px;display:grid;place-items:center;font-variant-numeric:tabular-nums}.sale-steps .actual{color:var(--brand);border-bottom-color:var(--brand);font-weight:650}.sale-steps .actual span,.sale-steps .completo span{background:var(--brand-soft);border-color:var(--brand-soft);color:var(--brand)}.counter-search{display:grid;grid-template-columns:1fr 1fr 160px auto;gap:18px;align-items:end}.sale-layout{grid-template-columns:minmax(0,1.6fr) minmax(280px,1fr)}.sale-summary{position:sticky;top:20px}.sale-fieldset{border:0;padding:0;margin:0;min-width:0}.seat-filter{max-width:240px;margin:0 auto 24px}.sale-success{padding:48px 25px;text-align:center}.sale-success h2{font-size:28px;font-weight:550}.success-emblem{width:65px;height:65px;border-radius:50%;display:grid;place-items:center;background:var(--success-bg);color:var(--success);margin:0 auto 25px}.success-actions{display:flex;gap:12px;flex-wrap:wrap;justify-content:center;margin-top:28px}@media(max-width:1200px){.counter-search{grid-template-columns:1fr 1fr}.sale-layout{grid-template-columns:1fr}.sale-summary{position:static}}@media(max-width:620px){.counter-search{grid-template-columns:1fr}.sale-steps{gap:6px}.sale-steps li{flex-direction:column;align-items:flex-start;gap:8px;font-size:10px}}</style>
