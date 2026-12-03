<script setup>
import { computed, inject, ref, useId, watch } from 'vue'
import { routeLocationKey } from 'vue-router'
import { useAuthStore } from '../../stores/auth'
import { useAppStore } from '../../stores/app'
import AppIcon from '../ui/AppIcon.vue'
const auth = useAuthStore(), app = useAppStore()
const props = defineProps({ abierta: Boolean })
const emit = defineEmits(['cerrar'])
const route = inject(routeLocationKey, null)
const flotaId = useId()
const flotaAbierta = ref(false)
const rutasFlota = computed(() => [
  { nombre:'Grupos de Buses', ruta:'/operacion?seccion=grupos-bus' },
  { nombre:'Mis Vehículos', ruta:auth.rolFront==='ADMINISTRADOR'?'/admin/buses':'/operacion?seccion=buses' },
  { nombre:'Plantillas de asientos', ruta:'/operacion?seccion=plantillas-bus' },
])
const enFlota = computed(() => rutasFlota.value.some(item => route?.fullPath === item.ruta))
watch(() => route?.fullPath, () => { if (enFlota.value) flotaAbierta.value = true }, { immediate:true })
const enlaces = computed(() => {
  if (auth.rolFront === 'PERSONAL') {
    const opciones = [{nombre:'Control de abordaje', ruta:'/abordaje', icono:'scan'}]
    opciones.push({nombre:'Venta en ruta', ruta:'/venta-en-ruta', icono:'ticket'})
    return opciones
  }
  if (auth.rolFront === 'OFICINISTA') return [
    {nombre:'Resumen',ruta:'/oficinista',icono:'overview'}, {nombre:'Nueva venta',ruta:'/oficinista/ventas',icono:'ticket'},
    {nombre:'Reservas y boletos',ruta:'/oficinista/reservas',icono:'route'}, {nombre:'Revisión de pagos',ruta:'/oficinista/pagos',icono:'wallet'},
  ]
  if (auth.rolFront === 'COOPERATIVA') return [
    {nombre:'Resumen',ruta:'/cooperativa',icono:'overview'}, {nombre:'Mi flota',hijos:rutasFlota.value,icono:'bus'},
    {nombre:'Rutas',ruta:'/operacion?seccion=rutas',icono:'route'},
    {nombre:'Frecuencias',ruta:'/operacion?seccion=frecuencias',icono:'route'}, {nombre:'Hoja de trabajo',ruta:'/operacion?seccion=jornadas',icono:'calendar'},
    {nombre:'Promociones',ruta:'/promociones',icono:'wallet'},
  ]
  return [
    {nombre:'Resumen',ruta:'/admin',icono:'overview'}, {nombre:'Cooperativas',ruta:'/admin/cooperativas',icono:'building'},
    {nombre:'Mi flota',hijos:rutasFlota.value,icono:'bus'}, {nombre:'Rutas',ruta:'/admin/rutas',icono:'route'},
    {nombre:'Ciudades',ruta:'/operacion?seccion=ciudades',icono:'route'},
    {nombre:'Promociones',ruta:'/promociones',icono:'wallet'},
    {nombre:'Frecuencias',ruta:'/operacion?seccion=frecuencias',icono:'calendar'},
    {nombre:'Hoja de trabajo',ruta:'/operacion?seccion=jornadas',icono:'calendar'},
    {nombre:'Venta presencial',ruta:'/oficinista/ventas',icono:'ticket'},
    {nombre:'Reservas y pagos',ruta:'/oficinista/pagos',icono:'wallet'}, {nombre:'Abordaje',ruta:'/abordaje',icono:'scan'},
    {nombre:'Oficinistas',ruta:'/admin/oficinistas',icono:'overview'},
    {nombre:'Identidad del servicio',ruta:'/admin/identidad',icono:'settings'},
  ]
})
</script>
<template>
<div v-if="abierta" class="sidebar-scrim" @click="emit('cerrar')"></div>
<aside class="sidebar" :class="{ abierta }">
<RouterLink :to="auth.rutaInicio" class="panel-brand" @click="emit('cerrar')"><span class="brand-mark"><img v-if="app.logo_url" :src="app.logo_url" alt="" width="38" height="38" style="object-fit:contain"><AppIcon v-else name="route" :size="25"/></span><span>{{ app.nombre }}<small>Operaciones · Ecuador</small></span></RouterLink>
<p class="nav-caption">ESPACIO DE TRABAJO</p>
<nav aria-label="Navegación del panel">
  <template v-for="item in enlaces" :key="item.ruta||item.nombre">
    <div v-if="item.hijos" class="flota-nav">
      <button type="button" class="panel-nav-link flota-toggle" :class="{actual:enFlota}" :aria-expanded="flotaAbierta" :aria-controls="flotaId" @click="flotaAbierta=!flotaAbierta">
        <AppIcon :name="item.icono"/><span>{{ item.nombre }}</span><AppIcon name="chevron" class="indicador" :size="16"/>
      </button>
      <Transition name="flota-expansion">
      <div v-show="flotaAbierta" :id="flotaId" class="flota-desplegable" role="group" aria-label="Mi flota" :inert="!flotaAbierta" :aria-hidden="!flotaAbierta">
        <div class="flota-recorte"><div class="flota-opciones">
        <RouterLink v-for="hijo in item.hijos" :key="hijo.ruta" :to="hijo.ruta" class="panel-nav-link" :class="{actual:$route.fullPath===hijo.ruta}" :aria-current="$route.fullPath===hijo.ruta?'page':undefined" @click="emit('cerrar')">{{ hijo.nombre }}</RouterLink>
        </div></div>
      </div>
      </Transition>
    </div>
    <RouterLink v-else :to="item.ruta" class="panel-nav-link" :class="{ actual: $route.fullPath === item.ruta }" @click="emit('cerrar')"><AppIcon :name="item.icono"/><span>{{ item.nombre }}</span></RouterLink>
  </template>
</nav>
<div class="sidebar-note"><span class="live-dot"></span><div>Una operación conectada<small>Viajes, ventas y acceso en un lugar.</small></div></div>
</aside>
</template>
<style scoped>
.flota-toggle { width:100%; border:0; background:transparent; text-align:left; font:inherit; cursor:pointer; }
.flota-toggle.actual { background:var(--brand-soft); }
.indicador { margin-left:auto; flex-shrink:0; transform:rotate(-90deg); transition:transform .2s ease; }
.flota-toggle[aria-expanded=true] .indicador { transform:rotate(0); }
.flota-desplegable { display:grid; grid-template-rows:1fr; opacity:1; }
.flota-recorte { min-height:0; overflow:hidden; }
.flota-expansion-enter-active,.flota-expansion-leave-active { transition:grid-template-rows .22s ease, opacity .18s ease; }
.flota-expansion-enter-from,.flota-expansion-leave-to { grid-template-rows:0fr; opacity:0; }
.flota-opciones { margin:4px 0 8px 20px; padding-left:8px; border-left:1px solid var(--border); }
.flota-opciones .panel-nav-link { min-height:44px; font-size:13px; }
.flota-toggle:focus-visible { outline:2px solid var(--brand); outline-offset:2px; }
@media(prefers-reduced-motion:reduce) {
  .indicador,.flota-expansion-enter-active,.flota-expansion-leave-active { transition:none; }
}
</style>
