import { onBeforeUnmount, onMounted, ref } from 'vue'

// Media belongs to this session, including when the permission prompt resolves late.
export function useLectorQr(video, alLeer, alError) {
  const activo = ref(false), iniciando = ref(false), orientacion = ref('environment')
  let sesion = 0, stream, controles
  function detener() {
    sesion++
    controles?.stop(); controles = undefined
    stream?.getTracks().forEach(track => track.stop()); stream = undefined
    if (video.value) video.value.srcObject = null
    activo.value = false; iniciando.value = false
  }
  async function iniciar() {
    detener()
    const intento = sesion
    iniciando.value = true
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('Abre esta página con HTTPS para usar la cámara del teléfono.')
      const { BrowserQRCodeReader } = await import('@zxing/browser')
      if (intento !== sesion) return
      const medio = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: orientacion.value } } })
      if (intento !== sesion) { medio.getTracks().forEach(track => track.stop()); return }
      stream = medio
      activo.value = true
      const lector = new BrowserQRCodeReader()
      const control = await lector.decodeFromStream(medio, video.value, (resultado, _error, controlLectura) => {
        if (intento !== sesion) { controlLectura?.stop(); return }
        if (resultado) {
          controlLectura.stop()
          const texto = resultado.getText()
          detener()
          alLeer(texto)
        }
      })
      if (intento !== sesion) control.stop()
      else controles = control
    } catch (e) {
      if (intento !== sesion) return
      detener()
      const mensajes = {
        NotAllowedError: 'Permiso de cámara denegado. Habilítalo en los ajustes del navegador y vuelve a intentarlo.',
        NotFoundError: 'No se encontró una cámara. Puedes pegar el contenido del QR.',
        NotReadableError: 'La cámara está ocupada. Cierra otras aplicaciones e inténtalo de nuevo.',
      }
      alError(mensajes[e.name] || e.message || 'No se pudo abrir la cámara.')
    } finally { if (intento === sesion) iniciando.value = false }
  }
  const visibilidad = () => { if (document.hidden) detener() }
  onMounted(() => document.addEventListener('visibilitychange', visibilidad))
  onBeforeUnmount(() => { detener(); document.removeEventListener('visibilitychange', visibilidad) })
  return { activo, iniciando, orientacion, iniciar, detener }
}
