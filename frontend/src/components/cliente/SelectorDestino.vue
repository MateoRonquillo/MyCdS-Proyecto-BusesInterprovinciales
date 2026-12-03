<script setup>
import { computed, onMounted, ref, watch, useId } from 'vue'
import { useDestinosStore } from '../../stores/destinos'
import { normalizar } from '../../utils/texto'
const props=defineProps({modelValue:String,etiqueta:String,origen:String,esOrigen:Boolean,disabled:Boolean,compacto:Boolean,catalogo:Array,valorAnterior:String})
const emit=defineEmits(['update:modelValue']), store=useDestinosStore(), provincia=ref(''), id=useId()
const disponibles=computed(()=>{
  if (props.catalogo) {
    const anterior = props.valorAnterior
    if (!anterior || props.catalogo.some(c => c.valor === anterior)) return props.catalogo
    return [...props.catalogo, { valor: anterior, ciudad: anterior, provincia: 'Registro anterior' }]
  }
  return store.ciudades.filter(c=>props.esOrigen?store.conexiones.some(x=>x.origen===c.valor):props.origen?store.conexiones.some(x=>x.origen===props.origen&&x.destino===c.valor):store.conexiones.some(x=>x.destino===c.valor))
})
const requiereOrigen = computed(() => !props.catalogo && !props.esOrigen && !props.origen)
const provincias=computed(()=>[...new Map(disponibles.value.map(c=>[c.provincia_id,{id:c.provincia_id,nombre:c.provincia}])).values()])
const ciudades=computed(()=>disponibles.value.filter(c=>c.provincia_id===provincia.value))
const texto = ref(props.modelValue || '')
const campo = ref(null)
const abierto = ref(false)
const indice = ref(-1)
const coincidencias = computed(() => {
  const consulta = normalizar(texto.value)
  return disponibles.value.filter(c => [c.valor, c.ciudad, ...(c.alias || [])]
    .some(nombre => normalizar(nombre).includes(consulta))).slice(0, 8)
})
function ciudadExacta(texto) {
  const clave = normalizar(texto)
  return disponibles.value.find(c => normalizar(c.valor) === clave) ||
    disponibles.value.find(c => [c.ciudad, ...(c.alias || [])].some(nombre => normalizar(nombre) === clave))
}
function escribir(evento) {
  texto.value = evento.target.value
  abierto.value = true
  indice.value = -1
  emit('update:modelValue', ciudadExacta(texto.value)?.valor || '')
}
function elegir(ciudad) {
  texto.value = ciudad.valor
  emit('update:modelValue', ciudad.valor)
  abierto.value = false
  indice.value = -1
}
function mover(direccion) {
  abierto.value = true
  const total = coincidencias.value.length
  if (total) indice.value = indice.value < 0 && direccion < 0 ? total - 1 : (indice.value + direccion + total) % total
}
function confirmar(evento) {
  const ciudad = coincidencias.value[indice.value]
  if (abierto.value && ciudad) {
    evento.preventDefault()
    elegir(ciudad)
  }
}
function cancelarBusqueda(evento) {
  if (!abierto.value) return
  evento.preventDefault()
  evento.stopPropagation()
  abierto.value = false
  indice.value = -1
}
watch([texto, disponibles, campo], () => {
  campo.value?.setCustomValidity(texto.value && !ciudadExacta(texto.value) ? 'Elige una ciudad de las sugerencias.' : '')
})
watch(() => props.modelValue, valor => {
  if ((ciudadExacta(texto.value)?.valor || '') !== (valor || '')) texto.value = valor || ''
})
function sincronizar(){const c=disponibles.value.find(c=>c.valor===props.modelValue);if(c)provincia.value=c.provincia_id;else if(!provincias.value.some(p=>p.id===provincia.value))provincia.value=''}
watch([()=>props.modelValue,disponibles],sincronizar,{immediate:true})
watch(()=>props.origen,()=>{
  if (props.compacto && !ciudadExacta(texto.value)) texto.value = ''
  if(props.modelValue&&!disponibles.value.some(c=>c.valor===props.modelValue))emit('update:modelValue','')
})
function cambiarProvincia(){emit('update:modelValue','')}
onMounted(()=>{ if (!props.catalogo) store.cargar() })
</script>
<template>
  <div v-if="compacto" class="selector-compacto">
    <label :for="id">{{ etiqueta }}</label>
    <input :id="id" ref="campo" :value="texto" autocomplete="off" role="combobox" aria-autocomplete="list"
      :aria-controls="`${id}-ciudades`" :aria-expanded="abierto && coincidencias.length > 0"
      :aria-activedescendant="abierto && coincidencias[indice] ? `${id}-ciudad-${indice}` : undefined"
      :placeholder="!catalogo && store.cargando ? 'Cargando…' : requiereOrigen ? 'Elige el origen' : 'Escribe una ciudad'"
      :disabled="disabled || (!catalogo && store.cargando) || requiereOrigen || !disponibles.length"
      required @input="escribir" @focus="abierto=true" @blur="abierto=false;indice=-1"
      @keydown.down.prevent="mover(1)" @keydown.up.prevent="mover(-1)" @keydown.enter="confirmar"
      @keydown.esc="cancelarBusqueda">
    <ul v-show="abierto && coincidencias.length" :id="`${id}-ciudades`" class="ciudades" role="listbox" :aria-label="`Ciudades de ${etiqueta.toLowerCase()}`">
      <li v-for="(c, i) in coincidencias" :id="`${id}-ciudad-${i}`" :key="c.valor" role="option"
        :aria-selected="indice === i" @mousedown.prevent @click="elegir(c)">
        <strong>{{ c.ciudad }}</strong><small>{{ c.provincia }}</small>
      </li>
    </ul>
    <small v-if="abierto && texto && !coincidencias.length" class="sin-ciudades" role="status">No hay ciudades que coincidan.</small>
    <p v-if="!catalogo && esOrigen && store.error" class="form-error" role="alert">
      No se pudieron cargar las ciudades. <button type="button" class="btn-quiet" @click="store.cargar">Reintentar</button>
    </p>
    <small v-else-if="!catalogo && esOrigen && store.cargado && !disponibles.length">No hay rutas en el catálogo.</small>
  </div>
  <fieldset v-else class="destination-select"><legend>{{ etiqueta }}</legend><div class="destination-fields"><label :for="`${id}-provincia`">Provincia<select :id="`${id}-provincia`" v-model="provincia" :disabled="disabled||store.cargando||!provincias.length" required @change="cambiarProvincia"><option value="" disabled>{{ store.cargando?'Cargando…':'Selecciona provincia' }}</option><option v-for="p in provincias" :key="p.id" :value="p.id">{{ p.nombre }}</option></select></label><label :for="`${id}-ciudad`">Ciudad<select :id="`${id}-ciudad`" :value="modelValue||''" :disabled="disabled||!provincia" required @change="emit('update:modelValue',$event.target.value)"><option value="" disabled>Selecciona ciudad</option><option v-for="c in ciudades" :key="c.valor" :value="c.valor">{{ c.ciudad }}</option></select></label></div><p v-if="store.error" class="form-error" role="alert">No se pudieron cargar los destinos. <button type="button" class="btn-quiet" @click="store.cargar">Reintentar</button></p><small v-else-if="store.cargado&&!disponibles.length">{{ origen?'No hay conexiones configuradas desde esta ciudad.':'No hay destinos disponibles en el catálogo.' }}</small></fieldset>
