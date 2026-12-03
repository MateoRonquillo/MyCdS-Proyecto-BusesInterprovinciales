<script setup>
import { computed, ref, watch } from 'vue'
import AppIcon from '../ui/AppIcon.vue'

const props = defineProps({
  capacidad: { type: Number, required: true },
  ocupados: { type: Array, default: () => [] },
  seleccionados: { type: Array, default: () => [] },
  vip: { type: Array, default: () => [] },
  tipo: { type: String, default: '' },
  distribucion: { type: Object, default: null },
  piso: { type: Number, default: null },
  edicion: Boolean,
})
const emit = defineEmits(['alternar'])

const pisoElegido = ref(1)
const pisos = computed(() => props.distribucion?.pisos || 1)
const pisoActivo = computed(() => props.piso ?? pisoElegido.value)
watch(pisos, total => { if (pisoElegido.value > total) pisoElegido.value = 1 })
const asientos = computed(() => Array.from({length:props.capacidad}, (_, i) => ({
  numero:i+1,
  piso:props.distribucion?.asientos?.[i]?.piso || 1,
  tipo:props.distribucion?.asientos?.[i]?.tipo || (props.vip.includes(i+1)?'VIP':'Normal'),
})))
const delPiso = computed(() => asientos.value.filter(a => a.piso === pisoActivo.value))
const filas = computed(() => Array.from({length:Math.ceil(delPiso.value.length/4)}, (_, i) => {
  const fila=delPiso.value.slice(i*4,i*4+4)
  return [fila[0],fila[1],null,fila[2],fila[3]]
}))
const servicios = computed(() => (props.distribucion?.servicios || []).filter(s => s.piso === pisoActivo.value))
const serviciosEn = zona => servicios.value.filter(s => s.zona === zona)
const iconosServicio = {Baño:'bathroom',Escalera:'stairs',Puerta:'door'}
const estado = (n) => (props.ocupados.includes(n) ? 'ocupado' : props.seleccionados.includes(n) ? 'elegido' : 'libre')
const bloqueado = asiento => !props.edicion && (props.ocupados.includes(asiento.numero) ||
  (!!props.tipo && asiento.tipo !== ({NORMAL:'Normal',VIP:'VIP'}[props.tipo] || props.tipo)))
const etiqueta = asiento => props.edicion
  ? `Asiento ${asiento.numero}, ${asiento.tipo}, piso ${asiento.piso}, asignar tipo seleccionado`
  : `Asiento ${asiento.numero}, ${asiento.tipo==='Normal'?'normal':asiento.tipo}, ${estado(asiento.numero)}${pisos.value>1?`, piso ${asiento.piso}`:''}`
</script>

