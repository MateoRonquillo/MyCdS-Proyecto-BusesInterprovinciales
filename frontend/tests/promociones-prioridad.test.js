import { beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory } from 'vue-router'
import { crearRouter } from '../src/router'
import { useAuthStore } from '../src/stores/auth'
import { useViajesStore } from '../src/stores/viajes'
import Sidebar from '../src/components/admin/AdminSidebar.vue'
import Promociones from '../src/views/admin/PromocionesView.vue'
import { request } from '../src/services/http'
vi.mock('../src/services/http',()=>({request:vi.fn(),leerImagen:vi.fn()}))
beforeEach(()=>{vi.clearAllMocks();localStorage.clear();setActivePinia(createPinia())})
it('admin abre los tres apartados de flota sin perder el acceso a vehículos',async()=>{
 const auth=useAuthStore();auth.usuario={rol:'admin'};auth.token='test'
 const router=crearRouter(createMemoryHistory());await router.push('/admin')
 const w=mount(Sidebar,{global:{plugins:[router]}})
 const toggle=w.findAll('button').find(b=>b.text().includes('Mi flota'))
 await toggle.trigger('click')
 expect(toggle.attributes('aria-expanded')).toBe('true')
 for(const [label,path] of [['Grupos de Buses','/operacion?seccion=grupos-bus'],['Mis Vehículos','/admin/buses'],['Plantillas de asientos','/operacion?seccion=plantillas-bus']]){
  expect(w.text()).toContain(label);await router.push(path);expect(router.currentRoute.value.fullPath).toBe(path)
 }
 w.unmount()
})
it('mantiene patrocinadas primero para cada orden y respeta los filtros',()=>{
 const store=useViajesStore();store.resultados=[
  {id:1,cooperativa:{id:1},hora_salida:'08:00',precio:5,duracion_min:20,asientos_disponibles:5},
  {id:2,patrocinado:true,cooperativa:{id:2},hora_salida:'12:00',precio:30,duracion_min:100,asientos_disponibles:5}]
 for(const orden of ['hora','precio','duracion']){store.filtros.orden=orden;expect(store.viajesFiltrados.map(v=>v.id)).toEqual([2,1])}
 store.filtros.cooperativa='1';expect(store.viajesFiltrados.map(v=>v.id)).toEqual([1])
})
it('agrupa cooperativas y muestra sus rutas al abrir una',async()=>{
 const auth=useAuthStore();auth.usuario={rol:'admin'};auth.token='test'
 const router=crearRouter(createMemoryHistory());await router.push('/promociones')
 request.mockImplementation(async path=>path==='/promociones/condiciones'?{precio_diario:0}:path==='/promociones'?[
  {id:1,cooperativa_id:1,cooperativa:'Empresa A',ruta_id:1,origen:'Quito',destino:'Cuenca',estado:'APROBADA',desde:'2026-01-01',hasta:'2099-12-31'},
  {id:2,cooperativa_id:2,cooperativa:'Empresa B',ruta_id:2,origen:'Ambato',destino:'Loja',estado:'APROBADA',desde:'2026-01-01',hasta:'2099-12-31'}]:[])
 const w=mount(Promociones,{global:{plugins:[router],stubs:{PanelLayout:{template:'<main><slot name="acciones"/><slot/></main>'}}}})
 await flushPromises()
 expect(w.text()).toContain('Cooperativas con promociones')
 expect(w.text()).not.toContain('Quito → Cuenca')
 await w.findAll('button').find(b=>b.text()==='Empresa A').trigger('click')
 expect(w.text()).toContain('Quito → Cuenca');expect(w.text()).not.toContain('Ambato → Loja')
 await w.findAll('button').find(b=>b.text().includes('Todas las cooperativas')).trigger('click')
 expect(w.text()).toContain('Empresa B');w.unmount()
})
it('crea una promoción con varias rutas y limpia la selección al cambiar de cooperativa',async()=>{
 const auth=useAuthStore();auth.usuario={rol:'admin'};auth.token='test'
 const router=crearRouter(createMemoryHistory());await router.push('/promociones')
 request.mockImplementation(async path=>path==='/promociones/condiciones'?{precio_diario:0}:path==='/promociones/rutas'?[
  {ruta_id:1,cooperativa_id:2,cooperativa:'B',origen:'Quito',destino:'Cuenca'},
  {ruta_id:2,cooperativa_id:2,cooperativa:'B',origen:'Cuenca',destino:'Loja'},
  {ruta_id:3,cooperativa_id:1,cooperativa:'A',origen:'Ambato',destino:'Quito'}]:[])
 const w=mount(Promociones,{global:{plugins:[router],stubs:{PanelLayout:{template:'<main><slot name="acciones"/><slot/></main>'}}}})
 await flushPromises();expect(w.text()).not.toContain('están deshabilitadas')
 await w.findAll('button').find(b=>b.text()==='Crear promoción').trigger('click');await flushPromises()
 const form=w.get('form')
 expect(form.text()).not.toContain('Beneficio');expect(form.find('input[type=file]').exists()).toBe(false)
 const select=form.get('select');await select.setValue('2')
 expect(form.findAll('input[type=checkbox]')).toHaveLength(2)
 await form.findAll('input[type=checkbox]')[0].setValue(true)
 await select.setValue('1');expect(form.get('input[type=checkbox]').element.checked).toBe(false)
 await select.setValue('2')
 for(const checkbox of form.findAll('input[type=checkbox]'))await checkbox.setValue(true)
 await form.trigger('submit');await flushPromises()
 const llamada=request.mock.calls.find(([path,opts])=>path==='/promociones/publicar'&&opts?.method==='POST')
 expect(llamada).toBeDefined();expect(JSON.parse(llamada[1].body)).toMatchObject({cooperativa_id:2,ruta_ids:[1,2]})
 expect(JSON.parse(llamada[1].body)).not.toHaveProperty('tipo');w.unmount()
})


it('cooperativa accede a Rutas desde su menú sin redirección a buses',async()=>{
 const auth=useAuthStore();auth.usuario={rol:'cooperativa',cooperativa_id:1};auth.token='test'
 const router=crearRouter(createMemoryHistory());await router.push('/cooperativa')
 const w=mount(Sidebar,{global:{plugins:[router]}})
 const enlace=w.findAll('a').find(a=>a.text()==='Rutas')
 expect(enlace.attributes('href')).toBe('/operacion?seccion=rutas')
 await router.push('/operacion?seccion=rutas')
 expect(router.currentRoute.value.fullPath).toBe('/operacion?seccion=rutas')
 w.unmount()
})
