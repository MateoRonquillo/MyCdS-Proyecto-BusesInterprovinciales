<script setup>
import { ref, useId } from 'vue'
import AppIcon from './AppIcon.vue'

const props = defineProps({ modelValue:String, etiqueta:String, webp:Boolean, amplia:Boolean })
const emit = defineEmits(['update:modelValue', 'leyendo'])
const id = useId()
const error = ref('')
const nombre = ref('')
const leyendo = ref(false)
const formatos = ['image/png', 'image/jpeg', ...(props.webp ? ['image/webp'] : [])]

async function seleccionar(evento) {
  const archivo = evento.target.files?.[0]
  evento.target.value = ''
  if (!archivo || leyendo.value) return
  error.value = ''
  if (!formatos.includes(archivo.type) || archivo.size > 500_000 || !archivo.size) {
    error.value = 'Selecciona una imagen de los formatos indicados y de hasta 500 KB.'
    return
  }
  leyendo.value = true
  emit('leyendo', true)
  try {
    const datos = await new Promise((resolve, reject) => {
      const lector = new FileReader()
      lector.onload = () => resolve(lector.result)
      lector.onerror = reject
      lector.readAsDataURL(archivo)
    })
    const imagen = new Image()
    imagen.src = datos
    await imagen.decode()
    if (imagen.naturalWidth * imagen.naturalHeight > 16_000_000) throw new Error()
    nombre.value = archivo.name
    emit('update:modelValue', datos)
  } catch { error.value = 'No se pudo abrir la imagen o sus dimensiones son demasiado grandes.' }
  finally {
    leyendo.value = false
    emit('leyendo', false)
  }
}

function quitar() {
  nombre.value = ''
  error.value = ''
  emit('update:modelValue', null)
}
</script>

<template>
  <div class="selector-imagen" :class="{ amplia }">
    <img v-if="modelValue" :src="modelValue" :alt="`Vista previa: ${etiqueta}`" referrerpolicy="no-referrer">
    <span v-else class="sin-imagen" aria-hidden="true"><AppIcon name="overview" :size="22"/></span>
    <div class="archivo">
      <strong>{{ etiqueta }}</strong>
      <small>{{ nombre || (modelValue ? 'Imagen actual' : 'Sin imagen seleccionada') }}</small>
      <div class="acciones-imagen">
        <label class="btn-secondary elegir">
          <input :id="id" class="sr-only" type="file" :accept="formatos.join(',')" :aria-label="`Seleccionar imagen: ${etiqueta}`" :aria-describedby="`${id}-ayuda`" :disabled="leyendo" @change="seleccionar">
          <AppIcon name="overview" :size="16"/> {{ leyendo ? 'Cargando…' : modelValue ? 'Cambiar imagen' : 'Adjuntar imagen' }}
        </label>
        <button v-if="modelValue" class="btn-quiet" type="button" :disabled="leyendo" @click="quitar">Quitar</button>
      </div>
      <small :id="`${id}-ayuda`">PNG, JPG{{ webp ? ' o WebP' : '' }} · hasta 500 KB</small>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    </div>
  </div>
</template>

<style scoped>
.selector-imagen { display:flex; flex-wrap:wrap; align-items:center; gap:14px; border:1px dashed var(--border); border-radius:12px; background:var(--surface-soft); padding:14px; }
.selector-imagen img,.sin-imagen { width:64px; height:64px; object-fit:contain; border-radius:8px; background:var(--surface); }
.sin-imagen { display:grid; place-items:center; color:var(--brand); }
.archivo { min-width:0; flex:1; overflow-wrap:anywhere; }
.archivo small { display:block; color:var(--muted); }
.acciones-imagen { display:flex; flex-wrap:wrap; gap:6px; margin:8px 0; }
.elegir:focus-within { outline:3px solid var(--brand); outline-offset:3px; }
.amplia { display:grid; }
.amplia img,.amplia .sin-imagen { width:100%; height:auto; aspect-ratio:16/10; }
</style>
