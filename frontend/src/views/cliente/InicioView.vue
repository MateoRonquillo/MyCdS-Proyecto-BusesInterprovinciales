<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../../components/ui/AppIcon.vue'
import SelectorDestino from '../../components/cliente/SelectorDestino.vue'
import SelectorPasajeros from '../../components/cliente/SelectorPasajeros.vue'
import { useDestinosStore } from '../../stores/destinos'
import { useAppStore } from '../../stores/app'

const router = useRouter()
const destinos = useDestinosStore()
const app = useAppStore()
const hoy = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Guayaquil' })
const busqueda = reactive({ origen: '', destino: '', fecha: hoy })
const tiposPasajero = ref(['GENERAL'])
const error = ref('')
const rutas = computed(() => destinos.conexiones.slice(0, 6))
const ciudades = computed(() => new Map(destinos.ciudades.map(c => [c.valor, c.ciudad])))
function paginaViajes({ origen, destino, fecha, cooperativa_id }) {
  return { name: 'viajes',
    query: { origen, destino, fecha, asientos: tiposPasajero.value.length, ...(cooperativa_id ? { cooperativa: cooperativa_id } : {}) },
    state: { tiposPasajero: [...tiposPasajero.value] },
  }
}

function intercambiar() {
  const { origen, destino } = busqueda
  Object.assign(busqueda, { origen: destino, destino: origen })
  error.value = ''
}

function buscar() {
  if (!busqueda.origen || !busqueda.destino || !busqueda.fecha || busqueda.fecha < hoy) {
    error.value = 'Selecciona un origen, un destino y una fecha válida.'
    return
  }
  error.value = ''
  router.push(paginaViajes(busqueda))
}

</script>

<template>
  <div class="travel-home">
    <section class="travel-hero">
      <div class="page-container hero-inner">
        <div class="hero-copy">
          <h1>{{ app.titulo_inicio }}</h1>
          <p>{{ app.subtitulo_inicio }}</p>
        </div>
      </div>
    </section>

    <div class="page-container home-body">
      <section class="booking" aria-label="Buscar pasajes">
        <form class="booking-form" @submit.prevent="buscar">
          <SelectorDestino v-model="busqueda.origen" etiqueta="Origen" es-origen compacto />
          <button class="booking-swap" type="button" aria-label="Intercambiar origen y destino"
            :disabled="!destinos.conexiones.some(r => r.origen === busqueda.destino && r.destino === busqueda.origen)"
            @click="intercambiar">⇄</button>
          <SelectorDestino v-model="busqueda.destino" etiqueta="Destino" :origen="busqueda.origen" compacto />
          <label class="booking-date">Fecha de viaje
            <input v-model="busqueda.fecha" type="date" :min="hoy" required>
          </label>
          <SelectorPasajeros v-model="tiposPasajero" />
          <button class="search-submit" type="submit"><AppIcon name="search" :size="18" /> Buscar viajes</button>
        </form>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      </section>

      <section v-if="rutas.length" class="home-section" aria-labelledby="rutas-titulo">
        <div class="home-heading">
          <h2 id="rutas-titulo">Explora rutas en Ecuador</h2>
          <RouterLink to="/viajes">Buscar otra ruta <AppIcon name="arrow" :size="16" /></RouterLink>
        </div>
        <ul class="route-grid">
          <li v-for="ruta in rutas" :key="JSON.stringify([ruta.origen, ruta.destino])">
            <RouterLink :to="paginaViajes({ ...ruta, fecha: hoy })" class="route-link">
              <span class="route-icon"><AppIcon name="route" /></span>
              <span><strong>{{ ciudades.get(ruta.origen) || ruta.origen }} → {{ ciudades.get(ruta.destino) || ruta.destino }}</strong>
                <small>Ver salidas de hoy</small></span>
              <AppIcon name="arrow" :size="17" />
            </RouterLink>
          </li>
        </ul>
      </section>

      <section id="ayuda" class="home-section help-section" aria-labelledby="ayuda-titulo">
        <h2 id="ayuda-titulo">Antes de viajar</h2>
        <div class="help-list">
          <details>
            <summary>¿Cómo elijo mi asiento?</summary>
            <p>Busca tu ruta y selecciona una salida. En la reserva podrás elegir un asiento disponible en el mapa del bus.</p>
          </details>
          <details>
            <summary>¿Dónde encuentro mi boleto?</summary>
            <p>Cuando se apruebe el pago, el boleto con código QR estará disponible en <RouterLink to="/compras">Mis compras</RouterLink>.</p>
          </details>
          <details>
            <summary>¿Cómo reviso el estado de una reserva?</summary>
            <p>Inicia sesión y abre <RouterLink to="/compras">Mis compras</RouterLink> para consultar el estado de tu reserva y su pago.</p>
          </details>
        </div>
      </section>


    </div>
  </div>
