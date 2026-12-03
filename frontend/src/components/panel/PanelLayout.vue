<script setup>
import { computed, inject, ref, watch } from 'vue'
import { routeLocationKey } from 'vue-router'
import { useAuthStore } from '../../stores/auth'
import { useAppStore } from '../../stores/app'
import AdminSidebar from '../admin/AdminSidebar.vue'
import MenuPerfil from '../ui/MenuPerfil.vue'
import AppIcon from '../ui/AppIcon.vue'
defineProps({ titulo: String, descripcion: String, etiqueta: {type:String, default:'Centro de operaciones'} })
const app = useAppStore()
const auth = useAuthStore(), abierta = ref(false)
const oculto = ref(sessionStorage.getItem('pasajes-menu-oculto') === '1')
watch(oculto, valor => sessionStorage.setItem('pasajes-menu-oculto', valor ? '1' : '0'))
const route = inject(routeLocationKey, null)
watch(() => route?.fullPath, () => { abierta.value = false })
const rol = computed(() => ({cliente:'Mi cuenta',admin:'Administración',cooperativa:'Cooperativa',oficinista:'Oficina de ventas',chofer:'Conducción',ayudante:'Asistencia de viaje'}[auth.usuario?.rol] || 'Operaciones'))
const fecha = new Intl.DateTimeFormat('es-EC', { dateStyle:'long', timeZone:'America/Guayaquil' }).format(new Date())
</script>
<template><div class="panel-shell" :class="{'menu-oculto':oculto}" @keydown.esc="abierta=false"><a href="#panel-contenido" class="skip-link">Saltar al contenido</a><slot name="navegacion" :abierta="abierta" :cerrar="()=>abierta=false"><AdminSidebar :abierta="abierta" @cerrar="abierta=false"/></slot>
<div class="panel-workspace"><header class="workspace-topbar"><div class="topbar-context"><button class="icon-button mobile-menu" aria-label="Abrir navegación" :aria-expanded="abierta" @click="abierta=!abierta"><AppIcon name="menu"/></button><span class="workspace-role">{{ rol }}</span><span class="topbar-date">{{ fecha }}</span></div>
<button class="icon-button menu-escritorio" type="button" :aria-label="oculto?'Mostrar navegación':'Ocultar navegación'" :aria-expanded="!oculto" @click="oculto=!oculto"><AppIcon name="menu"/></button>
<MenuPerfil /></header>
<main id="panel-contenido" class="panel-content"><div class="page-intro"><div><p class="eyebrow-label">{{ etiqueta }}</p><h1>{{ titulo }}</h1><p v-if="descripcion" class="intro-description">{{ descripcion }}</p></div><div class="intro-actions"><slot name="acciones"/></div></div><slot/></main>
<footer class="workspace-footer"><span>{{ app.nombre }} · Gestión de transporte</span><span>America/Guayaquil · USD</span></footer></div></div></template>
<style scoped>
.menu-escritorio { margin-inline-end:auto; }
.panel-shell :deep(.sidebar) { transition:transform .25s ease, visibility .25s; }
@media(min-width:761px) {
 .panel-workspace { transition:margin-left .25s ease; }
 .menu-oculto :deep(.sidebar) { transform:translateX(-100%); visibility:hidden; }
 .menu-oculto .panel-workspace { margin-left:0; }
}
@media(max-width:760px) { .menu-escritorio { display:none; } .panel-shell :deep(.sidebar:not(.abierta)) { visibility:hidden; } }
@media(prefers-reduced-motion:reduce) { .panel-workspace,.panel-shell :deep(.sidebar) { transition:none; } }
@media(max-width:480px) { .topbar-date { display:none; } }
</style>
