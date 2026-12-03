<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useReservaStore } from '../../stores/reserva'
import { useViajesStore } from '../../stores/viajes'

const props = defineProps({ viaje: { type: Object, required: true } })
const router = useRouter()
const reserva = useReservaStore()
const viajes = useViajesStore()

function seleccionar() {
  reserva.iniciar({ ...props.viaje, fecha: props.viaje.fecha || viajes.consulta?.fecha }, viajes.consulta?.tiposPasajero)
  router.push({ name: 'reservar' })
}

const duracion = computed(() => {
  const h = Math.floor(props.viaje.duracion_min / 60)
  const m = props.viaje.duracion_min % 60
  return m ? `${h} h ${m} min` : `${h} h`
})
const agotado = computed(() => props.viaje.asientos_disponibles <= 0)
const pocos = computed(() => !agotado.value && props.viaje.asientos_disponibles <= 8)
const precio = computed(() => `$${props.viaje.precio.toFixed(2)}`)
const iniciales = computed(() => props.viaje.cooperativa.nombre.split(' ').map((p) => p[0]).slice(0, 2).join(''))
const tipoViaje = computed(() => ({
  DIRECTO: 'Directo',
  CON_PARADAS: 'Con paradas',
})[props.viaje.tipo_viaje] || props.viaje.tipo_bus)
const datosBus = computed(() => {
  const viaje = props.viaje
  return [
    ['Placa', viaje.placa],
    ['Número de disco', viaje.numero_disco],
    ['Chasis', viaje.chasis],
    ['Carrocería', viaje.carroceria],
    ['Tipos de asiento', viaje.tipos_asiento?.map(tipo => tipo === 'NORMAL' ? 'Normal' : tipo).join(', ')],
  ].filter(([, valor]) => valor)
})
const fotoFallida = ref(null)
const fotoVisible = computed(() => props.viaje.fotografia_url && props.viaje.fotografia_url !== fotoFallida.value)
</script>

<template>
  <article class="viaje" :class="{ agotado }" :style="{ '--coop': viaje.cooperativa.color_principal || '#2f7cf6' }">
    <div class="viaje-marca">
      <img v-if="viaje.cooperativa.logo_url" class="coop-logo" :src="viaje.cooperativa.logo_url" alt="" loading="lazy" referrerpolicy="no-referrer">
      <span v-else class="coop-logo" aria-hidden="true">{{ iniciales }}</span>
    </div>

    <div class="viaje-cuerpo">
      <header class="viaje-coop">
        <strong>{{ viaje.cooperativa.nombre }}</strong>
        <small v-if="viaje.patrocinado" class="patrocinio">Patrocinada</small>
        <small v-if="tipoViaje">{{ tipoViaje }}</small>
      </header>
      <div class="viaje-horario" :aria-label="`Sale a las ${viaje.hora_salida} y llega a las ${viaje.hora_llegada}`">
        <div><b>{{ viaje.hora_salida }}</b><span>{{ viaje.origen }}</span></div>
        <div class="viaje-linea" aria-hidden="true"><i></i><small>{{ duracion }}</small></div>
        <div><b>{{ viaje.hora_llegada }}</b><span>{{ viaje.destino }}</span></div>
      </div>
      <span class="asientos" :class="{ pocos, agotado }">
        {{ agotado ? 'Sin asientos' : `${viaje.asientos_disponibles} asiento${viaje.asientos_disponibles === 1 ? '' : 's'} disponible${viaje.asientos_disponibles === 1 ? '' : 's'}` }}
      </span>
    </div>

    <footer class="viaje-pie">
      <button class="reservar" type="button" :disabled="agotado" :title="agotado ? 'No hay asientos disponibles' : 'Elegir asientos para este viaje'" @click="seleccionar">
        <strong>{{ agotado ? 'Agotado' : precio }}</strong>
        <span>{{ agotado ? 'Sin cupo' : 'Elegir asientos' }}</span>
      </button>
    </footer>

    <details v-if="datosBus.length || viaje.fotografia_url" class="viaje-bus">
      <summary>Detalles del viaje y del bus</summary>
      <div class="viaje-bus-contenido">
        <section class="viaje-operador" aria-label="Cooperativa">
          <strong>{{ viaje.cooperativa.nombre }}</strong>
          <span v-if="tipoViaje">{{ tipoViaje }}</span>
          <span v-if="viaje.cooperativa.telefono">Teléfono {{ viaje.cooperativa.telefono }}</span>
          <a v-if="/^https?:\/\//i.test(viaje.cooperativa.sitio_web || '')" :href="viaje.cooperativa.sitio_web"
            target="_blank" rel="noopener noreferrer">Sitio de la cooperativa</a>
        </section>
        <section v-if="viaje.paradas?.length" class="viaje-paradas">
          <strong>Paradas en tu tramo</strong>
          <ol><li v-for="parada in viaje.paradas" :key="parada.ciudad">{{ parada.hora }} · {{ parada.ciudad }}</li></ol>
        </section>
        <dl v-if="datosBus.length" class="viaje-bus-datos">
          <div v-for="[etiqueta, valor] in datosBus" :key="etiqueta">
            <dt>{{ etiqueta }}</dt>
            <dd>{{ valor }}</dd>
          </div>
        </dl>
        <img v-if="fotoVisible" class="viaje-bus-foto" :src="viaje.fotografia_url" alt="Fotografía del bus"
          loading="lazy" decoding="async" referrerpolicy="no-referrer" @error="fotoFallida = viaje.fotografia_url">
        <p v-else class="viaje-bus-sin-foto">Fotografía no disponible.</p>
      </div>
    </details>
  </article>
