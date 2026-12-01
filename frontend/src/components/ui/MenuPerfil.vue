<script setup>
import { computed, inject, onMounted, onUnmounted, ref, watch } from 'vue'
import { routeLocationKey } from 'vue-router'
import { useAuthStore } from '../../stores/auth'
import ThemePicker from './ThemePicker.vue'

defineProps({ destinoSalida: { type: String, default: '/login' } })
const auth = useAuthStore()
const route = inject(routeLocationKey, null), ajustes = ref(null), foto = ref('')
const claveFoto = computed(() => auth.usuario?.id ? `pasajes-foto-perfil-${auth.usuario.id}` : '')
function cargarFoto() { foto.value = claveFoto.value ? localStorage.getItem(claveFoto.value) || '' : '' }
watch(claveFoto, cargarFoto, { immediate:true })
onMounted(() => window.addEventListener('pasajes:foto-perfil', cargarFoto))
onUnmounted(() => window.removeEventListener('pasajes:foto-perfil', cargarFoto))
watch(() => route?.fullPath, cerrarAjustes)
function cerrarAjustes() {
  if (ajustes.value) ajustes.value.open = false
}
function cerrarConTeclado() {
  cerrarAjustes()
  ajustes.value?.querySelector('summary')?.focus()
}

function cerrarSesion() {
  cerrarAjustes()
  auth.logout()
}
function cerrarFuera(evento) {
  if (!ajustes.value?.contains(evento.target)) cerrarAjustes()
}
onMounted(() => document.addEventListener('pointerdown', cerrarFuera))
onUnmounted(() => document.removeEventListener('pointerdown', cerrarFuera))
</script>

<template>
<details ref="ajustes" class="ajustes" @keydown.esc.stop="cerrarConTeclado">
  <summary class="btn-secondary">
    <span class="avatar" aria-hidden="true"><img v-if="foto" :src="foto" alt=""><span v-else>{{ auth.usuario?.nombre?.charAt(0)?.toUpperCase() || 'U' }}</span></span>
    <span class="nombre-cuenta">{{ auth.usuario?.nombre || 'Mi cuenta' }}</span>
    <span aria-hidden="true">⌄</span>
  </summary>
  <section class="card opciones-ajustes" aria-label="Configuración de la cuenta">
    <div><strong>{{ auth.usuario?.nombre }}</strong><small>{{ auth.usuario?.correo }}</small></div>
    <ThemePicker etiqueta="Tema principal"/>
    <RouterLink class="btn-secondary" to="/configuracion/cuenta" @click="cerrarAjustes">Configuración de mi cuenta</RouterLink>
    <RouterLink v-if="auth.rolFront==='COOPERATIVA'" class="btn-secondary" to="/configuracion/cooperativa" @click="cerrarAjustes">Configuración de mi cooperativa</RouterLink>
    <RouterLink class="btn-quiet" :to="destinoSalida" @click="cerrarSesion">Cerrar sesión</RouterLink>
  </section>
</details>
</template>

<style scoped>
.ajustes { position:relative; }
.ajustes summary { list-style:none; padding:4px 10px; }
.ajustes summary::-webkit-details-marker { display:none; }
.ajustes .avatar { overflow:hidden; }
.ajustes img { width:100%; height:100%; object-fit:cover; }
.opciones-ajustes { position:absolute; z-index:25; inset-inline-end:0; top:calc(100% + 8px); width:min(300px, calc(100vw - 36px)); padding:16px; display:grid; gap:10px; overflow-wrap:anywhere; }
.opciones-ajustes small { display:block; color:var(--muted); }
.nombre-cuenta { max-width:160px; overflow:hidden; text-overflow:ellipsis; }
@media(max-width:480px) { .nombre-cuenta { max-width:90px; } }
</style>
