import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'
import Abordaje from '../src/views/personal/AbordajeView.vue'
import { useLectorQr } from '../src/composables/useLectorQr'
import { request } from '../src/services/http'
const qr = vi.hoisted(() => ({ decode: vi.fn(), stop: vi.fn() }))
vi.mock('@zxing/browser', () => ({ BrowserQRCodeReader: class { decodeFromStream(...args) { return qr.decode(...args) } } }))
vi.mock('../src/services/http', () => ({ request: vi.fn() }))
const wrappers = []
let obtener, pista, callback
function lector() {
  let api
  const w = mount(defineComponent({ setup() { const video = ref(null); api = useLectorQr(video, vi.fn(), vi.fn()); return { video } }, template: '<video ref="video"/>' }))
  wrappers.push(w); return { api, w }
}
beforeEach(() => {
  vi.clearAllMocks(); pista = { stop: vi.fn() }
  obtener = vi.fn().mockResolvedValue({ getTracks: () => [pista] })
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: obtener } })
  qr.decode.mockImplementation(async (_s, _v, cb) => { callback = cb; return { stop: qr.stop } })
  request.mockImplementation(async url => url === '/panel/opciones' ? { frecuencias: [], rutas: [], buses: [] } : url.startsWith('/panel/manifiesto') ? [] : { pasajero: 'Pasajero', origen: 'Quito', destino: 'Cuenca', tipo_pasajero: 'GENERAL', asiento: 2, reserva_id: 16 })
})
afterEach(() => { wrappers.splice(0).forEach(w => w.unmount()) })
it('no abre cámara al entrar; permite elegir frontal y libera recursos al detener', async () => {
  const { api } = lector()
  expect(obtener).not.toHaveBeenCalled()
  api.orientacion.value = 'user'; await api.iniciar()
  expect(obtener).toHaveBeenCalledWith({ audio: false, video: { facingMode: { ideal: 'user' } } })
  api.detener(); expect(qr.stop).toHaveBeenCalled(); expect(pista.stop).toHaveBeenCalled(); expect(api.activo.value).toBe(false)
})
it('descarta un permiso que llega después de cancelar sin empezar a leer', async () => {
  let resolver
  obtener.mockImplementation(() => new Promise(resolve => { resolver = resolve }))
  const { api } = lector(); const inicio = api.iniciar(); await flushPromises()
  api.detener(); resolver({ getTracks: () => [pista] }); await inicio
  expect(pista.stop).toHaveBeenCalled(); expect(qr.decode).not.toHaveBeenCalled(); expect(api.activo.value).toBe(false)
})
it('detiene controles que se crean después de desmontar la pantalla', async () => {
  let resolver
  qr.decode.mockImplementation(() => new Promise(resolve => { resolver = resolve }))
  const { api, w } = lector(); const inicio = api.iniciar(); await flushPromises(); w.unmount()
  resolver({ stop: qr.stop }); await inicio
  expect(qr.stop).toHaveBeenCalled(); expect(pista.stop).toHaveBeenCalled()
})
it('valida el contenido de Wallet una sola vez y exige confirmar antes de abordar', async () => {
  const w = mount(Abordaje, { global: { stubs: { PanelLayout: { template: '<main><slot/></main>' }, AppModal: true } } }); wrappers.push(w)
  await flushPromises()
  await w.findAll('button').find(b => b.text() === 'Leer QR con cámara').trigger('click'); await flushPromises()
  const codigo = 'codigo-boleto-de-prueba-123456'
  callback({ getText: () => JSON.stringify({ tipo: 'boleto-interprovincial', codigo }) }, null, { stop: qr.stop })
  callback({ getText: () => codigo }, null, { stop: qr.stop }); await flushPromises()
  expect(request.mock.calls.filter(([url]) => url === '/boletos/validar')).toHaveLength(1)
  expect(request).not.toHaveBeenCalledWith('/boletos/abordar', expect.anything())
  expect(pista.stop).toHaveBeenCalled()
  await w.findAll('button').find(b => b.text() === 'Confirmar abordaje').trigger('click'); await flushPromises()
  expect(request).toHaveBeenCalledWith('/boletos/abordar', { method: 'POST', body: JSON.stringify({ codigo }) })
})
it('explica permiso denegado y conserva la entrada manual', async () => {
  obtener.mockRejectedValue(Object.assign(new Error(), { name: 'NotAllowedError' }))
  const w = mount(Abordaje, { global: { stubs: { PanelLayout: { template: '<main><slot/></main>' }, AppModal: true } } }); wrappers.push(w)
  await flushPromises(); await w.findAll('button').find(b => b.text() === 'Leer QR con cámara').trigger('click'); await flushPromises()
  expect(w.get('[role=alert]').text()).toContain('Permiso de cámara denegado')
  expect(w.find('input[placeholder="Escanea o pega el código del boleto"]').exists()).toBe(true)
})
