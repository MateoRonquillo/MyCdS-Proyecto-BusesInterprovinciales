<script setup>
import { computed, onMounted, ref } from 'vue'
import PanelLayout from '../../components/panel/PanelLayout.vue'
import SelectorImagen from '../../components/ui/SelectorImagen.vue'
import AppIcon from '../../components/ui/AppIcon.vue'
import { IDENTIDAD_INICIAL, useAppStore } from '../../stores/app'
import { request } from '../../services/http'
const app = useAppStore()
const guardado = ref({ ...IDENTIDAD_INICIAL }), borrador = ref({ ...IDENTIDAD_INICIAL })
const cargando = ref(true), listo = ref(false), ocupado = ref(false), leyendo = ref(false), error = ref(''), aviso = ref('')
const pendiente = computed(() => JSON.stringify(borrador.value) !== JSON.stringify(guardado.value))
const paletas = [{ nombre: 'Océano', color: '#146d83' }, { nombre: 'Bosque', color: '#185a4d' }, { nombre: 'Andes', color: '#634697' }, { nombre: 'Terracota', color: '#a74728' }]
const textos = [
  { campo: 'titulo_inicio', etiqueta: 'Título de inicio', max: 100, requerido: true },
  { campo: 'subtitulo_inicio', etiqueta: 'Presentación de inicio', max: 250, area: true },
  { campo: 'descripcion_servicio', etiqueta: 'Descripción al pie de página', max: 200, area: true },
  { campo: 'soporte', etiqueta: 'Contacto de soporte', max: 150 },
  { campo: 'redes_sociales', etiqueta: 'Redes sociales', max: 500 },
  { campo: 'aviso_operativo', etiqueta: 'Aviso operativo público', max: 280, area: true },
]
function seleccionar(datos) { return Object.fromEntries(Object.keys(IDENTIDAD_INICIAL).map(key => [key, datos[key] ?? IDENTIDAD_INICIAL[key]])) }
async function cargar() {
  cargando.value = true; error.value = ''; aviso.value = ''
  try {
    guardado.value = seleccionar(await request('/configuracion'))
    borrador.value = { ...guardado.value }; listo.value = true
  } catch (e) { error.value = e.message; listo.value = false }
  finally { cargando.value = false }
}
function restablecer() { borrador.value = { ...guardado.value }; aviso.value = ''; error.value = '' }
async function guardar() {
  if (!listo.value || ocupado.value || leyendo.value || !pendiente.value) return
  ocupado.value = true; error.value = ''; aviso.value = ''
  try {
    const datos = seleccionar(await request('/configuracion', { method: 'PUT', body: JSON.stringify(borrador.value) }))
    guardado.value = datos; borrador.value = { ...datos }; app.aplicar(datos)
    aviso.value = 'Identidad guardada. Los cambios ya se muestran en la aplicación.'
  } catch (e) { error.value = e.message }
  finally { ocupado.value = false }
}
onMounted(cargar)
</script>
<template>
  <PanelLayout titulo="Identidad del servicio" descripcion="Dale voz e imagen a tu servicio y comprueba cómo lo verá el pasajero." etiqueta="Personalización">
    <div v-if="error" class="alert error" role="alert">{{ error }} <button v-if="!listo" class="btn-secondary" @click="cargar">Volver a cargar</button></div>
    <div v-if="aviso" class="alert success" role="status">{{ aviso }}</div>
    <p v-if="cargando" class="loading-state" role="status">Cargando identidad…</p>
    <div v-else-if="listo" class="identity-grid">
      <form class="card" @submit.prevent="guardar">
        <div class="card-heading"><div><h2>Tu marca</h2><p>Los cambios se publican al guardar.</p></div><span class="status-badge" :class="pendiente?'pending':'success'">{{ pendiente?'Cambios sin guardar':'Al día' }}</span></div>
        <fieldset class="card-body identity-fields" :disabled="ocupado">
          <label class="form-field">Nombre del servicio<input v-model.trim="borrador.nombre" required minlength="2" maxlength="100"></label>
          <SelectorImagen v-model="borrador.logo_url" etiqueta="Logo del servicio" @leyendo="leyendo=$event"/>
          <div><label class="form-field">Color principal<input v-model="borrador.color_principal" type="color" required></label><div class="palette" role="group" aria-label="Paletas de color"><button v-for="p in paletas" :key="p.color" type="button" :style="{background:p.color}" :aria-label="p.nombre" :aria-pressed="borrador.color_principal===p.color" @click="borrador.color_principal=p.color"><AppIcon v-if="borrador.color_principal===p.color" name="check" :size="18"/></button></div></div>
          <h2>Mensajes y contacto</h2>
          <label v-for="t in textos" :key="t.campo" class="form-field">{{ t.etiqueta }}
            <textarea v-if="t.area" v-model="borrador[t.campo]" :maxlength="t.max" rows="3"/>
            <input v-else v-model="borrador[t.campo]" :required="t.requerido" :minlength="t.requerido?2:undefined" :maxlength="t.max">
            <small>{{ borrador[t.campo].length }} / {{ t.max }}</small>
          </label>
        </fieldset>
        <div class="identity-actions"><button class="btn-secondary" type="button" :disabled="ocupado||leyendo||!pendiente" @click="restablecer">Descartar cambios</button><button class="btn-primary" :disabled="ocupado||leyendo||!pendiente">{{ ocupado?'Guardando…':'Guardar identidad' }}</button></div>
      </form>
      <aside class="identity-preview card" aria-label="Vista previa de identidad">
        <div class="card-heading"><div><h2>Así lo verá el pasajero</h2><p>Vista previa en vivo</p></div><AppIcon name="overview"/></div>
        <div class="preview-header" :style="{background:borrador.color_principal}"><img v-if="borrador.logo_url" :src="borrador.logo_url" alt="Logo en vista previa"><AppIcon v-else name="bus" :size="28"/><strong>{{ borrador.nombre }}</strong></div>
        <p v-if="borrador.aviso_operativo" class="preview-notice">{{ borrador.aviso_operativo }}</p>
        <div class="preview-hero"><span class="eyebrow-label">Tu próximo destino</span><h2>{{ borrador.titulo_inicio }}</h2><p>{{ borrador.subtitulo_inicio }}</p><span class="preview-search">Origen → Destino · Fecha</span></div>
        <div class="preview-footer"><strong>{{ borrador.nombre }}</strong><p>{{ borrador.descripcion_servicio }}</p><p v-if="borrador.soporte">Soporte: {{ borrador.soporte }}</p><p>{{ borrador.redes_sociales }}</p></div>
        <p class="preview-help muted small">El color se adapta a los temas claro y oscuro para mantener la legibilidad.</p>
      </aside>
    </div>
  </PanelLayout>
