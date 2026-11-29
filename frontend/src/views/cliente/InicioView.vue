<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../../components/ui/AppIcon.vue'
import SelectorDestino from '../../components/cliente/SelectorDestino.vue'
import SelectorPasajeros from '../../components/cliente/SelectorPasajeros.vue'
import { useDestinosStore } from '../../stores/destinos'
import { request } from '../../services/http'
import { imagenCiudadUrl, imagenPromocionUrl } from '../../services/api'
import { normalizar } from '../../utils/texto'

const router = useRouter()
const destinos = useDestinosStore()
const hoy = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Guayaquil' })
const busqueda = reactive({ origen: '', destino: '', fecha: hoy })
const tiposPasajero = ref(['GENERAL'])
const error = ref('')
const patrocinadas = ref([])
const destacadas = computed(() => patrocinadas.value.filter(p =>
  destinos.conexiones.some(r => r.origen === p.origen && r.destino === p.destino)))
const rutas = computed(() => destinos.conexiones.slice(0, 6))
const ciudades = computed(() => new Map(destinos.ciudades.map(c => [c.valor, c.ciudad])))
const imagenesDestino = new Map([
  ['cuenca', '/destinos/cuenca.webp'],
  ['banos', '/destinos/banos.webp'],
  ['machala', '/destinos/machala.webp'],
  ['manta', '/destinos/manta.webp'],
  ['ibarra', '/destinos/ibarra.webp'],
  ['san miguel de ibarra', '/destinos/ibarra.webp'],
  ['santo domingo', '/destinos/santo-domingo.webp'],
  ['santo domingo de los colorados', '/destinos/santo-domingo.webp'],
])
const imagenDestino = ciudad => imagenesDestino.get(normalizar(ciudades.value.get(ciudad) || ciudad)) || '/carretera-andina.webp'
function portadaPromocion(ruta) {
  if (ruta.imagen_promocion_id) return imagenPromocionUrl(ruta.imagen_promocion_id)
  return ruta.imagen_ciudad_id ? imagenCiudadUrl(ruta.imagen_ciudad_id) : imagenDestino(ruta.destino)
}
function usarImagenPredeterminada(evento, ruta) {
  const imagen = evento.currentTarget
  const actual = imagen.getAttribute('src')
  const secundaria = ruta.imagen_ciudad_id && imagenCiudadUrl(ruta.imagen_ciudad_id)
  const alternativa = secundaria && actual === imagenPromocionUrl(ruta.imagen_promocion_id)
    ? secundaria : imagenDestino(ruta.destino)
  if (imagen.getAttribute('src') !== alternativa) imagen.src = alternativa
}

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

onMounted(async () => {
  try { patrocinadas.value = await request('/rutas-destacadas') }
  catch { patrocinadas.value = [] }
})
</script>

<template>
  <div class="travel-home">
    <section class="travel-hero">
      <div class="page-container hero-inner">
        <div class="hero-copy">
          <h1>Viaja en bus por Ecuador</h1>
          <p>Compara horarios y cooperativas, elige tu asiento y lleva tu boleto digital.</p>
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

      <section v-if="destacadas.length" class="home-section rutas-destacadas" aria-labelledby="destacadas-titulo">
        <div class="home-heading"><h2 id="destacadas-titulo">Rutas destacadas</h2><RouterLink to="/viajes">Buscar más viajes <AppIcon name="arrow" :size="16"/></RouterLink></div>
        <ul class="destacadas-grid">
          <li v-for="ruta in destacadas" :key="JSON.stringify([ruta.origen, ruta.destino, ruta.cooperativa_id])">
            <RouterLink :to="paginaViajes({ ...ruta, fecha: hoy })" class="destacada">
              <img :src="portadaPromocion(ruta)" alt="" loading="lazy" decoding="async" @error="usarImagenPredeterminada($event, ruta)">
              <div class="destacada-detalle">
                <div>
                  <strong>{{ ciudades.get(ruta.origen) || ruta.origen }} → {{ ciudades.get(ruta.destino) || ruta.destino }}</strong>
                  <small>{{ ruta.cooperativa }} · {{ ruta.publicacion_directa ? 'Ruta destacada' : 'Ruta patrocinada' }}</small>
                </div>
                <AppIcon name="arrow" :size="20"/>
              </div>
            </RouterLink>
          </li>
        </ul>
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
.destacadas-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:clamp(14px, 2vw, 24px); padding:0; margin:0; list-style:none; }
.destacada { position:relative; display:flex; align-items:flex-end; isolation:isolate; overflow:hidden; min-height:190px; aspect-ratio:3/2; border-radius:16px; background:#183b38; color:#fff; text-decoration:none; box-shadow:var(--shadow); }
.destacada::before { content:''; position:absolute; inset:0; z-index:-1; background:linear-gradient(transparent 22%, #071817f0); }
.destacada img { position:absolute; inset:0; z-index:-2; width:100%; height:100%; object-fit:cover; transition:transform .25s ease; }
.destacada:hover img { transform:scale(1.04); }
.destacada-detalle { display:flex; align-items:end; justify-content:space-between; gap:12px; width:100%; padding:16px; }
.destacada-detalle strong { font-size:clamp(16px, 2vw, 22px); line-height:1.2; }
.destacada-detalle small { display:block; margin-top:6px; color:#eef5ef; }
@media(max-width:850px) { .destacadas-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } }
@media(max-width:540px) { .destacadas-grid { grid-template-columns:1fr; } }
@media(prefers-reduced-motion:reduce) { .destacada img { transition:none; } .destacada:hover img { transform:none; } }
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
