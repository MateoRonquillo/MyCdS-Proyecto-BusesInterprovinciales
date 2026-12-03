<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../../stores/auth'
import AppIcon from '../../components/ui/AppIcon.vue'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const correo = ref('')
const password = ref('')
const verClave = ref(false)
const cargando = ref(false)
const error = ref('')

async function enviar() {
  error.value = ''
  if (!correo.value.trim() || !password.value) {
    error.value = 'Ingresa tu correo y tu contraseña.'
    return
  }
  cargando.value = true
  try {
    await auth.login(correo.value.trim(), password.value)
    router.push(route.query.redirect || auth.rutaInicio)
  } catch (e) {
    error.value = e.message
  } finally {
    cargando.value = false
  }
}
</script>

<template>
  <section class="login-pagina auth-lienzo">
    <form class="login-tarjeta card" @submit.prevent="enviar" novalidate>
      <span class="login-icono" aria-hidden="true"><AppIcon name="ticket" :size="18" /></span>
      <p v-if="route.query.sesion === 'expirada'" class="information-note" role="status">Tu sesión expiró. Ingresa nuevamente para continuar.</p>
      <p v-if="route.query.restablecida === '1'" class="information-note" role="status">Contraseña actualizada. Ya puedes iniciar sesión.</p>
      <h1>Iniciar sesión</h1>
      <p class="login-sub">Ingresa para comprar y gestionar tus pasajes.</p>

      <p v-if="error" class="login-error" role="alert">{{ error }}</p>

      <label for="correo">Correo electrónico</label>
      <input
        id="correo"
        v-model="correo"
        type="email"
        autocomplete="email"
        placeholder="tucorreo@ejemplo.com"
        :disabled="cargando"
      />

      <div class="login-label-row">
        <label for="password">Contraseña</label>
        <RouterLink :to="{name:'recuperar-contrasena'}">¿Olvidaste tu contraseña?</RouterLink>
      </div>
      <div class="campo-clave">
        <input
          id="password"
          v-model="password"
          :type="verClave ? 'text' : 'password'"
          autocomplete="current-password"
          placeholder="Tu contraseña"
          :disabled="cargando"
        />
        <button type="button" class="ver-clave" @click="verClave = !verClave">
          {{ verClave ? 'Ocultar' : 'Ver' }}
        </button>
      </div>

      <button class="login-boton" type="submit" :disabled="cargando">
        {{ cargando ? 'Ingresando…' : 'Ingresar' }}
      </button>
    <p>¿Aún no tienes cuenta? <RouterLink to="/registro">Regístrate</RouterLink></p>
      </form>
  </section>
</template>

<style scoped>
.login-pagina { width: 100%; }
.login-tarjeta {
  width: min(420px, 100%);
  background: var(--surface);
  border-radius: 14px;
  padding: 28px 26px;
  box-shadow: var(--shadow-lift);
  animation: entrar .4s ease both;
}
.login-icono {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  margin-bottom: 14px;
  border-radius: 8px;
  background: var(--text);
  color: var(--canvas);
  font-size: 18px;
  font-weight: 650;
}
h1 {
  margin-bottom: 4px;
  color: var(--text);
  font-size: 24px;
  font-weight: 600;
  letter-spacing: -.04em;
}
.login-sub {
  color: var(--muted);
  margin-bottom: 18px;
  font-size: 13px;
}
.login-label-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
}
.login-label-row a { font-size: 12px; color: var(--accent); text-decoration: none; font-weight: 600; }
label {
  display: block;
  font-weight: 600;
  font-size: 12px;
  margin: 14px 0 6px;
}
.login-label-row label { margin: 0; }
input {
  width: 100%;
  min-height: 38px;
  padding: 8px 12px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--surface);
  color: var(--text);
}
input:focus {
  outline: none;
  border-color: color-mix(in srgb, var(--accent) 55%, var(--border));
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 18%, transparent);
}
.campo-clave {
  position: relative;
}
.campo-clave input {
  padding-right: 76px;
}
.ver-clave {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  border: 0;
  background: none;
  color: var(--accent);
  font-weight: 600;
  font-size: 13px;
}
.login-boton {
  width: 100%;
  margin-top: 24px;
  padding: 13px;
  border: 0;
  border-radius: 6px;
  background: var(--brand);
  color: var(--canvas);
  font-weight: 700;
}
.login-boton:hover:not(:disabled) {
  background: var(--brand-hover);
}
.login-boton:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.login-tarjeta > p:last-child { margin: 16px 0 0; text-align: center; font-size: 13px; color: var(--muted); }
.login-tarjeta > p:last-child a { color: var(--accent); font-weight: 600; text-decoration: none; }
.login-error {
  background: var(--danger-bg);
  color: var(--danger);
  border: 1px solid var(--border);
  padding: 10px 12px;
  border-radius: 10px;
  font-size: 14px;
  margin-bottom: 4px;
}
</style>