</template>
<style scoped>
.selector-compacto { position: relative; display: grid; gap: 8px; min-width: 0; }
.selector-compacto label { font-size: 13px; font-weight: 650; color: var(--text); }
.selector-compacto input { width: 100%; height: 46px; padding-inline: 12px; border: 1px solid var(--border); border-radius: 9px; background: var(--surface-soft); color: var(--text); font-size: 14px; }
.ciudades, .sin-ciudades { position: absolute; z-index: 40; top: calc(100% + 8px); left: 0; min-width: 240px; margin: 0; padding: 6px; list-style: none; background: #fff; border: 1px solid #e3eef6; border-radius: 14px; box-shadow: 0 16px 40px #0c4a7a24; }
.ciudades li { display: grid; gap: 2px; padding: 10px 12px; border-radius: 10px; cursor: pointer; font-size: 14px; }
.ciudades li:hover, .ciudades li[aria-selected="true"] { background: #e8f3ff; }
.ciudades strong { color: #173044; }
.ciudades small, .sin-ciudades { color: #6b7c8a; font-size: 12px; }
.sin-ciudades { padding: 10px 12px; }
</style>
<style scoped>.destination-select{border:0;padding:0;margin:0;min-width:0}.destination-select legend{font-size:11px;font-weight:700;margin-bottom:8px;color:var(--text)}.destination-fields{display:grid;grid-template-columns:1fr 1fr;gap:8px}.destination-fields label{display:grid;gap:5px;min-width:0;font-size:10px;color:var(--muted)}select{width:100%;height:44px;border:1px solid var(--border);border-radius:6px;padding:0 9px;background:var(--surface-soft);color:var(--text);font-size:11px;text-overflow:ellipsis}.destination-select small{font-size:10px;color:var(--muted)}</style>
