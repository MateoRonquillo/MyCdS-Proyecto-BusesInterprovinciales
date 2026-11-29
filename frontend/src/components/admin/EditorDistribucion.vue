<script setup>
import { computed, ref, watch } from 'vue'
import MapaAsientos from '../cliente/MapaAsientos.vue'

const props = defineProps({ modelValue:Object, capacidad:Number, vip:Array })
const emit = defineEmits(['update:modelValue'])
const piso = ref(1)
const tipo = ref('Normal')
const nuevoTipo = ref('')
const cantidad = ref(1)
const servicio = ref('Baño')
const zona = ref('Parte trasera')
const error = ref('')
const diseno = computed(() => props.modelValue || {
  pisos:1, tipos:[], servicios:[],
  asientos:Array.from({length:props.capacidad || 0},(_,i)=>({piso:1,tipo:props.vip?.includes(i+1)?'VIP':'Normal'})),
})
watch(() => diseno.value.pisos, total => { if(piso.value>total)piso.value=1 })
watch(() => diseno.value.tipos, tipos => { if(!['Normal','VIP',...tipos].includes(tipo.value))tipo.value='Normal' })
function actualizar(cambios) {
  error.value=''
  emit('update:modelValue', {...diseno.value,...cambios})
}
function cambiarPisos(total) {
  if(total===1 && (diseno.value.asientos.some(a=>a.piso===2) || diseno.value.servicios.some(s=>s.piso===2))){
    error.value='Quita los asientos y servicios del piso 2 antes de continuar.'
    return
  }
  actualizar({pisos:total})
}
function agregarTipo() {
  const nombre=nuevoTipo.value.trim()
  if(!nombre || ['Normal','VIP',...diseno.value.tipos].some(t=>t.toLowerCase()===nombre.toLowerCase())){
    error.value='Escribe un nombre nuevo para el tipo de asiento.'
    return
  }
  actualizar({tipos:[...diseno.value.tipos,nombre]})
  tipo.value=nombre
  nuevoTipo.value=''
}
function quitarUltimo() {
  const indice=diseno.value.asientos.map(a=>a.piso).lastIndexOf(piso.value)
  actualizar({asientos:diseno.value.asientos.filter((_,i)=>i!==indice)})
}
function agregarAsientos() {
  const total = cantidad.value
  if (!Number.isInteger(total) || total<1 || total>100-diseno.value.asientos.length) {
    error.value='Indica una cantidad válida sin superar los 100 asientos.'
    return
  }
  actualizar({asientos:[...diseno.value.asientos,...Array.from({length:total},()=>({piso:piso.value,tipo:tipo.value}))]})
  cantidad.value=1
}
function asignar(numero) {
  actualizar({asientos:diseno.value.asientos.map((a,i)=>i===numero-1?{...a,tipo:tipo.value}:a)})
}
</script>

<template>
  <section class="editor-distribucion card card-body" aria-label="Editor de distribución">
    <div class="controles">
      <div role="group" aria-label="Número de pisos" class="controles">
        <button v-for="n in 2" :key="n" type="button" class="btn-secondary" :aria-pressed="diseno.pisos===n" @click="cambiarPisos(n)">{{ n }} {{ n===1?'piso':'pisos' }}</button>
      </div>
      <label v-if="diseno.pisos===2" class="form-field">Piso a editar<select v-model.number="piso"><option :value="1">Piso 1</option><option :value="2">Piso 2</option></select></label>
    </div>
    <div class="controles">
      <label class="form-field">Tipo para asignar<select v-model="tipo"><option v-for="t in ['Normal','VIP',...diseno.tipos]" :key="t">{{ t }}</option></select></label>
      <label class="form-field">Nuevo tipo<input v-model="nuevoTipo" maxlength="30" placeholder="Ej. Accesible" @keydown.enter.prevent="diseno.tipos.length<12&&agregarTipo()"></label>
      <button type="button" class="btn-secondary" :disabled="diseno.tipos.length>=12" @click="agregarTipo">Crear tipo</button>
    </div>
    <div class="controles">
      <label class="form-field">Cantidad<input v-model.number="cantidad" type="number" min="1" :max="Math.max(1,100-diseno.asientos.length)" :disabled="diseno.asientos.length>=100" @keydown.enter.prevent="agregarAsientos"></label>
      <button type="button" class="btn-secondary" :disabled="diseno.asientos.length>=100" @click="agregarAsientos">Agregar {{ cantidad===1?'asiento':'asientos' }}</button>
      <button type="button" class="btn-quiet" :disabled="!diseno.asientos.some(a=>a.piso===piso)" @click="quitarUltimo">Quitar último del piso</button>
      <span class="muted">{{ diseno.asientos.length }} de 100 asientos</span>
    </div>
    <p class="small muted">Pulsa un asiento para asignarle el tipo seleccionado. Si quitas un asiento, se renumeran los siguientes.</p>
    <MapaAsientos :capacidad="diseno.asientos.length" :distribucion="diseno" :piso="piso" edicion @alternar="asignar"/>
    <div class="controles">
      <label class="form-field">Servicio<select v-model="servicio"><option>Baño</option><option>Escalera</option><option>Puerta</option></select></label>
      <label class="form-field">Ubicación<select v-model="zona"><option>Frente</option><option>Centro</option><option>Parte trasera</option></select></label>
      <button type="button" class="btn-secondary" :disabled="diseno.servicios.length>=12" @click="actualizar({servicios:[...diseno.servicios,{piso,tipo:servicio,zona}]})">Agregar servicio</button>
    </div>
    <div v-for="(s,i) in diseno.servicios" :key="i" class="controles">
      <span>{{ s.tipo }} · Piso {{ s.piso }} · {{ s.zona }}</span>
      <button type="button" class="btn-quiet" @click="actualizar({servicios:diseno.servicios.filter((_,j)=>j!==i)})">Quitar {{ s.tipo.toLowerCase() }}</button>
    </div>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
  </section>
</template>

<style scoped>
.editor-distribucion { display:grid; gap:14px; }
.controles { display:flex; flex-wrap:wrap; gap:8px; align-items:end; }
.controles button[aria-pressed="true"] { border-color:var(--brand); color:var(--brand); }
p { margin:0; }
</style>
