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
const diasCercanos = computed(() => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(busqueda.fecha)) return []
  const [anio, mes, dia] = busqueda.fecha.split('-').map(Number)
  const base = new Date(anio, mes - 1, dia)
  return Array.from({ length: 7 }, (_, i) => {
    const fecha = new Date(base)
    fecha.setDate(base.getDate() + i - 3)
    const iso = fecha.toLocaleDateString('en-CA')
    const semana = fecha.toLocaleDateString('es-EC', { weekday: 'short' }).replace('.', '')
    return { iso, dia: fecha.getDate(), semana, pasada: iso < fechaMin, activa: iso === busqueda.fecha }
  })
})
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

function elegirDia(iso) {
  if (iso < fechaMin || store.estado === 'cargando') return
  busqueda.fecha = iso
  consultar()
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
    <RouterLink class="breadcrumb" to="/">← Volver al inicio</RouterLink>
    <h1 class="trips-titulo">Elige tu salida</h1>

    <section class="trip-search" aria-label="Buscar pasajes">
          <form class="trips-form barra-busqueda" novalidate @submit.prevent="consultar">
            <SelectorDestino v-model="busqueda.origen" etiqueta="Origen" es-origen compacto />
            <button class="swap" type="button" aria-label="Intercambiar origen y destino" :disabled="!permiteIntercambio" @click="intercambiar">⇄</button>
            <SelectorDestino v-model="busqueda.destino" etiqueta="Destino" :origen="busqueda.origen" compacto />
            <label class="field">Fecha
              <input v-model="busqueda.fecha" :min="fechaMin" type="date" required />
            </label>
            <div class="barra-campo"><span>Pasajeros</span><SelectorPasajeros v-model="tiposPasajero" /></div>
            <button class="search-submit" type="submit" :disabled="store.estado === 'cargando'">
              {{ store.estado === 'cargando' ? 'Buscando…' : 'Actualizar' }}
            </button>
          </form>
          <p v-if="errorForm" class="form-error" role="alert">{{ errorForm }}</p>
    </section>
    <div v-if="diasCercanos.length && busqueda.origen && busqueda.destino" class="dias" role="group" aria-label="Fechas cercanas">
      <button v-for="dia in diasCercanos" :key="dia.iso" type="button" class="dia" :class="{ activo: dia.activa }"
        :disabled="dia.pasada" :aria-pressed="dia.activa" @click="elegirDia(dia.iso)">
        <span>{{ dia.semana }}</span>
        <strong>{{ dia.dia }}</strong>
      </button>
    </div>
    <p v-if="pasajerosPendientes" class="information-note" role="status">Pulsa Actualizar para ver las salidas de este grupo.</p>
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
.trips { padding-top: 18px; }
.breadcrumb { color: #5d7386; font-size: 13px; font-weight: 650; text-decoration: none; }
.trips-titulo { margin: 8px 0 16px; font-size: 28px; letter-spacing: -.04em; }
.trip-search { margin-bottom: 18px; }
.swap:disabled { opacity: .45; cursor: default; }
.trips-layout { grid-template-columns: minmax(200px, 250px) minmax(0, 1fr); align-items: start; }
.sin-filtros { grid-template-columns: minmax(0, 1fr); }
.search-submit:disabled { opacity: .65; cursor: progress; }
.form-error { margin: 10px 4px 0; color: var(--danger); font-size: 13px; }
.dias { display: flex; gap: 8px; margin: 0 0 22px; overflow-x: auto; padding-bottom: 4px; }
.dia {
  flex: 1 0 72px;
  display: grid;
  justify-items: center;
  gap: 2px;
  min-height: 64px;
  padding: 8px 6px;
  border: 0;
  border-radius: 14px;
  background: #f4fbff;
  color: #5d7386;
  font-weight: 650;
}
.dia strong { color: #173044; font-size: 16px; }
.dia.activo { background: #fff; box-shadow: 0 6px 16px #0c4a7a14; color: #2f7cf6; }
.dia.activo strong { color: #2f7cf6; }
.dia:disabled { opacity: .4; cursor: default; }
.toggle-filters { display: none; }
@media (max-width: 850px) {
  .toggle-filters { display: inline-flex; margin-bottom: 10px; }
  .filters-closed { display: none; }
  #filtros-viajes:not(.filters-closed) { margin-top: 10px; }
}
</style>