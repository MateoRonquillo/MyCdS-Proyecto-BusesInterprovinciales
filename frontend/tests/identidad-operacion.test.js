import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory } from 'vue-router'
import Identidad from '../src/views/admin/IdentidadView.vue'
import { IDENTIDAD_INICIAL, useAppStore } from '../src/stores/app'
import { useAuthStore } from '../src/stores/auth'
import { crearRouter } from '../src/router'
import { request } from '../src/services/http'
vi.mock('../src/services/http', () => ({ request: vi.fn(), descargar: vi.fn() }))
let w
beforeEach(() => { setActivePinia(createPinia()); vi.clearAllMocks(); request.mockResolvedValue({ ...IDENTIDAD_INICIAL }) })
afterEach(() => { w?.unmount(); w = null; document.documentElement.removeAttribute('style') })
function montar() { w = mount(Identidad, { global: { stubs: { PanelLayout: { template: '<main><slot/></main>' }, SelectorImagen: true } } }); return w }
it('previsualiza sin publicar; descarta cambios y aplica solo una respuesta guardada', async () => {
  montar(); await flushPromises(); const app = useAppStore()
  await w.get('input[maxlength="100"]').setValue('Servicio andino')
  expect(w.get('[aria-label="Vista previa de identidad"]').text()).toContain('Servicio andino')
  expect(app.nombre).toBe('Pasajes EC')
  await w.findAll('button').find(b => b.text() === 'Descartar cambios').trigger('click')
  expect(w.get('input[maxlength="100"]').element.value).toBe('Pasajes EC')
  await w.get('input[maxlength="100"]').setValue('Servicio andino')
  request.mockResolvedValueOnce({ ...IDENTIDAD_INICIAL, nombre: 'Servicio andino', color_principal: '#185a4d' })
  await w.get('form').trigger('submit'); await flushPromises()
  expect(app.nombre).toBe('Servicio andino'); expect(document.documentElement.style.getPropertyValue('--marca')).toBe('#185a4d')
  expect(w.get('[role=status]').text()).toContain('Identidad guardada')
})
it('conserva el borrador ante un error y no sobrescribe identidad si falla la carga', async () => {
  request.mockRejectedValueOnce(new Error('Servidor no disponible')); montar(); await flushPromises()
  expect(w.find('form').exists()).toBe(false)
  await w.get('button').trigger('click'); await flushPromises()
  await w.get('input[maxlength="100"]').setValue('Nuevo servicio')
  request.mockRejectedValueOnce(new Error('No se pudo guardar'))
  await w.get('form').trigger('submit'); await flushPromises()
  expect(w.get('input[maxlength="100"]').element.value).toBe('Nuevo servicio')
  expect(useAppStore().nombre).toBe('Pasajes EC')
})
it('redirige la identidad anterior y restringe las nuevas pantallas al administrador', async () => {
  const auth = useAuthStore(); auth.token = 'prueba'; auth.usuario = { rol: 'admin', nombre: 'Admin' }
  const router = crearRouter(createMemoryHistory())
  await router.push('/operacion?seccion=configuracion'); expect(router.currentRoute.value.path).toBe('/admin/identidad')
  await router.push('/admin/oficinistas'); expect(router.currentRoute.value.path).toBe('/admin/oficinistas')
  for (const rol of ['cooperativa', 'oficinista', 'chofer', 'ayudante', 'cliente']) {
    auth.usuario = { rol, nombre: 'Prueba' }
    await router.push(auth.rutaInicio)
    await router.push('/admin/oficinistas'); expect(router.currentRoute.value.path).not.toBe('/admin/oficinistas')
    await router.push('/admin/identidad'); expect(router.currentRoute.value.path).not.toBe('/admin/identidad')
  }
})
