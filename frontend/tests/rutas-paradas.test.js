import { beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory } from 'vue-router'
import { crearRouter } from '../src/router'
import { useAuthStore } from '../src/stores/auth'
import Operacion from '../src/views/admin/OperacionView.vue'
import { request } from '../src/services/http'
vi.mock('../src/services/http',()=>({request:vi.fn(),leerImagen:vi.fn()}))
beforeEach(()=>{vi.clearAllMocks();localStorage.clear();setActivePinia(createPinia())})
async function editar(){
 const auth=useAuthStore();auth.usuario={rol:'cooperativa',cooperativa_id:1};auth.token='test'
 const router=crearRouter(createMemoryHistory());await router.push('/operacion?seccion=rutas')
 request.mockImplementation(async(path,opts)=>{
  if(opts?.method)return {}
  if(path==='/ubicaciones')return {provincias:[]}
  if(path==='/panel/opciones')return {buses:[],rutas:[],cooperativas:[{id:1}]}
  if(path==='/rutas')return [{id:7,cooperativa_id:1,origen:'Quito',destino:'Cuenca',duracion_estimada_horas:8,activo:true,
   paradas:[{ciudad:'Ambato',minutos:90,proporcion_tarifa:0.25}]}]
  return []
 })
 const w=mount(Operacion,{props:{catalogo:'rutas'},global:{plugins:[router],stubs:{
  PanelLayout:{template:'<main><slot name="acciones"/><slot/></main>'},
  SelectorDestino:{props:['modelValue','etiqueta'],emits:['update:modelValue'],template:'<label>{{ etiqueta }}<input :value="modelValue" @input="$emit(\'update:modelValue\',$event.target.value)"></label>'}
 }}})
 await flushPromises()
 await w.findAll('button').find(b=>b.text()==='Editar').trigger('click')
 await flushPromises()
 return w
}
const campo=(w,nombre)=>w.get(`input[aria-label="${nombre}, parada 1"]`)
it('muestra horas/minutos y porcentaje al editar, conservando el valor al guardar',async()=>{
 const w=await editar()
 expect(campo(w,'Horas desde origen').element.value).toBe('1')
 expect(campo(w,'Minutos desde origen').element.value).toBe('30')
 expect(campo(w,'Porcentaje de tarifa').element.value).toBe('25')
 await w.get('dialog form').trigger('submit');await flushPromises()
 const llamada=request.mock.calls.find(([p,o])=>p==='/rutas/7'&&o?.method==='PUT')
 expect(JSON.parse(llamada[1].body).paradas).toEqual([{ciudad:'Ambato',minutos:90,proporcion_tarifa:0.25}])
 w.unmount()
})
it('convierte tiempo y porcentaje al guardar y limita los minutos a 59',async()=>{
 const w=await editar()
 await campo(w,'Horas desde origen').setValue('2')
 await campo(w,'Minutos desde origen').setValue('15')
 await campo(w,'Porcentaje de tarifa').setValue('33.3')
 expect(campo(w,'Minutos desde origen').attributes('max')).toBe('59')
 await w.get('dialog form').trigger('submit');await flushPromises()
 const llamada=request.mock.calls.find(([p,o])=>p==='/rutas/7'&&o?.method==='PUT')
 const parada=JSON.parse(llamada[1].body).paradas[0]
 expect(parada.minutos).toBe(135);expect(parada.proporcion_tarifa).toBeCloseTo(0.333)
 w.unmount()
})
