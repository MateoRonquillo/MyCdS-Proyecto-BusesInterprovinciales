import { defineStore } from 'pinia'
import { buscarViajes, USAR_MOCKS } from '../services/viajes'

export const FRANJAS = [
  { valor: 'madrugada', etiqueta: 'Madrugada', rango: '00:00 – 05:59', desde: 0, hasta: 360 },
  { valor: 'manana', etiqueta: 'Mañana', rango: '06:00 – 11:59', desde: 360, hasta: 720 },
  { valor: 'tarde', etiqueta: 'Tarde', rango: '12:00 – 17:59', desde: 720, hasta: 1080 },
  { valor: 'noche', etiqueta: 'Noche', rango: '18:00 – 23:59', desde: 1080, hasta: 1440 },
]

export const ORDENES = [
  { valor: 'precio', etiqueta: 'Más barato' },
  { valor: 'duracion', etiqueta: 'Más rápido' },
  { valor: 'hora', etiqueta: 'Más temprano' },
  { valor: 'tarde', etiqueta: 'Más tarde' },
]

const filtrosIniciales = () => ({
  cooperativa: '',
  tipoAsiento: '',
  chasis: '',
  carroceria: '',
  tipoViaje: '',
  franjas: [],
  precioMax: null,
  soloDisponibles: false,
  orden: 'hora',
})

const aMinutos = (hora) => {
  const [h, m] = hora.split(':').map(Number)
  return h * 60 + m
}

export const useViajesStore = defineStore('viajes', {
  state: () => ({
    consulta: null,
    resultados: [],
    estado: 'inicial',
    error: '',
    filtros: filtrosIniciales(),
    datosSimulados: USAR_MOCKS,
  }),

  getters: {
    cooperativas: (state) => {
      const mapa = new Map()
      state.resultados.forEach((v) => mapa.set(v.cooperativa.id, v.cooperativa.nombre))
      return [...mapa].map(([id, nombre]) => ({ id, nombre })).sort((a, b) => a.nombre.localeCompare(b.nombre))
    },
    precioMinimo: (state) => (state.resultados.length ? Math.min(...state.resultados.map((v) => v.precio)) : 0),
    precioMaximo: (state) => (state.resultados.length ? Math.max(...state.resultados.map((v) => v.precio)) : 0),
    filtrosActivos(state) {
      const f = state.filtros
      return [f.cooperativa !== '', f.franjas.length > 0, f.precioMax !== null && f.precioMax < this.precioMaximo,
        f.soloDisponibles, f.tipoAsiento, f.tipoViaje, f.chasis, f.carroceria].filter(Boolean).length
    },
    viajesFiltrados(state) {
      const f = state.filtros
      const rangos = FRANJAS.filter((x) => f.franjas.includes(x.valor))
      const lista = state.resultados.filter((v) => {
        if (f.cooperativa !== '' && v.cooperativa.id !== Number(f.cooperativa)) return false
        if (f.tipoAsiento) {
          const libres = v.disponibilidad_por_tipo?.[f.tipoAsiento] ??
            (v.tipos_asiento?.includes(f.tipoAsiento) ? v.asientos_disponibles : 0)
          if (libres < (state.consulta?.cantidad_asientos ?? 1)) return false
        }
        if (f.tipoViaje && v.tipo_viaje !== f.tipoViaje) return false
        if (f.chasis && v.chasis?.trim().toLowerCase() !== f.chasis) return false
        if (f.carroceria && v.carroceria?.trim().toLowerCase() !== f.carroceria) return false
        if (f.soloDisponibles && v.asientos_disponibles <= 0) return false
        if (f.precioMax !== null && v.precio > f.precioMax) return false
        if (rangos.length) {
          const min = aMinutos(v.hora_salida)
          if (!rangos.some((r) => min >= r.desde && min < r.hasta)) return false
        }
        return true
      })
      const criterios = {
        hora: (a, b) => aMinutos(a.hora_salida) - aMinutos(b.hora_salida),
        tarde: (a, b) => aMinutos(b.hora_salida) - aMinutos(a.hora_salida),
        precio: (a, b) => a.precio - b.precio || aMinutos(a.hora_salida) - aMinutos(b.hora_salida),
        duracion: (a, b) => a.duracion_min - b.duracion_min || aMinutos(a.hora_salida) - aMinutos(b.hora_salida),
      }
      return [...lista].sort((a, b) => Number(!!b.patrocinado) - Number(!!a.patrocinado) || (criterios[f.orden] || criterios.hora)(a, b))
    },
  },

  actions: {
    limpiarFiltros() {
      this.filtros = { ...filtrosIniciales(), precioMax: this.precioMaximo || null }
    },
    async buscar(consulta) {
      this.consulta = { ...consulta }
      const consultaActual = this.consulta
      this.estado = 'cargando'
      this.error = ''
      try {
        const { items } = await buscarViajes(consulta)
        if (this.consulta !== consultaActual) return
        this.resultados = items
        this.limpiarFiltros()
        this.estado = 'listo'
      } catch (e) {
        if (this.consulta !== consultaActual) return
        this.resultados = []
        this.error = e.message
        this.estado = 'error'
      }
    },
  },
})