<script setup>
import ThemePicker from '../ui/ThemePicker.vue'
import MenuPerfil from '../ui/MenuPerfil.vue'
import AppIcon from '../ui/AppIcon.vue'
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore } from '../../stores/app'
import { useAuthStore } from '../../stores/auth'

const app = useAppStore()
const auth = useAuthStore()
const menuAbierto = ref(false)
const route = useRoute()
const cabeceraIntegrada = computed(() => route.name === 'inicio' && !app.aviso_operativo)
const botonMenu = ref(null)
watch(() => route.fullPath, () => { menuAbierto.value = false })
function cerrarMenu() {
  if (!menuAbierto.value) return
  menuAbierto.value = false
  botonMenu.value?.focus()
}
</script>

<template>
  <div class="layout-publico" :class="{ 'cabecera-integrada':cabeceraIntegrada }" :style="{ '--color-primary': app.color_principal }">
    <header class="site-header" @keydown.esc="cerrarMenu">
      <div class="header-inner">
        <RouterLink to="/" class="brand" @click="menuAbierto = false" :aria-label="`${app.nombre} - Inicio`">
          <img v-if="app.logo_url" :src="app.logo_url" alt="" width="44" height="44"><span v-else class="brand-symbol" aria-hidden="true"><AppIcon name="bus" :size="23" /></span>
          <span class="brand-text">{{ app.nombre }}</span>
        </RouterLink>
        <button ref="botonMenu" class="menu-toggle" type="button" :aria-expanded="menuAbierto" aria-controls="nav-publica" @click="menuAbierto = !menuAbierto">
          <span aria-hidden="true">☰</span> Menú
        </button>
        <ThemePicker v-if="!auth.estaAutenticado"/>
        <nav id="nav-publica" class="site-nav" :class="{ abierta: menuAbierto }" aria-label="Navegación principal">
          <RouterLink to="/" @click="menuAbierto = false">Inicio</RouterLink>
          <RouterLink to="/viajes" @click="menuAbierto = false">Buscar viajes</RouterLink>

          <template v-if="auth.estaAutenticado">
            <RouterLink to="/compras" @click="menuAbierto = false">Mis compras</RouterLink>
          </template>
          <RouterLink v-else class="nav-cta" to="/login" @click="menuAbierto = false">Ingresar</RouterLink>
        </nav>
        <MenuPerfil v-if="auth.estaAutenticado" class="perfil-publico" destino-salida="/" @click="menuAbierto = false"/>
      </div>
    </header>
    <div v-if="app.aviso_operativo" class="public-notice" role="status">
      <p class="page-container">{{ app.aviso_operativo }}</p>
    </div>
    <main id="contenido" class="public-main"><RouterView /></main>
    <footer class="site-footer">
      <div class="footer-inner">
        <div><strong>{{ app.nombre }}</strong><p>Una mejor forma de planificar tus viajes por Ecuador.</p></div>
        <div class="footer-links"><RouterLink to="/">Inicio</RouterLink><RouterLink to="/viajes">Buscar viajes</RouterLink></div>
      </div>
      <p v-if="app.soporte || app.redes_sociales" class="footer-inner">Soporte: {{ app.soporte }} · {{ app.redes_sociales }}</p>
      <div class="footer-bottom">Sistema de Gestión y Venta de Pasajes Interprovinciales del Ecuador · Proyecto académico</div>
    </footer>
  </div>
</template>

<style scoped>
.layout-publico { position:relative; --alto-cabecera:82px; }
.site-header { background:linear-gradient(108deg,#102b3a,#174c55); border-bottom:1px solid #ffffff26; box-shadow:none; }
.header-inner { height:var(--alto-cabecera); }
.cabecera-integrada .site-header { position:absolute; inset:0 0 auto; background:#102a39c4; }
.cabecera-integrada .public-main { --espacio-cabecera:var(--alto-cabecera); }
.brand-symbol { background:#bfe2d6; color:#123b42; }
.brand-text { color:#fff; }
.site-nav { background:transparent; }
.site-nav a:not(.nav-cta) { color:#f7fbff; padding-block:8px; text-underline-offset:6px; }
.site-nav a:not(.nav-cta):is(:hover,.router-link-exact-active) { text-decoration:underline; }
.site-nav .nav-cta { background:#d7f1e8; color:#143a40; }
.site-nav .nav-cta:hover { background:#bfe2d6; color:#143a40; }
.menu-toggle,.header-inner > :deep(.theme-picker select),.perfil-publico :deep(summary) {
  background:#163d4a; color:#fff; border:1px solid #ffffff55;
}
.perfil-publico :deep(summary:hover) { background:#245663; }
.header-inner > :deep(.theme-picker) { color:#f7fbff; }
.header-inner :is(a,button,select):focus-visible { outline:2px solid #a9e8d0; outline-offset:3px; }
@media(max-width:820px) {
  .layout-publico { --alto-cabecera:72px; }
  .menu-toggle { display:inline-flex; align-items:center; gap:5px; }
  .site-nav { display:none; position:absolute; inset:100% 0 auto; padding:12px 22px 18px; flex-direction:column; align-items:stretch; gap:6px; background:#153b48; }
  .site-nav.abierta { display:flex; }
  .header-inner > :deep(.theme-picker span) { display:none; }
}
.public-notice { background: var(--warning-bg); color: var(--warning); border-bottom: 1px solid var(--border); }
.public-notice p { margin-block: 0; padding-block: 10px; text-align: center; overflow-wrap: anywhere; }
.public-main :deep(.page-heading) {
  padding: clamp(18px, 4vw, 34px);
  border-radius: 18px;
  background: var(--brand-soft);
}
.public-main :deep(.page-heading h1) { font-weight: 700; letter-spacing: -.045em; }
.perfil-publico { flex-shrink: 0; }
@media(max-width: 540px) {
  .brand { flex-shrink:1; min-width:0; gap:7px; }
  .brand-text { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .perfil-publico :deep(.nombre-cuenta) {
    position: absolute;
    width: 1px;
    height: 1px;
    clip-path: inset(50%);
    overflow: hidden;
  }
}
</style>