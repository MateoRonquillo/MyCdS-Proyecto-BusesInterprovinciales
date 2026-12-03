<script setup>
import { computed } from 'vue'
import { useViajesStore, FRANJAS } from '../../stores/viajes'

const store = useViajesStore()
const habilitado = computed(() => store.estado === 'listo' && store.resultados.length > 0)
const marcasBus = computed(() => ['chasis', 'carroceria'].map(campo => {
  const marcas = new Map()
  for (const viaje of store.resultados) {
    const marca = viaje[campo]?.trim()
    if (marca) marcas.set(marca.toLowerCase(), marca)
  }
  return [...marcas].sort(([, a], [, b]) => a.localeCompare(b, 'es'))
}))

const precioActual = computed({
  get: () => store.filtros.precioMax ?? store.precioMaximo,
  set: (valor) => { store.filtros.precioMax = Number(valor) },
})
</script>

<template>
  <section class="filtros-card" aria-labelledby="filtros-titulo">
    <div class="filtros-head">
      <h2 id="filtros-titulo">Filtrar resultados</h2>
      <button v-if="store.filtrosActivos" class="filtros-limpiar" type="button" @click="store.limpiarFiltros()">
        Limpiar ({{ store.filtrosActivos }})
      </button>
    </div>

    <p v-if="!habilitado" class="filtros-ayuda">Realiza una búsqueda para poder filtrar por cooperativa, horario y precio.</p>

    <fieldset class="filtros-grupo" :disabled="!habilitado">
      <label class="filtros-campo">
        Cooperativa
        <select v-model="store.filtros.cooperativa">
          <option value="">Todas</option>
          <option v-for="c in store.cooperativas" :key="c.id" :value="c.id">{{ c.nombre }}</option>
        </select>
      </label>

      <label class="filtros-campo">Tipo de asiento<select v-model="store.filtros.tipoAsiento"><option value="">Todos</option><option value="VIP">VIP</option><option value="NORMAL">Normal</option></select></label>
      <label class="filtros-campo">Tipo de viaje<select v-model="store.filtros.tipoViaje"><option value="">Todos</option><option value="DIRECTO">Directo</option><option value="CON_PARADAS">Con paradas</option></select></label>
      <details class="filtros-bus" :open="!!(store.filtros.chasis || store.filtros.carroceria) || undefined">
        <summary>Características del bus</summary>
        <label v-for="(campo,i) in ['chasis','carroceria']" :key="campo" class="filtros-campo">
          {{ i === 0 ? 'Marca del chasis' : 'Marca de la carrocería' }}
          <select v-model="store.filtros[campo]" :disabled="!marcasBus[i].length">
            <option value="">{{ marcasBus[i].length ? 'Todas las marcas' : 'Sin marcas registradas' }}</option>
            <option v-for="[valor,marca] in marcasBus[i]" :key="valor" :value="valor">{{ marca }}</option>
          </select>
        </label>
      </details>
      <div class="filtros-campo" role="group" aria-labelledby="franja-etiqueta">
        <span id="franja-etiqueta">Horario de salida</span>
        <div class="franjas">
          <label v-for="f in FRANJAS" :key="f.valor" class="franja" :class="{ activa: store.filtros.franjas.includes(f.valor) }">
            <input v-model="store.filtros.franjas" type="checkbox" :value="f.valor" />
            <strong>{{ f.etiqueta }}</strong>
            <small>{{ f.rango }}</small>
          </label>
        </div>
      </div>

      <label class="filtros-campo">
        <span class="precio-linea">Precio máximo por persona <output>${{ Number(precioActual).toFixed(2) }}</output></span>
        <input
          v-model="precioActual"
          type="range"
          :min="store.precioMinimo"
          :max="store.precioMaximo"
          step="0.01"
          :disabled="store.precioMinimo===store.precioMaximo"
        />
      </label>

      <label class="filtros-check">
        <input v-if="store.consulta?.cantidad_asientos" type="checkbox" checked disabled />
        <input v-else v-model="store.filtros.soloDisponibles" type="checkbox" />
        {{ store.consulta?.cantidad_asientos ? 'Cupo suficiente para el grupo' : 'Ocultar viajes sin asientos' }}
      </label>
    </fieldset>
  </section>
</template>

<style scoped>
.filtros-card { background: #fff; border: 1px solid #e3eef6; border-radius: 18px; padding: 16px 16px 18px; box-shadow: 0 10px 28px #0c4a7a10; }
.filtros-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 14px; }
.filtros-head h2 { font-size: 12px; margin: 0; color: #5d7386; letter-spacing: .06em; text-transform: uppercase; }
.filtros-limpiar { background: #e8f3ff; border: 0; color: #1d4f91; font-size: 12px; font-weight: 700; text-decoration: none; padding: 6px 10px; border-radius: 999px; }
.filtros-ayuda { font-size: 12px; color: #5d7386; background: #f4f9ff; padding: 10px 12px; border-radius: 12px; margin: 0 0 14px; }
.filtros-grupo { border: 0; margin: 0; padding: 0; display: grid; gap: 14px; min-width: 0; }
.filtros-grupo:disabled { opacity: .5; }
.filtros-campo { display: flex; flex-direction: column; gap: 6px; font-size: 12px; font-weight: 700; color: #5d7386; }
.filtros-bus { border: 1px solid #e3eef6; border-radius: 14px; padding: 10px 12px; background: #f8fbfe; }
.filtros-bus summary { cursor: pointer; font-size: 13px; font-weight: 700; color: #173044; }
.filtros-bus label { margin-top: 12px; }
.filtros-campo select { width: 100%; height: 42px; border: 1px solid #d7e6f2; border-radius: 12px; padding: 0 12px; background: #f7fbfe; color: #173044; font-size: 13px; font-weight: 650; }
.filtros-campo select:focus { outline: none; border-color: #2f7cf6; box-shadow: 0 0 0 3px #2f7cf626; }
.franjas { display: grid; grid-template-columns: 1fr; gap: 8px; }
.franja { position: relative; display: flex; flex-direction: row; justify-content: space-between; align-items: center; border: 1px solid #e3eef6; border-radius: 12px; padding: 10px 12px; background: #f7fbfe; cursor: pointer; font-weight: 500; transition: border-color .16s ease, background .16s ease, transform .16s ease; }
.franja:hover { border-color: #b9d4ee; transform: translateY(-1px); }
.franja input { position: absolute; opacity: 0; inset: 0; cursor: pointer; }
.franja strong { font-size: 13px; color: #173044; }
.franja small { font-size: 12px; color: #6b7c8a; }
.franja.activa { background: #e8f3ff; border-color: #2f7cf6; }
.franja.activa strong { color: #1d4f91; }
.franja:focus-within { outline: 2px solid #2f7cf6; outline-offset: 2px; }
.precio-linea { display: flex; justify-content: space-between; }
.precio-linea output { color: #2f7cf6; font-weight: 750; }
.filtros-campo input[type='range'] { accent-color: #2f7cf6; width: 100%; }
.filtros-check { display: flex; align-items: center; gap: 9px; padding: 10px 12px; border-radius: 12px; background: #f7fbfe; border: 1px solid #e3eef6; font-size: 12px; font-weight: 700; color: #173044; }
.filtros-check input { width: 16px; height: 16px; accent-color: #2f7cf6; }
@media (prefers-reduced-motion: reduce) { .franja:hover { transform: none; } }
</style>
