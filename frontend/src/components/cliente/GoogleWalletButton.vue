<script setup>
import { ref } from 'vue'
import { request } from '../../services/http'
import botonWallet from '../../assets/google-wallet/agregar.svg'

const props = defineProps({ reservaId: { type: Number, required: true }, disabled: Boolean })
const preparando = ref(false), error = ref(''), enlace = ref('')

async function preparar() {
  if (preparando.value || props.disabled) return
  preparando.value = true
  error.value = ''
  enlace.value = ''
  try {
    const { url } = await request(`/boletos/${props.reservaId}/wallet/google`, { method: 'POST' })
    if (!/^https:\/\/pay\.google\.com\/gp\/v\/save\/[A-Za-z0-9_.-]+$/.test(url || '')) {
      throw new Error('No se pudo abrir Google Wallet. Intenta nuevamente.')
    }
    enlace.value = url
  } catch (e) { error.value = e.message }
  finally { preparando.value = false }
}
</script>

<template>
  <div class="wallet-action">
    <a v-if="enlace" :href="enlace" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer" class="wallet-button" aria-label="Continuar en Google Wallet">
      <img :src="botonWallet" alt="Agregar a Google Wallet" width="239" height="55">
    </a>
    <button v-else type="button" class="wallet-button" :disabled="disabled || preparando" :aria-busy="preparando" aria-label="Agregar a Google Wallet" @click="preparar">
      <img :src="botonWallet" alt="" width="239" height="55">
    </button>
    <span v-if="preparando" class="small muted" role="status">Preparando boleto…</span>
    <span v-if="enlace" class="small muted" role="status">Boleto listo. Continúa en Google Wallet para guardarlo.</span>
    <button v-if="enlace" type="button" class="btn-quiet" :disabled="disabled || preparando" @click="preparar">Volver a preparar enlace</button>
    <span v-if="error" class="wallet-error" role="alert">{{ error }}</span>
  </div>
</template>

<style scoped>
.wallet-action { display: grid; gap: 8px; max-width: 260px; min-width: 0; padding: 8px; white-space: normal; }
.wallet-button { display: inline-flex; width: fit-content; padding: 0; border: 0; background: transparent; cursor: pointer; border-radius: 6px; }
.wallet-button img { display: block; width: 239px; height: 55px; }
.wallet-button:disabled { opacity: .55; cursor: wait; }
.wallet-button:focus-visible { outline: 2px solid var(--brand); outline-offset: 3px; }
.wallet-error { color: var(--danger, #b42318); font-size: 12px; }
</style>
