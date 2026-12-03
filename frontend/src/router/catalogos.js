export const SECCIONES_ADMIN = ['grupos-bus', 'plantillas-bus', 'cooperativas', 'ciudades', 'buses', 'rutas', 'frecuencias', 'jornadas', 'promociones', 'oficinistas', 'configuracion']
export const SECCIONES_COOPERATIVA = ['grupos-bus', 'plantillas-bus', 'buses', 'rutas', 'frecuencias', 'jornadas', 'promociones']
const RUTAS_ADMIN = { cooperativas: '/admin/cooperativas', buses: '/admin/buses', rutas: '/admin/rutas', oficinistas: '/admin/oficinistas', configuracion: '/admin/identidad' }

export function destinoCatalogo(rol, seccion) {
  const permitidas = rol === 'ADMINISTRADOR' ? SECCIONES_ADMIN : SECCIONES_COOPERATIVA
  const elegida = permitidas.includes(seccion) ? seccion : 'buses'
  if (elegida === 'promociones') return '/promociones'
  return rol === 'ADMINISTRADOR' && RUTAS_ADMIN[elegida]
    ? RUTAS_ADMIN[elegida]
    : { path: '/operacion', query: { seccion: elegida } }
}
