import { API_URL } from './api'
import { generarViajesMock } from './viajesMock'

export const USAR_MOCKS =
  (import.meta.env.VITE_USE_MOCKS_CLIENTE ?? import.meta.env.VITE_USE_MOCKS) === 'true'

const PAUSA_SIMULADA_MS = 450

export async function buscarViajes({ origen, destino, fecha, cantidad_asientos }) {
  if (USAR_MOCKS) {
    await new Promise((resolve) => setTimeout(resolve, PAUSA_SIMULADA_MS))
    const resultado = generarViajesMock({ origen, destino, fecha })
    if (!cantidad_asientos) return resultado
    const items = resultado.items.filter(v => v.asientos_disponibles >= cantidad_asientos)
    return { ...resultado, items, total: items.length }
  }

  const params = new URLSearchParams({ origen, destino, fecha })
  if (cantidad_asientos) params.set('cantidad_asientos', cantidad_asientos)
  let respuesta
  try {
    respuesta = await fetch(`${API_URL}/api/v1/viajes?${params}`)
  } catch {
    throw new Error('No se pudo conectar con el servidor. Intenta nuevamente.')
  }
  if (!respuesta.ok) {
    throw new Error('No se pudieron consultar los viajes en este momento.')
  }
  return respuesta.json()
}