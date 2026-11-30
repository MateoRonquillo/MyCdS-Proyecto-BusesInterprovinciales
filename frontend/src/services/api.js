export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export const imagenCiudadUrl = id => `${API_URL}/api/v1/ciudades/${encodeURIComponent(id)}/imagen`
export const imagenPromocionUrl = id => `${API_URL}/api/v1/promociones/${encodeURIComponent(id)}/imagen`