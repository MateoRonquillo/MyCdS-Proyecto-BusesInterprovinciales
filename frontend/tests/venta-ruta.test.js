import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import Venta from '../src/views/personal/VentaEnRutaView.vue'
import { request, descargar } from '../src/services/http'
vi.mock('../src/services/http', () => ({ request: vi.fn(), descargar: vi.fn() }))
const wrappers = []
const salida = { frecuencia_id: 1, fecha_viaje: '2026-12-02', disco: 'T201', hora: '10:00', precio: 20,
  origen_actual: 1, estado: 'EN_CURSO', paradas: [
    { ciudad: 'Quito', proporcion: 0 }, { ciudad: 'Latacunga', proporcion: .25 }, { ciudad: 'Cuenca', proporcion: 1 }] }
function montar() {
 const w = mount(Venta, { global: { stubs: { PanelLayout: { template: '<main><slot name="acciones"/><slot/></main>' } } } })
 wrappers.push(w); return w
}
beforeEach(() => { vi.clearAllMocks(); request.mockResolvedValue([salida]) })
afterEach(() => wrappers.splice(0).forEach(w => w.unmount()))
it('cobra el tramo, congela un reintento incierto y descarga el PDF emitido', async () => {
 const w = montar(); await flushPromises()
 expect(w.text()).toContain('USD 15.00')
 expect(w.findAll('select')[1].findAll('option')[0].attributes('disabled')).toBeDefined()
 await w.findAll('input')[0].setValue('Pasajero de prueba')
 await w.findAll('input')[1].setValue('1710034065')
 request.mockRejectedValueOnce(new Error('Conexión interrumpida'))
 await w.get('form').trigger('submit'); await flushPromises()
 const primera = JSON.parse(request.mock.calls.at(-1)[1].body)
 expect(w.get('fieldset').attributes('disabled')).toBeDefined()
 request.mockResolvedValueOnce({ boletos: [{ reserva_id: 9, asiento: 4 }], total: 15 })
 await w.get('form').trigger('submit'); await flushPromises()
 expect(JSON.parse(request.mock.calls.at(-1)[1].body)).toEqual(primera)
 expect(w.text()).toContain('Venta confirmada y abordaje registrado')
 await w.findAll('button').find(b => b.text().includes('Boleto PDF')).trigger('click')
 expect(descargar).toHaveBeenCalledWith('/boletos/9/descarga', 'boleto-9.pdf')
})
it('bloquea una salida finalizada en pantalla y al enviar el formulario', async () => {
 request.mockResolvedValue([{ ...salida, estado: 'FINALIZADA' }])
 const w = montar(); await flushPromises()
 expect(w.text()).toContain('Esta salida ya finalizó')
 expect(w.get('button.btn-primary').attributes('disabled')).toBeDefined()
 await w.get('form').trigger('submit'); await flushPromises()
 expect(request).toHaveBeenCalledTimes(1)
})
it('informa un error de carga y permite volver a consultar', async () => {
 request.mockRejectedValueOnce(new Error('No se pudo consultar'))
 const w = montar(); await flushPromises()
 expect(w.get('[role=alert]').text()).toContain('No se pudo consultar')
 await w.get('button').trigger('click'); await flushPromises()
 expect(w.find('form').exists()).toBe(true)
})