<template>
  <div class="bus" role="group" aria-label="Mapa de asientos">
    <div v-if="pisos>1&&piso===null" class="pisos" role="group" aria-label="Piso del bus">
      <button v-for="n in pisos" :key="n" type="button" class="btn-secondary" :aria-pressed="pisoElegido===n" @click="pisoElegido=n">Piso {{ n }}</button>
    </div>
    <div class="frente"><span>Conductor</span></div>
    <p class="piso-label">Piso {{ pisoActivo }}</p>
    <div v-if="serviciosEn('Frente').length" class="servicios" aria-label="Servicios: Frente"><span v-for="(s,i) in serviciosEn('Frente')" :key="i"><AppIcon :name="iconosServicio[s.tipo]" :size="18"/>{{ s.tipo }} · {{ s.zona }}</span></div>
    <template v-for="(fila, i) in filas" :key="i">
    <div class="fila">
      <template v-for="(asiento, j) in fila" :key="j">
        <span v-if="j === 2" class="pasillo" aria-hidden="true"></span>
        <button v-else-if="asiento" type="button" class="asiento" :class="[edicion?'libre':estado(asiento.numero), { vip: asiento.tipo==='VIP' }]" :disabled="bloqueado(asiento)"
          :aria-label="etiqueta(asiento)" :aria-pressed="edicion?undefined:estado(asiento.numero)==='elegido'" @click="emit('alternar', asiento.numero)">{{ asiento.numero }}{{ asiento.tipo==='VIP'?'★':'' }}<span v-if="edicion&&asiento.tipo!=='Normal'" class="tipo-asiento">{{ asiento.tipo }}</span></button>
        <span v-else class="vacio"></span>
      </template>
    </div>
    <div v-if="i===Math.ceil(filas.length/2)-1&&serviciosEn('Centro').length" class="servicios" aria-label="Servicios: Centro"><span v-for="(s,j) in serviciosEn('Centro')" :key="j"><AppIcon :name="iconosServicio[s.tipo]" :size="18"/>{{ s.tipo }} · {{ s.zona }}</span></div>
    </template>
    <p v-if="!delPiso.length" class="muted">Este piso todavía no tiene asientos.</p>
    <div v-if="!filas.length&&serviciosEn('Centro').length" class="servicios" aria-label="Servicios: Centro"><span v-for="(s,i) in serviciosEn('Centro')" :key="i"><AppIcon :name="iconosServicio[s.tipo]" :size="18"/>{{ s.tipo }} · {{ s.zona }}</span></div>
    <div v-if="serviciosEn('Parte trasera').length" class="servicios" aria-label="Servicios: Parte trasera"><span v-for="(s,i) in serviciosEn('Parte trasera')" :key="i"><AppIcon :name="iconosServicio[s.tipo]" :size="18"/>{{ s.tipo }} · {{ s.zona }}</span></div>
    <div v-if="!edicion" class="leyenda">
      <span>★ VIP</span><span><i class="libre"></i>Libre</span><span><i class="elegido"></i>Tu selección</span><span><i class="ocupado"></i>Ocupado</span>
    </div>
  </div>
</template>

<style scoped>
.bus { width: fit-content; max-width: 100%; margin: 0 auto; padding: 14px 12px 18px; background: var(--surface-soft); border: 1px solid var(--border); border-radius: 28px 28px 14px 14px; }
.frente { text-align: right; margin-bottom: 10px; font-size: 11px; color: var(--muted); }
.fila { display: grid; grid-template-columns: repeat(2, minmax(30px, 40px)) 18px repeat(2, minmax(30px, 40px)); gap: 6px; margin-bottom: 8px; }
.asiento { height: 42px; border-radius: 8px 8px 4px 4px; border: 1.5px solid var(--brand); background: var(--surface); color: var(--brand); font-size: 12px; font-weight: 700; cursor: pointer; }
.asiento:hover:not(:disabled) { background: var(--brand-soft); }
.asiento:focus-visible { outline:3px solid var(--brand); outline-offset:3px; }
.asiento:has(.tipo-asiento) { height:auto; min-height:50px; padding:4px; }
.tipo-asiento { display:block; font-size:10px; overflow-wrap:anywhere; }
.pisos { display:flex; gap:8px; margin-bottom:12px; }
.pisos [aria-pressed=true] { border-color:var(--brand); color:var(--brand); }
.piso-label { margin:4px 0 12px; text-align:center; font-size:12px; }
.servicios { display:flex; flex-wrap:wrap; gap:6px; margin:8px 0; font-size:12px; }
.servicios span { display:inline-flex; align-items:center; gap:6px; padding:8px; background:var(--brand-soft); border:1px dashed var(--border); border-radius:6px; }
.servicios svg { flex-shrink:0; }
.asiento.vip { border-color: var(--warning); }
.asiento:disabled:not(.ocupado) { opacity: .3; cursor: not-allowed; }
.asiento.elegido { background: var(--brand); color: var(--surface); }
.asiento.ocupado { background: var(--border); border-color: var(--border); color: var(--muted); cursor: not-allowed; }
.leyenda { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin-top: 12px; font-size: 11px; color: var(--muted); }
.leyenda i { display: inline-block; width: 12px; height: 12px; margin-right: 5px; border-radius: 3px; border: 1.5px solid var(--brand); vertical-align: -2px; }
.leyenda i.elegido { background: var(--brand); }
.leyenda i.ocupado { background: var(--border); border-color: var(--border); }
</style>
