<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import PanelLayout from '../../components/panel/PanelLayout.vue'
import CuentaSidebar from '../../components/panel/CuentaSidebar.vue'
import SelectorImagen from '../../components/ui/SelectorImagen.vue'
import { useAuthStore } from '../../stores/auth'
import { request } from '../../services/http'

const auth = useAuthStore()
const route = useRoute()
const secciones = [
  { id:'personal', titulo:'Configuración personal', icono:'settings', descripcion:'Actualiza tu nombre visible y tu foto de perfil.' },
  { id:'legal', titulo:'Información legal', icono:'ticket', descripcion:'Consulta el documento asociado a tu cuenta.' },
  { id:'contacto', titulo:'Vías de contacto', icono:'route', descripcion:'Consulta o cambia el correo con el que inicias sesión.' },
  { id:'seguridad', titulo:'Seguridad', icono:'logout', descripcion:'Cambia tu contraseña o gestiona la sesión de este navegador.' },
].map(seccion => ({ ...seccion, ruta:{name:'configuracion-cuenta',params:{seccion:seccion.id==='personal'?'':seccion.id}} }))
const seccion = computed(() => secciones.find(item => item.id===route.params.seccion) || secciones[0])
const contenidoCuenta = ref(null)
watch(() => seccion.value.id, async () => {
  await nextTick()
  contenidoCuenta.value?.focus()
})
const nombre = ref(auth.usuario?.nombre || '')
const claveFoto = computed(() => auth.usuario?.id ? `pasajes-foto-perfil-${auth.usuario.id}` : '')
const foto = ref(claveFoto.value ? localStorage.getItem(claveFoto.value) || '' : '')
const fotoPendiente = ref(foto.value)
const leyendoFoto = ref(false)
const errorFoto = ref('')
const error = ref('')
const aviso = ref('')
const ocupado = ref(false)
const correoNuevo = ref('')
const claveCorreo = ref('')
const mensajeCorreo = ref('')
const errorCorreo = ref('')
const guardandoCorreo = ref(false)

watch(() => seccion.value.id, () => {
  correoNuevo.value = claveCorreo.value = ''
  mensajeCorreo.value = errorCorreo.value = ''
})

async function cambiarCorreo() {
  if (guardandoCorreo.value) return
  errorCorreo.value = mensajeCorreo.value = ''
  guardandoCorreo.value = true
  const token = auth.token
  try {
    const usuario = await request('/auth/me/correo', {
      method:'PUT', body:JSON.stringify({ correo:correoNuevo.value, actual:claveCorreo.value }),
    })
    if (token !== auth.token) return
    auth.actualizarUsuario(usuario)
    if (seccion.value.id !== 'contacto') return
    correoNuevo.value = ''
    mensajeCorreo.value = 'Correo actualizado. Usa la nueva dirección para iniciar sesión.'
  } catch (e) {
    if (seccion.value.id === 'contacto') errorCorreo.value = e.message
  } finally {
    claveCorreo.value = ''
    guardandoCorreo.value = false
  }
}
const contrasenaActual = ref('')
const contrasenaNueva = ref('')
const errorContrasena = ref('')
const avisoContrasena = ref('')
const cambiandoContrasena = ref(false)
let intentoContrasena = 0

watch(() => seccion.value.id, () => {
  intentoContrasena++
  contrasenaActual.value = contrasenaNueva.value = ''
  errorContrasena.value = avisoContrasena.value = ''
  cambiandoContrasena.value = false
})

async function cambiarContrasena() {
  if (cambiandoContrasena.value) return
  const intento = ++intentoContrasena
  const actual = contrasenaActual.value
  const nueva = contrasenaNueva.value
  errorContrasena.value = avisoContrasena.value = ''
  if (!nueva.trim() || nueva === actual) {
    errorContrasena.value = 'Escribe una contraseña nueva distinta de la actual.'
    return
  }
  cambiandoContrasena.value = true
  try {
    await request('/auth/me/contrasena', { method:'PUT', body:JSON.stringify({ actual, nueva }) })
    if (intento !== intentoContrasena) return
    contrasenaActual.value = contrasenaNueva.value = ''
    avisoContrasena.value = 'Contraseña actualizada.'
  } catch (e) {
    if (intento === intentoContrasena) errorContrasena.value = e.message
  } finally {
    if (intento === intentoContrasena) cambiandoContrasena.value = false
  }
}

async function guardar() {
  if (ocupado.value) return
  aviso.value = ''
  error.value = ''
  if (nombre.value.length < 2) {
    error.value = 'Escribe un nombre de al menos dos caracteres.'
    return
  }
  ocupado.value = true
  const token = auth.token
  try {
    const usuario = await request('/auth/me', { method:'PATCH', body:JSON.stringify({ nombre:nombre.value }) })
    if (auth.token !== token) return
    auth.actualizarUsuario(usuario)
    aviso.value = 'Nombre actualizado.'
  } catch (e) { error.value = e.message }
  finally { ocupado.value = false }
}

function guardarFoto(valor) {
  errorFoto.value = ''
  try {
    if (valor) localStorage.setItem(claveFoto.value, valor)
    else localStorage.removeItem(claveFoto.value)
    foto.value = valor
    window.dispatchEvent(new Event('pasajes:foto-perfil'))
  } catch { errorFoto.value = 'No se pudo guardar la foto en este navegador.' }
}

</script>