</template>
<style scoped>
.identity-grid{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:24px;align-items:start}.identity-fields{border:0;margin:0;display:grid;gap:20px;min-width:0}.identity-fields h2{font-size:17px;margin:10px 0 0}.identity-actions{display:flex;justify-content:flex-end;gap:10px;flex-wrap:wrap;padding:20px;border-top:1px solid var(--border)}.palette{display:flex;gap:10px;margin-top:12px}.palette button{border:2px solid transparent;border-radius:50%;width:36px;height:36px;color:white;display:grid;place-items:center}.palette button[aria-pressed=true]{outline:2px solid var(--text);outline-offset:3px}.identity-preview{position:sticky;top:20px;overflow:hidden}.preview-header{padding:24px;display:flex;gap:12px;align-items:center;color:white;text-shadow:0 1px 3px #000}.preview-header img{width:42px;height:42px;object-fit:contain;background:white;border-radius:8px}.preview-hero{padding:32px;background:var(--surface-soft)}.preview-hero h2{font-size:28px;line-height:1.2;letter-spacing:-.04em;overflow-wrap:anywhere}.preview-hero p,.preview-footer p{font-size:12px;line-height:1.8;overflow-wrap:anywhere}.preview-search{display:block;padding:15px;margin-top:24px;border:1px solid var(--border);background:var(--surface);border-radius:8px;font-size:12px;color:var(--muted)}.preview-notice{padding:12px 20px;margin:0;background:var(--warning-bg);color:var(--warning);font-size:12px;overflow-wrap:anywhere}.preview-footer{padding:24px;border-top:1px solid var(--border)}.preview-help{padding:0 24px 24px}.preview-header strong{overflow-wrap:anywhere}@media(max-width:1050px){.identity-grid{grid-template-columns:1fr}.identity-preview{position:static}}@media(max-width:480px){.identity-actions>button{width:100%}}
</style>
