<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import FiltrosViajes from '../../components/cliente/FiltrosViajes.vue'
import ListaViajes from '../../components/cliente/ListaViajes.vue'
import { useViajesStore } from '../../stores/viajes'
import { useDestinosStore } from '../../stores/destinos'
import SelectorDestino from '../../components/cliente/SelectorDestino.vue'
import SelectorPasajeros from '../../components/cliente/SelectorPasajeros.vue'
import { MAX_PASAJEROS, TIPOS_PASAJERO } from '../../services/reservas'
import { normalizar } from '../../utils/texto'

const route = useRoute()
const router = useRouter()
const store = useViajesStore()
const destinos = useDestinosStore()
const cantidad = Number(route.query.asientos)
const totalInicial = Number.isInteger(cantidad) && cantidad >= 1 && cantidad <= MAX_PASAJEROS ? cantidad : 1
const tiposIniciales = router.options.history.state?.tiposPasajero
const tiposPasajero = ref(Array.from({ length: totalInicial }, (_, i) =>
  TIPOS_PASAJERO.some(t => t.valor === tiposIniciales?.[i]) ? tiposIniciales[i] : 'GENERAL'))

const busqueda = reactive({
  origen: String(route.query.origen || ''),
  destino: String(route.query.destino || ''),
  fecha: String(route.query.fecha || ''),
})
const fechaMin = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Guayaquil' })
const errorForm = ref('')
const mostrarFiltros = ref(false)
const pasajerosPendientes = computed(() => {
  const aplicados = store.consulta?.tiposPasajero
  return store.estado === 'listo' && aplicados &&
    (aplicados.length !== tiposPasajero.value.length || aplicados.some((tipo, i) => tipo !== tiposPasajero.value[i]))
})
const permiteIntercambio = computed(() => destinos.conexiones.some(r =>
  r.origen === busqueda.destino && r.destino === busqueda.origen))

function validar() {
  if (!busqueda.origen || !busqueda.destino || !busqueda.fecha) return 'Completa el origen, destino y fecha para continuar.'
  if (normalizar(busqueda.origen) === normalizar(busqueda.destino)) return 'El origen y el destino deben ser diferentes.'
  if (busqueda.fecha < fechaMin) return 'La fecha de salida no puede ser anterior a hoy.'
  return ''
}

async function consultar() {
  errorForm.value = validar()
  if (errorForm.value) return
  const tipos = [...tiposPasajero.value]
  await router.replace({ name: 'viajes', query: { ...busqueda, asientos: tipos.length },
    state: { tiposPasajero: tipos }, force: true })
  await store.buscar({ ...busqueda, cantidad_asientos: tipos.length, tiposPasajero: tipos })
}

function intercambiar() {
  ;[busqueda.origen, busqueda.destino] = [busqueda.destino, busqueda.origen]
}

onMounted(async () => {
  if (!busqueda.origen || !busqueda.destino || !busqueda.fecha) return
  const cooperativaInicial = Number(route.query.cooperativa)
  await consultar()
  if (cooperativaInicial && store.cooperativas.some(c => c.id === cooperativaInicial)) {
    store.filtros.cooperativa = cooperativaInicial
  }
})
</script>

<template>
  <div class="trips page-container">
    <div class="page-heading">
      <RouterLink class="breadcrumb" to="/">← Volver al inicio</RouterLink>
      <h1>Horarios y pasajes</h1>
    </div>

    <section class="trips-form-card trip-search" aria-label="Buscar pasajes">
          <form class="trips-form" novalidate @submit.prevent="consultar">
            <SelectorDestino v-model="busqueda.origen" etiqueta="Origen" es-origen compacto />
            <button class="swap" type="button" aria-label="Intercambiar origen y destino" :disabled="!permiteIntercambio" @click="intercambiar">⇄</button>
            <SelectorDestino v-model="busqueda.destino" etiqueta="Destino" :origen="busqueda.origen" compacto />
            <label class="field">Fecha de salida
              <input v-model="busqueda.fecha" :min="fechaMin" type="date" required />
            </label>
            <SelectorPasajeros v-model="tiposPasajero" />
            <button class="search-submit" type="submit" :disabled="store.estado === 'cargando'">
              {{ store.estado === 'cargando' ? 'Buscando…' : 'Buscar viajes' }}
            </button>
          </form>
          <p v-if="errorForm" class="form-error" role="alert">{{ errorForm }}</p>
    </section>
    <p v-if="pasajerosPendientes" class="information-note" role="status">Pulsa Buscar viajes para actualizar las salidas para este grupo.</p>
    <div v-else class="trips-layout" :class="{ 'sin-filtros': store.estado !== 'listo' || !store.resultados.length }">
      <aside v-if="store.estado === 'listo' && store.resultados.length">
        <button class="btn-secondary toggle-filters" type="button" aria-controls="filtros-viajes"
          :aria-expanded="mostrarFiltros" @click="mostrarFiltros = !mostrarFiltros">
          {{ mostrarFiltros ? 'Ocultar filtros' : 'Filtrar salidas' }}{{ store.filtrosActivos ? ` (${store.filtrosActivos})` : '' }}
        </button>
        <div id="filtros-viajes" :class="{ 'filters-closed': !mostrarFiltros }"><FiltrosViajes /></div>
      </aside>

      <ListaViajes @reintentar="consultar" />
    </div>
  </div>
</template>

<style scoped>
.trip-search { margin-bottom: 22px; border-radius: 18px; box-shadow: var(--shadow); }
.toggle-filters { display: none; }
.trip-search .trips-form { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) minmax(145px, .66fr) auto auto; gap: 12px; align-items: end; }
.trip-search .field { gap: 8px; font-size: 13px; padding: 0; }
.trip-search input, .trip-search .search-submit { min-height: 46px; }
.swap { width: 44px; height: 46px; border-radius: 9px; border: 1px solid var(--border); background: var(--surface-soft); color: var(--brand); font-size: 21px; }
.swap:disabled { opacity: .45; cursor: default; }
.swap:not(:disabled):hover { background: var(--brand-soft); }
.sin-filtros { grid-template-columns: minmax(0, 1fr); }
.search-submit:disabled { opacity: .65; cursor: progress; }
@media (max-width: 850px) {
  .toggle-filters { display: inline-flex; }
  .filters-closed { display: none; }
  #filtros-viajes:not(.filters-closed) { margin-top: 10px; }
  .trip-search .trips-form { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); }
  .trip-search .field { grid-column: 1; }
}
@media (max-width: 540px) {
  .trip-search .trips-form { grid-template-columns: minmax(0, 1fr) auto; }
  .trip-search .field, .trip-search .search-submit, .trip-search .selector-pasajeros, .trip-search .trips-form > :nth-child(3) { grid-column: 1 / -1; }
}
</style>