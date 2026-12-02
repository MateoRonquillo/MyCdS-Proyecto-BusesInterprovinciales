<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import PanelLayout from '../../components/panel/PanelLayout.vue'
import { descargar, request } from '../../services/http'
import { nuevaClaveVenta } from '../../services/ventas'

const salidas = ref([])
const salida = ref(null)
const origen = ref(0)
const destino = ref(0)
const completa = ref(false)
const cantidad = ref(1)
const pasajeros = ref([])
const boletos = ref([])
const pendiente = ref(null)
const cargando = ref(false)
const enviando = ref(false)
const error = ref('')
const estados = { PROGRAMADA: 'Programada', EN_CURSO: 'En curso', FINALIZADA: 'Finalizada' }
const finalizada = computed(() => salida.value?.estado === 'FINALIZADA')
const importe = computed(() => {
  if (!salida.value) return 0
  const puntos = salida.value.paradas
  const proporcion = completa.value ? 1 : puntos[destino.value].proporcion - puntos[origen.value].proporcion
  return Math.round(salida.value.precio * proporcion * 100) * cantidad.value / 100
})
watch(cantidad, n => {
  pasajeros.value = Array.from({length:n}, (_, i) => pasajeros.value[i] || {pasajero_nombre:'',pasajero_cedula:''})
}, {immediate:true})
watch(salida, item => {
  if (!item) return
  origen.value = item.origen_actual
  destino.value = item.paradas.length - 1
}, {flush:'sync'})
watch(origen, i => {
  if (destino.value <= i) destino.value = salida.value.paradas.length - 1
})

async function cargar() {
  if (pendiente.value) return
  cargando.value = true
  error.value = ''
  try {
    const anterior = salida.value
    salidas.value = await request('/ventas/en-ruta')
    salida.value = salidas.value.find(v=>v.frecuencia_id===anterior?.frecuencia_id&&v.fecha_viaje===anterior.fecha_viaje)
      || salidas.value[0] || null
  } catch(e) { error.value = e.message }
  finally { cargando.value = false }
}
onMounted(cargar)

async function vender() {
  if (!salida.value || enviando.value || (finalizada.value && !pendiente.value)) return
  error.value = ''
  enviando.value = true
  pendiente.value ||= {
    frecuencia_id:salida.value.frecuencia_id, fecha_viaje:salida.value.fecha_viaje,
    origen_orden:origen.value, destino_orden:destino.value, tarifa_completa:completa.value,
    clave_operacion:nuevaClaveVenta(), pasajeros:pasajeros.value.map(p=>({...p})),
  }
  try {
    const resultado = await request('/ventas/en-ruta', {method:'POST',body:JSON.stringify(pendiente.value)})
    boletos.value = resultado.boletos
    pendiente.value = null
    cantidad.value = 1
    pasajeros.value = [{pasajero_nombre:'',pasajero_cedula:''}]
  } catch(e) {
    error.value = e.message
    if (e.status && e.status < 500) pendiente.value = null
  } finally { enviando.value = false }
}
async function descargarBoleto(id) {
  try { await descargar(`/boletos/${id}/descarga`,`boleto-${id}.pdf`) }
  catch(e) { error.value = e.message }
}
</script>

<template>
  <PanelLayout titulo="Venta en ruta" descripcion="Emite boletos para tus salidas asignadas de hoy.">
    <template #acciones>
      <button type="button" class="btn-secondary" :disabled="cargando||!!pendiente" @click="cargar">Actualizar salidas</button>
    </template>
    <section class="card card-body">
      <p v-if="error" class="alert error" role="alert">{{ error }}</p>
      <p v-if="cargando" role="status">Consultando tus salidas de hoy…</p>
      <p v-else-if="!salida">No tienes salidas asignadas para hoy.</p>
      <form v-else @submit.prevent="vender">
        <p v-if="finalizada" role="status">Esta salida ya finalizó. Selecciona otra salida de hoy para vender.</p>
        <fieldset :disabled="!!pendiente||finalizada" class="form-grid campos-venta">
          <label class="form-field full-width">Salida de hoy
            <select v-model="salida">
              <option v-for="v in salidas" :key="`${v.frecuencia_id}:${v.fecha_viaje}`" :value="v">
                {{ v.paradas[0].ciudad }} → {{ v.paradas.at(-1).ciudad }} · {{ v.hora.slice(0,5) }} · Disco {{ v.disco }} · {{ estados[v.estado] }}
              </option>
            </select>
          </label>
          <label class="form-field">Sube en
            <select v-model="origen"><option v-for="(p,i) in salida.paradas.slice(0,-1)" :key="i" :value="i" :disabled="i<salida.origen_actual">{{ p.ciudad }}</option></select>
          </label>
          <label class="form-field">Baja en
            <select v-model="destino"><option v-for="(p,i) in salida.paradas" :key="i" :value="i" :disabled="i<=origen">{{ p.ciudad }}</option></select>
          </label>
          <label class="form-field">Cantidad de boletos
            <select v-model="cantidad"><option v-for="n in 10" :key="n" :value="n">{{ n }}</option></select>
          </label>
          <label class="form-field">Tarifa
            <select v-model="completa"><option :value="false">Proporcional al tramo</option><option :value="true">Completa de la ruta</option></select>
          </label>
          <template v-for="(p,i) in pasajeros" :key="i">
            <label class="form-field">Nombre del pasajero {{ i+1 }}<input v-model.trim="p.pasajero_nombre" required minlength="3" maxlength="100"></label>
            <label class="form-field">Cédula del pasajero {{ i+1 }}<input v-model.trim="p.pasajero_cedula" required inputmode="numeric" pattern="[0-9]{10}" maxlength="10"></label>
          </template>
        </fieldset>
        <div class="form-actions"><strong>USD {{ importe.toFixed(2) }}</strong>
          <button class="btn-primary" :disabled="enviando||(finalizada&&!pendiente)">{{ enviando?'Registrando…':pendiente?'Reintentar venta':'Confirmar cobro y abordaje' }}</button>
        </div>
      </form>
      <div v-if="boletos.length" class="alert success" role="status">
        <p>Venta confirmada y abordaje registrado. Puedes descargar los boletos para entregarlos a los pasajeros.</p>
        <button v-for="b in boletos" :key="b.reserva_id" type="button" class="btn-secondary" @click="descargarBoleto(b.reserva_id)">Boleto PDF · asiento {{ b.asiento }}</button>
      </div>
    </section>
  </PanelLayout>
</template>

<style scoped>
.campos-venta { border:0; padding:0; margin:0; min-width:0; }
</style>