</template>

<style scoped>
.travel-hero {
  background-color: #102b3a;
  background-image: linear-gradient(100deg, #102b3afa 5%, #153f50cf 40%, #12354824 85%), url('/carretera-andina.webp');
  background-position: center, center 53%;
  background-size: cover;
  background-repeat: no-repeat;
  color: #fff;
}
.hero-inner { padding-block: calc(var(--espacio-cabecera, 0px) + clamp(42px, 6vw, 90px)) clamp(86px, 10vw, 132px); }
.hero-copy { max-width: 580px; }
.hero-copy h1 { margin: 0 0 16px; font-size: clamp(38px, 5.5vw, 68px); line-height: 1.04; letter-spacing: -.055em; }
.hero-copy > p:last-child { max-width: 410px; margin: 0; font-size: clamp(15px, 2vw, 19px); line-height: 1.5; color: #e2f1eb; }
.home-body { position: relative; padding-bottom: 64px; }
.booking { margin-top: -52px; padding: clamp(14px, 3vw, 26px); background: var(--surface); border: 1px solid var(--border); border-radius: 18px; box-shadow: var(--shadow); }
.booking-form { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) minmax(145px, .66fr) auto auto; align-items: end; gap: 12px; }
.booking-date { display: grid; gap: 8px; color: var(--text); font-size: 13px; font-weight: 650; }
.booking-date input, .booking-swap { height: 46px; border: 1px solid var(--border); border-radius: 9px; background: var(--surface-soft); color: var(--text); }
.booking-date input { width: 100%; padding-inline: 10px; min-width: 0; }
.booking-swap { width: 44px; font-size: 21px; color: var(--brand); }
.booking-swap:disabled { opacity: .45; cursor: default; }
.booking .search-submit { min-height: 46px; display: flex; align-items: center; justify-content: center; gap: 8px; }
.home-section { margin-top: clamp(36px, 6vw, 70px); }
.home-section h2 { margin: 0; font-size: clamp(24px, 4vw, 36px); line-height: 1.15; letter-spacing: -.045em; }
.home-heading { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin-bottom: 20px; }
.home-heading a, .help-list a { color: var(--brand); font-weight: 650; }
.home-heading a { display: inline-flex; gap: 6px; align-items: center; }
.route-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 285px), 1fr)); gap: 12px; list-style: none; padding: 0; margin: 0; }
.route-link { display: grid; height: 100%; grid-template-columns: auto 1fr auto; align-items: center; gap: 13px; padding: 17px; border: 1px solid var(--border); border-radius: 13px; color: var(--text); background: var(--surface); }
.route-link:hover { border-color: var(--brand); background: var(--surface-hover); }
.route-icon { display: grid; place-items: center; width: 42px; height: 42px; color: var(--brand); background: var(--brand-soft); border-radius: 10px; }
.route-link small { display: block; margin-top: 4px; color: var(--muted); }
.help-section { display: grid; grid-template-columns: 1fr 2fr; gap: 24px; }
.help-list details { padding: 16px 0; border-bottom: 1px solid var(--border); }
.help-list summary { cursor: pointer; font-weight: 650; color: var(--text); }
.help-list p { color: var(--muted); line-height: 1.55; margin: 10px 0 0; }
@media (max-width: 800px) {
  .booking-form { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); }
  .booking-date { grid-column: 1; }
  .travel-hero { background-size: cover; }
}
@media (max-width: 540px) {
  .travel-hero { background-image: linear-gradient(95deg, #102b3af5, #153f50a8), url('/carretera-andina.webp'); background-position:center, 68% center; }
  .booking-form { grid-template-columns: minmax(0, 1fr) auto; }
  .booking-date, .booking .search-submit, .booking-form .selector-pasajeros, .booking-form > :nth-child(3) { grid-column: 1 / -1; }
  .help-section { grid-template-columns: 1fr; gap: 8px; }
}
</style>
