<script setup>
import { computed, ref, useId, watch } from 'vue'
import MapaAsientos from '../cliente/MapaAsientos.vue'
import AppIcon from '../ui/AppIcon.vue'

const props = defineProps({ modelValue:Object, capacidad:Number, vip:Array })
const emit = defineEmits(['update:modelValue'])
const piso = ref(1)
const tipo = ref('Normal')
const nuevoTipo = ref('')
const cantidad = ref(1)
const servicio = ref('Baño')
const zona = ref('Parte trasera')
const error = ref('')
const ayudaId = useId()
const aviso = ref('')
const serviciosDisponibles = [
  {nombre:'Baño',icono:'bathroom'},
  {nombre:'Escalera',icono:'stairs'},
  {nombre:'Puerta',icono:'door'},
]
const iconoServicio = nombre => serviciosDisponibles.find(s=>s.nombre===nombre)?.icono
const diseno = computed(() => props.modelValue || {
  pisos:1, tipos:[], servicios:[],
  asientos:Array.from({length:props.capacidad || 0},(_,i)=>({piso:1,tipo:props.vip?.includes(i+1)?'VIP':'Normal'})),
})
watch(() => diseno.value.pisos, total => { if(piso.value>total)piso.value=1 })
watch(() => diseno.value.tipos, tipos => { if(!['Normal','VIP',...tipos].includes(tipo.value))tipo.value='Normal' })
function actualizar(cambios) {
  error.value=''
  const siguiente = {...diseno.value,...cambios}
  emit('update:modelValue', siguiente)
  aviso.value=`Diseño actualizado: ${siguiente.asientos.length} ${siguiente.asientos.length===1?'asiento':'asientos'} en ${siguiente.pisos} ${siguiente.pisos===1?'piso':'pisos'}.`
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
  if(!nombre || nombre.length>30 || diseno.value.tipos.length>=12 || ['Normal','VIP',...diseno.value.tipos].some(t=>t.toLowerCase()===nombre.toLowerCase())){
    error.value='Usa un nombre nuevo de hasta 30 caracteres. Puedes crear hasta 12 tipos.'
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
  <section class="editor-distribucion card card-body" aria-label="Editor de distribución" :aria-describedby="ayudaId">
    <p :id="ayudaId" class="small muted">1. Elige el piso. 2. Agrega asientos. 3. Selecciona un tipo y pulsa el asiento para aplicarlo. Puedes usar Tab y Enter o la barra espaciadora. Guarda la plantilla al terminar.</p>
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
    <p class="small muted">Tipo seleccionado: <strong>{{ tipo }}</strong>. Si quitas un asiento, se renumeran los siguientes.</p>
    <div class="distribucion-trabajo">
    <MapaAsientos :capacidad="diseno.asientos.length" :distribucion="diseno" :piso="piso" edicion @alternar="asignar"/>
    <section class="servicios-editor" aria-label="Servicios a bordo">
      <div class="servicios-titulo"><AppIcon name="bus" :size="22"/><h3>Servicios a bordo</h3><span>Piso {{ piso }}</span></div>
      <p class="small muted">Elige un servicio y ubícalo en el esquema del piso seleccionado.</p>
      <div class="servicio-opciones" role="group" aria-label="Servicio">
        <button v-for="opcion in serviciosDisponibles" :key="opcion.nombre" type="button" class="servicio-opcion" :aria-pressed="servicio===opcion.nombre" @click="servicio=opcion.nombre">
          <AppIcon :name="opcion.icono" :size="28"/><span>{{ opcion.nombre }}</span>
        </button>
      </div>
      <div class="ubicacion-bus" role="group" aria-label="Ubicación del servicio">
        <span class="cabina"><AppIcon name="bus" :size="18"/>Sentido de marcha</span>
        <button v-for="lugar in ['Frente','Centro','Parte trasera']" :key="lugar" type="button" :aria-pressed="zona===lugar" @click="zona=lugar"><span class="zona-marca" aria-hidden="true"></span>{{ lugar }}</button>
      </div>
      <p class="small resumen-servicio"><AppIcon :name="iconoServicio(servicio)" :size="18"/>{{ servicio }} · Piso {{ piso }} · {{ zona }}</p>
      <button type="button" class="btn-secondary agregar-servicio" :disabled="diseno.servicios.length>=12" @click="actualizar({servicios:[...diseno.servicios,{piso,tipo:servicio,zona}]})">Agregar servicio</button>
      <p v-if="!diseno.servicios.length" class="small muted">Aún no hay servicios. Al agregarlos aparecerán en el mapa.</p>
      <ul v-else class="servicios-lista" aria-label="Servicios agregados">
        <li v-for="(s,i) in diseno.servicios" :key="i">
          <AppIcon :name="iconoServicio(s.tipo)" :size="20"/>
          <span><strong>{{ s.tipo }}</strong><small>Piso {{ s.piso }} · {{ s.zona }}</small></span>
          <button type="button" class="btn-quiet" :aria-label="`Quitar ${s.tipo.toLowerCase()} del piso ${s.piso}, ${s.zona.toLowerCase()}`" @click="actualizar({servicios:diseno.servicios.filter((_,j)=>j!==i)})">Quitar</button>
        </li>
      </ul>
    </section>
    </div>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <p class="small muted" role="status" aria-live="polite">{{ aviso }}</p>
  </section>
</template>

<style scoped>
.editor-distribucion { display:grid; gap:14px; }
.controles { display:flex; flex-wrap:wrap; gap:8px; align-items:end; }
.controles button[aria-pressed="true"] { border-color:var(--brand); color:var(--brand); }
.controles button:focus-visible { outline:2px solid var(--brand); outline-offset:2px; }
p { margin:0; }
.distribucion-trabajo { display:grid; grid-template-columns:minmax(220px,1fr) minmax(260px,1fr); gap:20px; align-items:start; }
.servicios-editor { display:grid; gap:14px; min-width:0; padding:16px; border:1px solid var(--border); border-radius:12px; background:var(--surface-soft); position:sticky; top:12px; }
.servicios-titulo { display:flex; align-items:center; gap:8px; }
.servicios-titulo h3 { margin:0; font-size:15px; }
.servicios-titulo>span { margin-left:auto; color:var(--muted); font-size:12px; }
.servicio-opciones { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; }
.servicio-opcion { display:grid; justify-items:center; gap:8px; padding:12px 4px; min-height:76px; }
.servicio-opcion,.ubicacion-bus button { border:1px solid var(--border); border-radius:8px; color:var(--text); background:var(--surface); cursor:pointer; font:inherit; font-size:12px; }
.servicios-editor button[aria-pressed=true] { border-color:var(--brand); background:var(--brand-soft); color:var(--brand); box-shadow:inset 0 0 0 1px var(--brand); }
.ubicacion-bus { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:4px; padding:10px; border:1px solid var(--border); border-radius:20px 8px 8px 20px; }
.cabina { display:flex; gap:6px; align-items:center; grid-column:1/-1; color:var(--muted); font-size:11px; margin-bottom:6px; }
.ubicacion-bus button { display:grid; justify-items:center; gap:6px; padding:9px 3px; min-height:58px; }
.zona-marca { width:18px; height:7px; border:1px solid currentColor; border-radius:2px; }
[aria-pressed=true]>.zona-marca { background:currentColor; }
.resumen-servicio { display:flex; align-items:center; gap:6px; }
.agregar-servicio { width:100%; }
.servicios-lista { display:grid; gap:8px; list-style:none; margin:0; padding:0; }
.servicios-lista li { display:flex; align-items:center; gap:8px; padding-top:8px; border-top:1px solid var(--border); }
.servicios-lista small { display:block; color:var(--muted); margin-top:3px; }
.servicios-lista button { margin-left:auto; min-height:44px; }
.servicios-editor button:focus-visible { outline:2px solid var(--brand); outline-offset:3px; }
@media(max-width:680px) { .distribucion-trabajo { grid-template-columns:1fr; } .servicios-editor { position:static; order:-1; } }
</style>
