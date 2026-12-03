import { defineStore } from 'pinia'
import { request } from '../services/http'

export const IDENTIDAD_INICIAL = {
  nombre: 'Pasajes EC', logo_url: null, color_principal: '#146d83', soporte: '', redes_sociales: '', aviso_operativo: '',
  descripcion_servicio: 'Una mejor forma de planificar tus viajes por Ecuador.',
  titulo_inicio: 'Viaja en bus por Ecuador',
  subtitulo_inicio: 'Compara horarios y cooperativas, elige tu asiento y lleva tu boleto digital.',
}
export const useAppStore = defineStore('app', {
  state: () => ({ ...IDENTIDAD_INICIAL }),
  actions: {
    aplicar(datos) {
      for (const key of Object.keys(IDENTIDAD_INICIAL)) if (key in datos) this[key] = datos[key]
      document.documentElement.style.setProperty('--marca', this.color_principal)
      document.title = this.nombre
    },
    async cargar() {
      try { this.aplicar(await request('/configuracion')) }
      catch { /* Mantiene la identidad local si el servidor no está disponible. */ }
    },
  },
})
