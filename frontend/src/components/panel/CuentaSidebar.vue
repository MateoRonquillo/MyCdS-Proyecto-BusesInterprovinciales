<script setup>
import { useAuthStore } from '../../stores/auth'
import AppIcon from '../ui/AppIcon.vue'

defineProps({ abierta:Boolean, secciones:Array })
defineEmits(['cerrar'])
const auth = useAuthStore()
</script>

<template>
  <button v-if="abierta" class="sidebar-scrim" type="button" aria-label="Cerrar navegación" @click="$emit('cerrar')"></button>
  <aside id="navegacion-cuenta" class="sidebar" :class="{ abierta }">
    <RouterLink :to="auth.rutaInicio" class="panel-nav-link volver" @click="$emit('cerrar')">
      <span aria-hidden="true">←</span> {{ auth.rolFront==='CLIENTE' ? 'Volver al inicio' : 'Volver al dashboard' }}
    </RouterLink>
    <h2 class="titulo-cuenta">Mi cuenta</h2>
    <nav aria-label="Navegación de mi cuenta">
      <RouterLink v-for="seccion in secciones" :key="seccion.ruta" :to="seccion.ruta" class="panel-nav-link" @click="$emit('cerrar')">
        <AppIcon :name="seccion.icono"/>{{ seccion.titulo }}
      </RouterLink>
    </nav>
  </aside>
</template>

<style scoped>
.sidebar-scrim { border:0; padding:0; }
.volver { margin-bottom:24px; }
.titulo-cuenta { margin:0 12px 14px; font-size:20px; }
@media(max-width:760px) { .sidebar:not(.abierta) { visibility:hidden; } }
</style>
