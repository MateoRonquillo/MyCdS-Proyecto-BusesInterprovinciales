import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import Venta from '../src/views/oficinista/VentaPresencialView.vue'
import { useDestinosStore } from '../src/stores/destinos'
import { request } from '../src/services/http'
vi.mock('../src/services/http', () => ({ request: vi.fn(), descargar: vi.fn() }))
let w
const salida = { id: 8, origen: 'Quito', destino: 'Cuenca', fecha: '2026-12-05', hora_salida: '10:00', hora_llegada: '18:00', cooperativa: { nombre: 'Cooperativa de prueba' }, precio: 20, asientos_disponibles: 3, origen_orden: 0, destino_orden: 2 }
beforeEach(() => {
  vi.clearAllMocks(); setActivePinia(createPinia())
  const destinos = useDestinosStore()
  destinos.$patch({ cargado: true, ciudades: [
    { valor: 'Quito', ciudad: 'Quito', provincia: 'Pichincha', provincia_id: '17' },
    { valor: 'Cuenca', ciudad: 'Cuenca', provincia: 'Azuay', provincia_id: '01', tiene_imagen: true, imagen_id: 'base-01-cuenca' }], conexiones: [{ origen: 'Quito', destino: 'Cuenca' }] })
  request.mockImplementation(async url => url.startsWith('/viajes?') ? { items: [salida] } : url.startsWith('/reservas/disponibilidad/') ? { capacidad_total: 10, asientos_ocupados: [] } : { total: 20 })
})
afterEach(() => w?.unmount())
it('busca ciudades con teclado, presenta el destino y consulta disponibilidad al elegir', async () => {
  w = mount(Venta, { global: { stubs: { PanelLayout: { template: '<main><slot/></main>' }, MapaAsientos: true } } }); await flushPromises()
  const origen = w.findAll('[role=combobox]')[0], destino = w.findAll('[role=combobox]')[1]
  await origen.setValue('Qui'); await origen.trigger('keydown', { key: 'ArrowDown' }); await origen.trigger('keydown', { key: 'Enter' })
  await destino.setValue('Cuen'); await destino.trigger('keydown', { key: 'ArrowDown' }); await destino.trigger('keydown', { key: 'Enter' })
  await w.get('form').trigger('submit'); await flushPromises()
  expect(request.mock.calls[0][0]).toContain('origen=Quito&destino=Cuenca')
  expect(w.get('.counter-trip').text()).toContain('Quito → Cuenca')
  expect(w.get('.trip-city img').attributes('src')).toContain('/ciudades/base-01-cuenca/imagen')
  await w.get('.trip-city img').trigger('error'); expect(w.find('.trip-city img').exists()).toBe(false)
  await w.findAll('button').find(b => b.text() === 'Elegir viaje').trigger('click'); await flushPromises()
  expect(request).toHaveBeenCalledWith('/reservas/disponibilidad/8?fecha=2026-12-05&origen_orden=0&destino_orden=2')
  expect(w.text()).toContain('Elige un asiento')
})
