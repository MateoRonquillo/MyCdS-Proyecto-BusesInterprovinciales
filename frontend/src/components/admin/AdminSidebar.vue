<script setup>
import { computed } from 'vue'
import { useAuthStore } from '../../stores/auth'
import { useAppStore } from '../../stores/app'
import AppIcon from '../ui/AppIcon.vue'
const auth = useAuthStore(), app = useAppStore()
const props = defineProps({ abierta: Boolean })
const emit = defineEmits(['cerrar'])
const enlaces = computed(() => {
  if (auth.rolFront === 'PERSONAL') {
    const opciones = [{nombre:'Control de abordaje', ruta:'/abordaje', icono:'scan'}]
    if (auth.usuario?.rol === 'chofer') opciones.push({nombre:'Venta en ruta', ruta:'/venta-en-ruta', icono:'ticket'})
    return opciones
  }
  if (auth.rolFront === 'OFICINISTA') return [
    {nombre:'Resumen',ruta:'/oficinista',icono:'overview'}, {nombre:'Nueva venta',ruta:'/oficinista/ventas',icono:'ticket'},
    {nombre:'Reservas y boletos',ruta:'/oficinista/reservas',icono:'route'}, {nombre:'Revisión de pagos',ruta:'/oficinista/pagos',icono:'wallet'},
  ]
  if (auth.rolFront === 'COOPERATIVA') return [
    {nombre:'Resumen',ruta:'/cooperativa',icono:'overview'}, {nombre:'Mi flota',ruta:'/operacion?seccion=buses',icono:'bus'},
    {nombre:'Frecuencias',ruta:'/operacion?seccion=frecuencias',icono:'route'}, {nombre:'Hoja de trabajo',ruta:'/operacion?seccion=jornadas',icono:'calendar'},
    {nombre:'Promociones',ruta:'/promociones',icono:'wallet'},
  ]
  return [
    {nombre:'Resumen',ruta:'/admin',icono:'overview'}, {nombre:'Cooperativas',ruta:'/admin/cooperativas',icono:'building'},
    {nombre:'Flota',ruta:'/admin/buses',icono:'bus'}, {nombre:'Rutas',ruta:'/admin/rutas',icono:'route'},
    {nombre:'Ciudades',ruta:'/operacion?seccion=ciudades',icono:'route'},
    {nombre:'Promociones',ruta:'/promociones',icono:'wallet'},
    {nombre:'Frecuencias',ruta:'/operacion?seccion=frecuencias',icono:'calendar'},
    {nombre:'Hoja de trabajo',ruta:'/operacion?seccion=jornadas',icono:'calendar'},
    {nombre:'Venta presencial',ruta:'/oficinista/ventas',icono:'ticket'},
    {nombre:'Reservas y pagos',ruta:'/oficinista/pagos',icono:'wallet'}, {nombre:'Abordaje',ruta:'/abordaje',icono:'scan'},
    {nombre:'Identidad del servicio',ruta:'/operacion?seccion=configuracion',icono:'settings'},
    {nombre:'Tarifa de promociones',ruta:'/promociones?configurar=1',icono:'wallet'},
  ]
})
</script>
<template>
<div v-if="abierta" class="sidebar-scrim" @click="emit('cerrar')"></div>
<aside class="sidebar" :class="{ abierta }">
<RouterLink :to="auth.rutaInicio" class="panel-brand" @click="emit('cerrar')"><span class="brand-mark"><AppIcon name="route" :size="25"/></span><span>{{ app.nombre }}<small>Operaciones · Ecuador</small></span></RouterLink>
<p class="nav-caption">ESPACIO DE TRABAJO</p>
<nav aria-label="Navegación del panel"><RouterLink v-for="item in enlaces" :key="item.ruta" :to="item.ruta" class="panel-nav-link" :class="{ actual: $route.fullPath === item.ruta }" @click="emit('cerrar')"><AppIcon :name="item.icono"/><span>{{ item.nombre }}</span></RouterLink></nav>
<div class="sidebar-note"><span class="live-dot"></span><div>Una operación conectada<small>Viajes, ventas y acceso en un lugar.</small></div></div>
</aside>
</template>
