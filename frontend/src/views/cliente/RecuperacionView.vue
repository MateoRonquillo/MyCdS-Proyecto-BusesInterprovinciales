<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { request } from '../../services/http'

const route = useRoute()
const router = useRouter()
const restablecer = computed(() => route.name === 'restablecer-contrasena')
const token = computed(() => route.hash.slice(1))
const enlaceValido = computed(() => /^[A-Za-z0-9_-]{43}$/.test(token.value))
const correo = ref('')
const nueva = ref('')
const ocupado = ref(false)
const error = ref('')
const aviso = ref('')

async function enviar() {
  if (ocupado.value || (restablecer.value && !enlaceValido.value)) return
  ocupado.value = true
  error.value = aviso.value = ''
  try {
    if (restablecer.value) {
      await request('/auth/restablecer', { method:'POST', body:JSON.stringify({ token:token.value, nueva:nueva.value }) })
      nueva.value = ''
      await router.replace({ name:'login', query:{ restablecida:'1' } })
    } else {
      const respuesta = await request('/auth/recuperar', { method:'POST', body:JSON.stringify({ correo:correo.value }) })
      aviso.value = respuesta.mensaje
    }
  } catch (e) { error.value = e.message }
  finally { ocupado.value = false }
}
</script>

<template>
  <div class="auth-lienzo">
  <section class="recuperacion card card-body">
    <h1>{{ restablecer ? 'Crea una nueva contraseña' : 'Recupera tu contraseña' }}</h1>
    <p v-if="restablecer && !enlaceValido" role="alert">Este enlace no es válido.</p>
    <form v-else @submit.prevent="enviar">
      <label v-if="restablecer" class="form-field">Nueva contraseña
        <input v-model="nueva" required type="password" minlength="12" maxlength="128" autocomplete="new-password" :disabled="ocupado">
        <small>Usa entre 12 y 128 caracteres.</small>
      </label>
      <label v-else class="form-field">Correo de tu cuenta
        <input v-model.trim="correo" required type="email" maxlength="100" autocomplete="email" :disabled="ocupado">
      </label>
      <p v-if="error" class="alert error" role="alert">{{ error }}</p>
      <p v-if="aviso" class="alert success" role="status">{{ aviso }}</p>
      <button class="btn-primary" :disabled="ocupado">{{ restablecer ? 'Guardar contraseña' : 'Enviar enlace' }}</button>
    </form>
    <RouterLink v-if="restablecer" :to="{name:'recuperar-contrasena'}">Solicitar otro enlace</RouterLink>
    <RouterLink v-else :to="{name:'login'}">Volver a iniciar sesión</RouterLink>
  </section>
  </div>
</template>

<style scoped>
.recuperacion { width:min(440px, 100%); margin:0; border-radius:14px; box-shadow:var(--shadow-lift); animation:entrar .4s ease both; }
.recuperacion h1 { margin:0 0 18px; }
.recuperacion form { display:grid; gap:14px; margin-bottom:18px; }
.recuperacion form button { justify-self:start; }
</style>