<template>
  <PanelLayout :titulo="seccion.titulo" :descripcion="seccion.descripcion" etiqueta="Mi cuenta">
    <template #navegacion="{ abierta, cerrar }">
      <CuentaSidebar :abierta="abierta" :secciones="secciones" @cerrar="cerrar"/>
    </template>
    <div ref="contenidoCuenta" tabindex="-1" class="cuenta-panel" :aria-label="seccion.titulo" role="region">
      <template v-if="seccion.id==='personal'">
      <section class="card card-body perfil">
        <span class="avatar foto" aria-hidden="true"><img v-if="foto" :src="foto" alt=""><span v-else>{{ auth.usuario?.nombre?.charAt(0)?.toUpperCase() }}</span></span>
        <div><h2>{{ auth.usuario?.nombre }}</h2><p class="muted">{{ auth.usuario?.correo }}</p></div>
      </section>
      <form class="card card-body seccion" @submit.prevent="guardar">
        <h2>Información personal</h2>
        <label class="form-field">Nombre visible<input v-model.trim="nombre" autocomplete="name" required maxlength="100"></label>
        <p v-if="error" class="alert error" role="alert">{{ error }}</p>
        <p v-if="aviso" class="alert success" role="status">{{ aviso }}</p>
        <div><button class="btn-primary" :disabled="ocupado || nombre===auth.usuario?.nombre">Guardar nombre</button></div>
      </form>
      <section v-if="claveFoto" class="card card-body seccion">
        <h2>Foto de perfil</h2>
        <SelectorImagen v-model="fotoPendiente" etiqueta="Foto de perfil" webp @leyendo="leyendoFoto=$event"/>
        <p class="muted">La foto se guarda en este navegador.</p>
        <p v-if="errorFoto" class="form-error" role="alert">{{ errorFoto }}</p>
        <div><button class="btn-primary" type="button" :disabled="leyendoFoto || (fotoPendiente || '') === foto" @click="guardarFoto(fotoPendiente || '')">Guardar foto</button></div>
      </section>
      </template>
      <section v-else-if="seccion.id==='legal'" class="card card-body seccion">
        <h2>Documento de identidad</h2>
        <dl class="detail-list"><div><dt>Cédula registrada</dt><dd>{{ auth.usuario?.cedula || 'Sin documento asociado' }}</dd></div></dl>
      </section>
      <form v-else-if="seccion.id==='contacto'" class="card card-body seccion" @submit.prevent="cambiarCorreo">
        <h2>Correo de acceso</h2>
        <p class="dato-cuenta">{{ auth.usuario?.correo }}</p>
        <p v-if="auth.usuario?.correo?.endsWith('.invalid')" class="muted">Esta dirección identifica tu cuenta institucional y sirve para iniciar sesión.</p>
        <label class="form-field">Nuevo correo
          <input v-model.trim="correoNuevo" type="email" autocomplete="email" required maxlength="100" :disabled="guardandoCorreo">
        </label>
        <label class="form-field">Contraseña actual
          <input v-model="claveCorreo" type="password" autocomplete="current-password" required maxlength="1024" :disabled="guardandoCorreo">
        </label>
        <p v-if="errorCorreo" class="alert error" role="alert">{{ errorCorreo }}</p>
        <p v-if="mensajeCorreo" class="alert success" role="status">{{ mensajeCorreo }}</p>
        <div><button class="btn-primary" :disabled="guardandoCorreo || !correoNuevo || correoNuevo.toLowerCase()===auth.usuario?.correo?.toLowerCase()">Guardar correo</button></div>
      </form>
      <template v-else>
      <form class="card card-body seccion" @submit.prevent="cambiarContrasena">
        <h2>Cambiar contraseña</h2>
        <label class="form-field">Contraseña actual
          <input v-model="contrasenaActual" type="password" autocomplete="current-password" required maxlength="1024" :disabled="cambiandoContrasena">
        </label>
        <label class="form-field">Nueva contraseña
          <input v-model="contrasenaNueva" type="password" autocomplete="new-password" required minlength="12" maxlength="128" :disabled="cambiandoContrasena">
          <small>Usa entre 12 y 128 caracteres.</small>
        </label>
        <p v-if="errorContrasena" class="alert error" role="alert">{{ errorContrasena }}</p>
        <p v-if="avisoContrasena" class="alert success" role="status">{{ avisoContrasena }}</p>
        <div><button class="btn-primary" :disabled="cambiandoContrasena">{{ cambiandoContrasena ? 'Guardando…' : 'Cambiar contraseña' }}</button></div>
      </form>
      <section class="card card-body seccion">
        <h2>Sesión actual</h2>
        <p class="muted">Cierra tu sesión si terminaste de usar este navegador.</p>
        <div><RouterLink class="btn-secondary" to="/login" @click="auth.logout()">Cerrar sesión</RouterLink></div>
      </section>
      </template>
    </div>
  </PanelLayout>
</template>

<style scoped>
.cuenta-panel { display:grid; max-width:820px; gap:16px; }
.perfil { display:flex; align-items:center; flex-wrap:wrap; gap:14px; overflow-wrap:anywhere; }
.perfil p, h2 { margin:0; }
h2 { font-size:17px; }
.seccion { display:grid; gap:14px; }
.seccion p { margin:0; }
.dato-cuenta { overflow-wrap:anywhere; }
.foto { width:64px; height:64px; overflow:hidden; font-size:22px; }
.foto img { width:100%; height:100%; object-fit:cover; }
</style>