</template>

<style scoped>
.viaje { display: grid; grid-template-columns: 52px minmax(0, 1fr) auto; align-items: center; gap: 16px; background: #fff; border: 1px solid #e6eef5; border-radius: 18px; padding: 16px 18px; box-shadow: 0 8px 24px #0c4a7a0d; }
.viaje:hover { border-color: #b9d7f5; }
.viaje.agotado { opacity: .7; }
.viaje-cuerpo { min-width: 0; display: grid; gap: 8px; }
.viaje-coop { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 10px; min-width: 0; }
.coop-logo { flex-shrink: 0; width: 44px; height: 44px; border-radius: 12px; background: var(--coop); color: #fff; display: grid; place-items: center; font-size: 13px; font-weight: 800; }
img.coop-logo { object-fit: contain; background: var(--surface-soft); }
.viaje-coop strong { font-size: 13px; color: var(--text); line-height: 1.25; }
.viaje-coop .patrocinio { color: #2f7cf6; font-weight: 700; }
.viaje-coop small { font-size: 12px; color: var(--muted); }
.viaje-horario { display: grid; grid-template-columns: auto minmax(70px, 1fr) auto; align-items: center; gap: 14px; }
.viaje-horario b { display: block; font-family: var(--font-ui); font-size: 22px; font-weight: 750; color: #173044; letter-spacing: -.03em; }
.viaje-horario span { font-size: 12px; color: #6b7c8a; }
.viaje-horario > div:last-child { text-align: right; }
.viaje-linea { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 70px; }
.viaje-linea i { display: block; width: 100%; height: 2px; background: linear-gradient(90deg, #d5e4f2, #9db7cc); border-radius: 2px; }
.viaje-linea small { font-size: 11px; color: #6b7c8a; white-space: nowrap; }
.viaje-pie { display: grid; justify-items: end; }
.asientos { font-size: 12px; font-weight: 650; color: var(--success); }
.asientos.pocos { color: var(--warning); }
.asientos.agotado { color: var(--danger); }
.reservar { min-width: 112px; min-height: 52px; display: grid; justify-items: center; align-content: center; gap: 1px; background: #2f7cf6; color: #fff; border: 0; border-radius: 999px; padding: 8px 16px; }
.reservar strong { font-size: 16px; font-weight: 750; }
.reservar span { font-size: 11px; font-weight: 650; }
.reservar:hover:not(:disabled) { background: #1d6ae4; }
.reservar:disabled { background: #d5dee6; color: #5d7386; cursor: not-allowed; }
.viaje-bus { grid-column: 1 / -1; min-width: 0; border-top: 1px solid var(--border); }
.viaje-bus summary { padding: 13px 0 0; color: var(--brand); font-size: 14px; font-weight: 700; cursor: pointer; }
.viaje-bus summary:focus-visible { outline: 2px solid var(--brand); outline-offset: 4px; border-radius: 4px; }
.viaje-bus-contenido { display: grid; justify-items: start; gap: 16px; padding-top: 14px; }
.viaje-operador { display:flex; flex-wrap:wrap; align-items:baseline; gap:6px 14px; color:var(--muted); font-size:13px; }
.viaje-operador strong,.viaje-paradas strong { color:var(--text); }
.viaje-paradas { font-size:13px; }
.viaje-paradas ol { margin:6px 0 0; padding-inline-start:20px; }
.viaje-bus-datos { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 135px), 1fr)); gap: 12px 16px; width: 100%; margin: 0; padding: 14px; border-radius: 10px; background: var(--surface-soft); }
.viaje-bus-datos dt { color: var(--muted); font-size: 12px; }
.viaje-bus-datos dd { margin: 4px 0 0; color: var(--text); font-size: 14px; font-weight: 650; overflow-wrap: anywhere; }
.viaje-bus-foto { display: block; width: 100%; max-width: 600px; max-height: 340px; object-fit: contain; object-position: left center; border-radius: 10px; }
.viaje-bus-sin-foto { margin: 0; color: var(--muted); font-size: 13px; }
@media (max-width: 720px) {
  .viaje { grid-template-columns: 44px minmax(0, 1fr); }
  .viaje-pie { grid-column: 1 / -1; justify-items: stretch; }
  .reservar { width: 100%; }
}
</style>