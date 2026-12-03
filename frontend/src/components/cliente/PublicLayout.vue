<script setup>
import MenuPerfil from '../ui/MenuPerfil.vue'
import Marca from '../ui/Marca.vue'
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore } from '../../stores/app'
import { useAuthStore } from '../../stores/auth'

const app = useAppStore()
const auth = useAuthStore()
const menuAbierto = ref(false)
const route = useRoute()
const botonMenu = ref(null)
watch(() => route.fullPath, () => { menuAbierto.value = false })
function cerrarMenu() {
  if (!menuAbierto.value) return
  menuAbierto.value = false
  botonMenu.value?.focus()
}
</script>

<template>
  <div class="layout-publico">
    <header class="site-header" @keydown.esc="cerrarMenu">
      <div class="header-inner">
        <div class="header-start">
          <RouterLink to="/" class="brand" @click="menuAbierto = false" :aria-label="`${app.nombre} - Inicio`">
            <img v-if="app.logo_url" class="brand-img" :src="app.logo_url" alt="" width="28" height="32">
            <Marca v-else />
            <span class="brand-text">{{ app.nombre }}</span>
          </RouterLink>
          <button ref="botonMenu" class="menu-toggle" type="button" :aria-expanded="menuAbierto" aria-controls="nav-publica" @click="menuAbierto = !menuAbierto">
            <span aria-hidden="true">☰</span> Menú
          </button>
        </div>
        <nav id="nav-publica" class="site-nav" :class="{ abierta: menuAbierto }" aria-label="Navegación principal">
          <div class="nav-pills">
            <RouterLink to="/" @click="menuAbierto = false">Inicio</RouterLink>
            <RouterLink to="/viajes" @click="menuAbierto = false">Buses</RouterLink>
            <RouterLink v-if="auth.estaAutenticado" to="/compras" @click="menuAbierto = false">Mis compras</RouterLink>
          </div>
        </nav>
        <div class="header-end">
          <RouterLink v-if="!auth.estaAutenticado" class="nav-ingresar" to="/login" @click="menuAbierto = false">Ingresar</RouterLink>
          <MenuPerfil v-else class="perfil-publico" destino-salida="/" @click="menuAbierto = false"/>
        </div>
      </div>
    </header>
    <div v-if="app.aviso_operativo" class="public-notice" role="status">
      <p class="page-container">{{ app.aviso_operativo }}</p>
    </div>
    <main id="contenido" class="public-main">
      <RouterView v-slot="{ Component }">
        <Transition name="vista" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </main>
    <footer class="site-footer">
      <div class="footer-inner">
        <div><strong>{{ app.nombre }}</strong><p>{{ app.descripcion_servicio }}</p></div>
        <div class="footer-links"><RouterLink to="/">Inicio</RouterLink><RouterLink to="/viajes">Buscar viajes</RouterLink></div>
      </div>
      <p v-if="app.soporte || app.redes_sociales" class="footer-inner">Soporte: {{ app.soporte }} · {{ app.redes_sociales }}</p>
      <div class="footer-bottom">Sistema de Gestión y Venta de Pasajes Interprovinciales del Ecuador · Proyecto académico</div>
    </footer>
  </div>
</template>

<style scoped>
.layout-publico { position: relative; --alto-cabecera: 72px; }
.site-header {
  position: sticky;
  top: 0;
  z-index: 20;
  background: #e7f4fc;
  border-bottom: 0;
  box-shadow: none;
}
.header-inner {
  height: var(--alto-cabecera);
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
}
.header-start, .header-end { display: flex; align-items: center; gap: 10px; min-width: 0; }
.header-end { justify-content: flex-end; }
.brand { gap: 8px; }
.brand-img { width: 28px; height: 32px; object-fit: contain; }
.brand-text { color: #2f7cf6; font-size: 20px; font-weight: 750; letter-spacing: -.045em; }
.site-nav { background: transparent; justify-content: center; }
.nav-pills {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 4px;
  background: #fff;
  border-radius: 999px;
  box-shadow: 0 1px 2px #0c3d660f;
}
.nav-pills a {
  color: #3d4d5c;
  padding: 8px 14px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 650;
  text-decoration: none;
}
.nav-pills a:hover { background: #f3f8fd; color: #16324a; }
.nav-pills a.router-link-exact-active { background: #e8f3ff; color: #1d4f91; }
.nav-ingresar { color: #16324a; font-size: 14px; font-weight: 700; text-decoration: none; padding: 8px 4px; }
.nav-ingresar:hover { color: #2f7cf6; }
.menu-toggle, .perfil-publico :deep(summary) {
  background: #fff;
  color: #16324a;
  border: 1px solid #d5e6f2;
  border-radius: 999px;
}
.perfil-publico :deep(summary:hover) { background: #f3f8fd; }
.public-notice { background: var(--warning-bg); color: var(--warning); border-bottom: 1px solid var(--border); }
.public-notice p { margin-block: 0; padding-block: 10px; text-align: center; overflow-wrap: anywhere; }
.perfil-publico { flex-shrink: 0; }
@media (max-width: 820px) {
  .layout-publico { --alto-cabecera: 64px; }
  .header-inner { grid-template-columns: 1fr auto; }
  .menu-toggle { display: inline-flex; align-items: center; gap: 5px; }
  .site-nav {
    display: none;
    position: absolute;
    inset: calc(100% - 8px) 16px auto;
    padding: 8px;
    background: #fff;
    border-radius: 16px;
    box-shadow: 0 12px 32px #0c3d6624;
  }
  .site-nav.abierta { display: block; }
  .nav-pills { flex-direction: column; align-items: stretch; box-shadow: none; padding: 0; }
  .header-end { grid-column: 2; }
}
@media (max-width: 540px) {
  .brand { flex-shrink: 1; min-width: 0; gap: 7px; }
  .brand-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .perfil-publico :deep(.nombre-cuenta) {
    position: absolute;
    width: 1px;
    height: 1px;
    clip-path: inset(50%);
    overflow: hidden;
  }
}
</style>