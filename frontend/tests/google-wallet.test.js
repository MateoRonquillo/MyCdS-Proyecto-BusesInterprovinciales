import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import GoogleWalletButton from '../src/components/cliente/GoogleWalletButton.vue'
import Compras from '../src/views/cliente/ComprasView.vue'
import { request } from '../src/services/http'

vi.mock('../src/services/http', () => ({ request: vi.fn(), descargar: vi.fn(), leerImagen: vi.fn() }))
const wrappers = []
function montar(component, options = {}) {
  const wrapper = mount(component, { global: { stubs: { RouterLink: { template: '<a><slot/></a>' } } }, ...options })
  wrappers.push(wrapper)
  return wrapper
}
beforeEach(() => vi.resetAllMocks())
afterEach(() => wrappers.splice(0).forEach(w => w.unmount()))

it('prepara el pase por POST y ofrece un enlace seguro sin declarar que se guardó', async () => {
  request.mockResolvedValue({ url: 'https://pay.google.com/gp/v/save/abc.def.sig' })
  const w = montar(GoogleWalletButton, { props: { reservaId: 7 } })
  await w.get('button').trigger('click')
  await flushPromises()
  expect(request).toHaveBeenCalledWith('/boletos/7/wallet/google', { method: 'POST' })
  expect(w.get('a').attributes('href')).toBe('https://pay.google.com/gp/v/save/abc.def.sig')
  expect(w.get('a').attributes('rel')).toBe('noopener noreferrer')
  expect(w.text()).toContain('Continúa en Google Wallet')
})

it('bloquea doble clic mientras prepara y permite reintentar errores', async () => {
  let reject
  request.mockReturnValue(new Promise((_, fail) => { reject = fail }))
  const w = montar(GoogleWalletButton, { props: { reservaId: 7 } })
  await w.get('button').trigger('click')
  await w.get('button').trigger('click')
  expect(request).toHaveBeenCalledTimes(1)
  expect(w.get('button').element.disabled).toBe(true)
  reject(new Error('Google Wallet no está disponible en este momento.'))
  await flushPromises()
  expect(w.get('[role="alert"]').text()).toContain('no está disponible')
  expect(w.get('button').element.disabled).toBe(false)
})

it('rechaza enlaces que no pertenecen a Google Wallet', async () => {
  request.mockResolvedValue({ url: 'https://pay.google.com.ejemplo.test/gp/v/save/token' })
  const w = montar(GoogleWalletButton, { props: { reservaId: 7 } })
  await w.get('button').trigger('click')
  await flushPromises()
  expect(w.find('a').exists()).toBe(false)
  expect(w.find('[role="alert"]').exists()).toBe(true)
})

it('muestra Wallet solo para compras confirmadas del cliente', async () => {
  const reserva = { reserva_id: 1, estado: 'CONFIRMADA', pasajero_nombre: 'Prueba', asiento: 2,
    origen: 'Quito', destino: 'Cuenca', precio: 20, tipo_pasajero: 'GENERAL' }
  request.mockImplementation(async path => path === '/reservas/historial' ? [
    reserva, { ...reserva, reserva_id: 2, estado: 'PENDIENTE' },
    { ...reserva, reserva_id: 3, estado: 'PAGO_EN_REVISION' },
  ] : [])
  const cliente = montar(Compras)
  await flushPromises()
  expect(cliente.findAllComponents(GoogleWalletButton)).toHaveLength(1)
  const oficina = montar(Compras, { props: { oficina: true } })
  await flushPromises()
  expect(oficina.findComponent(GoogleWalletButton).exists()).toBe(false)
})
