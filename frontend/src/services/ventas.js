import { request } from './http'

export function consultarPasajeroRegistrado(cedula) {
  return request('/auth/pasajero-registrado', {
    method: 'POST',
    body: JSON.stringify({ cedula }),
  })
}

export function nuevaClaveVenta() {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  return Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
}
