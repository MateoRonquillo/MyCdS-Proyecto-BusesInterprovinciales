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
          <p class="hero-kicker"><span class="live-dot" aria-hidden="true"></span> Cooperativas · Ecuador</p>
          <h1>{{ app.titulo_inicio }}</h1>
          <p>{{ app.subtitulo_inicio }}</p>
        </div>
        <figure class="hero-frame">
          <img src="/carretera-andina.webp" alt="Carretera de montaña en la sierra ecuatoriana" width="640" height="420">
          <figcaption>Salidas por la sierra y la costa</figcaption>
        </figure>
      </div>
    </section>

    <div class="page-container search-slot">
      <section class="booking" aria-label="Buscar pasajes">
        <form class="booking-form barra-busqueda" @submit.prevent="buscar">
          <SelectorDestino v-model="busqueda.origen" etiqueta="Origen" es-origen compacto />
          <button class="booking-swap" type="button" aria-label="Intercambiar origen y destino"
            :disabled="!destinos.conexiones.some(r => r.origen === busqueda.destino && r.destino === busqueda.origen)"
            @click="intercambiar">⇄</button>
          <SelectorDestino v-model="busqueda.destino" etiqueta="Destino" :origen="busqueda.origen" compacto />
          <label class="booking-date">Fecha de viaje
            <input v-model="busqueda.fecha" type="date" :min="hoy" required>
          </label>
          <div class="barra-campo"><span>Pasajeros</span><SelectorPasajeros v-model="tiposPasajero" /></div>
          <button class="search-submit" type="submit"><AppIcon name="search" :size="18" /> Buscar</button>
        </form>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      </section>
    </div>
    <div class="home-sheet">
    <div class="page-container home-body">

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
  </div>
</template>

<style scoped>
.travel-hero { position: relative; }
.hero-inner {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(240px, .85fr);
  gap: clamp(24px, 4vw, 56px);
  align-items: center;
  padding-block: clamp(36px, 6vw, 72px) clamp(28px, 4vw, 40px);
}
.hero-kicker {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 14px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: .04em;
}
.hero-copy h1 { margin: 0 0 14px; font-size: clamp(36px, 5vw, 60px); line-height: 1.02; letter-spacing: -.055em; font-weight: 600; }
.hero-copy > p:last-child { max-width: 440px; margin: 0; font-size: 16px; line-height: 1.55; color: var(--muted); }
.hero-frame {
  position: relative;
  margin: 0;
  border-radius: 16px;
  overflow: hidden;
  border: 1px solid var(--border);
  box-shadow: var(--shadow-lift);
  background: var(--surface);
  animation: entrar .55s ease both;
}
.hero-frame::before {
  content: '';
  position: absolute;
  width: 140px;
  height: 140px;
  right: -30px;
  top: -40px;
  border-radius: 50%;
  border: 1px solid color-mix(in srgb, var(--accent) 35%, transparent);
  pointer-events: none;
}
.hero-frame img { display: block; width: 100%; height: 280px; object-fit: cover; }
.hero-frame figcaption {
  position: absolute;
  left: 12px;
  bottom: 12px;
  padding: 6px 10px;
  border-radius: 99px;
  background: color-mix(in srgb, var(--surface) 88%, transparent);
  backdrop-filter: blur(8px);
  font-size: 12px;
  font-weight: 600;
}
.search-slot { padding-bottom: 28px; }
.home-sheet { background: #fff; border-radius: 28px 28px 0 0; }
.home-body { position: relative; padding-top: 36px; padding-bottom: 72px; }
.booking { animation: entrar .45s ease .08s both; }
.booking-swap:disabled { opacity: .45; cursor: default; }
.booking .search-submit { display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
.form-error { margin: 10px 4px 0; color: var(--danger); font-size: 13px; }
.home-section { margin-top: clamp(36px, 6vw, 64px); }
.home-section h2 { margin: 0; font-size: clamp(22px, 3vw, 30px); line-height: 1.15; letter-spacing: -.04em; font-weight: 600; }
.home-heading { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin-bottom: 16px; }
.home-heading a, .help-list a { color: var(--accent); font-weight: 600; text-decoration: none; }
.home-heading a { display: inline-flex; gap: 6px; align-items: center; }
.route-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); gap: 10px; list-style: none; padding: 0; margin: 0; }
.route-link {
  display: grid;
  height: 100%;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border: 1px solid var(--border);
  border-radius: 10px;
  color: var(--text);
  background: var(--surface);
  text-decoration: none;
  box-shadow: var(--shadow);
  animation: entrar .4s ease both;
}
.route-grid li:nth-child(2) .route-link { animation-delay: .04s; }
.route-grid li:nth-child(3) .route-link { animation-delay: .08s; }
.route-grid li:nth-child(4) .route-link { animation-delay: .12s; }
.route-grid li:nth-child(5) .route-link { animation-delay: .16s; }
.route-grid li:nth-child(6) .route-link { animation-delay: .2s; }
.route-link:hover { border-color: color-mix(in srgb, var(--accent) 40%, var(--border)); }
.route-icon { display: grid; place-items: center; width: 36px; height: 36px; color: var(--text); background: var(--surface-soft); border: 1px solid var(--border); border-radius: 8px; }
.route-link small { display: block; margin-top: 3px; color: var(--muted); }
.help-section { display: grid; grid-template-columns: minmax(180px, .6fr) 1.4fr; gap: 24px; padding: 8px 4px 0; }
.help-list details { padding: 14px 0; border-bottom: 1px solid var(--border); }
.help-list summary { cursor: pointer; font-weight: 600; color: var(--text); }
.help-list p { color: var(--muted); line-height: 1.55; margin: 10px 0 0; }
@media (max-width: 800px) {
  .hero-inner { grid-template-columns: 1fr; }
  .hero-frame img { height: 200px; }
}
@media (max-width: 540px) {
  .help-section { grid-template-columns: 1fr; gap: 8px; }
}
@media (prefers-reduced-motion: reduce) {
  .hero-frame, .booking, .route-link { animation: none; }
}
</style>
