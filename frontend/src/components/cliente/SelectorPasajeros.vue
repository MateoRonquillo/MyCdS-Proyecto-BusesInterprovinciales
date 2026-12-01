<script setup>
import { computed, ref } from 'vue'
import { MAX_PASAJEROS, TIPOS_PASAJERO } from '../../services/reservas'

const tipos = defineModel({ type: Array, required: true })
const panel = ref(null)
const categorias = computed(() => TIPOS_PASAJERO.map(tipo => ({
  ...tipo,
  cantidad: tipos.value.filter(valor => valor === tipo.valor).length,
})))

function cerrar() {
  panel.value.open = false
  panel.value.querySelector('summary').focus()
}

function cambiarCantidad(tipo, delta) {
  const siguiente = [...tipos.value]
  const indice = siguiente.lastIndexOf(tipo)
  if (delta > 0 && siguiente.length < MAX_PASAJEROS) siguiente.push(tipo)
  else if (delta < 0 && siguiente.length > 1 && indice >= 0) siguiente.splice(indice, 1)
  else return
  tipos.value = siguiente
}
</script>

<template>
  <details ref="panel" class="selector-pasajeros" @keydown.esc.stop="cerrar">
    <summary>{{ tipos.length }} {{ tipos.length === 1 ? 'pasajero' : 'pasajeros' }}</summary>
    <div class="opciones-pasajeros">
      <div v-for="tipo in categorias" :key="tipo.valor" class="fila-pasajeros" role="group" :aria-label="tipo.etiqueta">
        <span>{{ tipo.etiqueta }}</span>
        <div class="contador">
          <button type="button" :aria-label="`Quitar un pasajero de la categoría ${tipo.etiqueta}`"
            :disabled="tipo.cantidad===0||tipos.length===1" @click="cambiarCantidad(tipo.valor, -1)">−</button>
          <output :aria-label="`Cantidad en la categoría ${tipo.etiqueta}`">{{ tipo.cantidad }}</output>
          <button type="button" :aria-label="`Agregar un pasajero de la categoría ${tipo.etiqueta}`"
            :disabled="tipos.length>=MAX_PASAJEROS" @click="cambiarCantidad(tipo.valor, 1)">+</button>
        </div>
      </div>
      <p v-if="tipos.length >= MAX_PASAJEROS" class="limite" role="status">Hasta {{ MAX_PASAJEROS }} asientos por reserva.</p>
      <button type="button" class="btn-secondary" @click="cerrar">Listo</button>
    </div>
  </details>
</template>

<style scoped>
.selector-pasajeros { position: relative; min-width: 0; }
summary { cursor: pointer; min-height: 46px; display: block; border: 1px solid var(--border); border-radius: 9px; padding: 12px; background: var(--surface-soft); color: var(--text); font-weight: 650; }
summary::after { content: '▾'; margin-inline-start: 8px; }
.opciones-pasajeros { position: absolute; z-index: 6; inset-inline-end: 0; inset-block-start: calc(100% + 8px); width: max(100%, 320px); max-width: calc(100vw - 36px); max-height: 60vh; overflow-y: auto; display: grid; padding: 14px; gap: 10px; border: 1px solid var(--border); border-radius: 12px; background: var(--surface); box-shadow: var(--shadow); }
.fila-pasajeros { display:flex; justify-content:space-between; align-items:center; gap:10px; padding-bottom:8px; border-bottom:1px solid var(--border); font-size:14px; font-weight:650; }
.contador { display:grid; grid-template-columns:40px 20px 40px; align-items:center; text-align:center; }
.contador button { min-height:40px; border:1px solid var(--border); border-radius:9px; background:var(--surface-soft); color:var(--brand); font-size:21px; }
.contador button:not(:disabled):hover { background:var(--brand-soft); }
.contador button:disabled { opacity:.45; cursor:default; }
.limite { color:var(--muted); font-size:12px; margin:0; }
@media (max-width: 540px) {
  .opciones-pasajeros { position: static; width: 100%; max-width: none; margin-top: 8px; }
}
</style>
