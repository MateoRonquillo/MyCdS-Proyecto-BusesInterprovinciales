import { defineStore } from 'pinia'
import { iniciarSesion } from '../services/auth'
import { olvidarPasajeros } from '../services/compras'

const leerUsuario = () => {
  try {
    return JSON.parse(localStorage.getItem('usuario')) || null
  } catch {
    return null
  }
}

// El backend usa 'admin' y 'oficinista'; el router usa estos nombres
const ROL_FRONT = { admin: 'ADMINISTRADOR', oficinista: 'OFICINISTA', cooperativa: 'COOPERATIVA', chofer: 'PERSONAL', ayudante: 'PERSONAL' }

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    usuario: leerUsuario(),
  }),

  getters: {
    estaAutenticado: (s) => !!s.token && !!s.usuario,
    rolFront: (s) => ROL_FRONT[s.usuario?.rol] || 'CLIENTE',
    rutaInicio() {
      if (this.rolFront === 'ADMINISTRADOR') return '/admin'
      if (this.rolFront === 'OFICINISTA') return '/oficinista'
      if (this.rolFront === 'COOPERATIVA') return '/cooperativa'
      if (this.rolFront === 'PERSONAL') return '/abordaje'
      return '/'
    },
  },

  actions: {
    actualizarUsuario(usuario) {
      this.usuario = usuario
      localStorage.setItem('usuario', JSON.stringify(usuario))
    },
    async login(correo, password) {
      const { access_token, usuario } = await iniciarSesion(correo, password)
      this.token = access_token
      this.usuario = usuario
      localStorage.setItem('token', access_token)
      localStorage.setItem('usuario', JSON.stringify(usuario))
    },
    logout({ expirada = false } = {}) {
      this.token = ''
      this.usuario = null
      localStorage.removeItem('token')
      localStorage.removeItem('usuario')
      if (!expirada) olvidarPasajeros()
    },
  },
})
