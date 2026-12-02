import { afterEach, describe, expect, it } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useAuthStore } from '../src/stores/auth'
import Sidebar from '../src/components/admin/AdminSidebar.vue'
import Editor from '../src/components/admin/EditorDistribucion.vue'
import Mapa from '../src/components/cliente/MapaAsientos.vue'

const wrappers=[]
afterEach(()=>{wrappers.splice(0).forEach(w=>w.unmount());localStorage.clear()})
const boton=(w,texto)=>w.findAll('button').find(b=>b.text()===texto)
function editor(inicial={pisos:1,tipos:[],servicios:[],asientos:[]}) {
  const estado=ref(inicial)
  const w=mount(defineComponent({components:{Editor},setup:()=>({estado}),template:'<Editor v-model="estado" />'}))
  wrappers.push(w)
  return {w,estado}
}

describe('Mi flota',()=>{
 it('abre el desplegable, enlaza las tres pantallas y mantiene visible la ruta activa',async()=>{
  const pinia=createPinia();setActivePinia(pinia)
  useAuthStore().usuario={rol:'cooperativa',nombre:'Cooperativa demo'}
  const router=createRouter({history:createMemoryHistory(),routes:[{path:'/:pathMatch(.*)*',component:{template:'<div />'}}]})
  await router.push('/cooperativa')
  const w=mount(Sidebar,{global:{plugins:[pinia,router]}});wrappers.push(w)
  const toggle=boton(w,'Mi flota')
  expect(toggle.element.tagName).toBe('BUTTON')
  expect(toggle.attributes('aria-expanded')).toBe('false')
  await toggle.trigger('click')
  const links=w.get('[role=group][aria-label="Mi flota"]').findAll('a')
  expect(links.map(a=>a.text())).toEqual(['Grupos de Buses','Mis Vehículos','Plantillas de asientos'])
  await links[2].trigger('click');await flushPromises()
  expect(router.currentRoute.value.fullPath).toBe('/operacion?seccion=plantillas-bus')
  expect(links[2].attributes('aria-current')).toBe('page')
  expect(toggle.attributes('aria-expanded')).toBe('true')
  expect(w.emitted('cerrar')).toHaveLength(1)
 })
})

describe('Editor y mapa de asientos',()=>{
 it('conserva números globales, tipos y servicios al editar el segundo piso',async()=>{
  const {w,estado}=editor({pisos:2,tipos:[],asientos:[{piso:1,tipo:'Normal'},{piso:2,tipo:'Normal'}],servicios:[]})
  await w.findAll('select')[0].setValue('2')
  expect(w.findAll('button.asiento').map(b=>b.text())).toEqual(['2'])
  expect(w.get('button.asiento').attributes('aria-label')).toContain('Normal')
  expect(w.find('button.asiento .tipo-asiento').exists()).toBe(false)
  await w.findAll('select')[1].setValue('VIP')
  await w.get('button.asiento').trigger('click')
  expect(estado.value.asientos).toEqual([{piso:1,tipo:'Normal'},{piso:2,tipo:'VIP'}])
  await boton(w,'Agregar servicio').trigger('click')
  expect(estado.value.servicios).toEqual([{piso:2,tipo:'Baño',zona:'Parte trasera'}])
  expect(w.text()).toContain('Baño · Parte trasera')
  await boton(w,'1 piso').trigger('click')
  expect(w.get('[role=alert]').text()).toContain('piso 2')
  expect(estado.value.pisos).toBe(2)
  expect(w.get('[role=status]').text()).toContain('Diseño actualizado')
 })
 it('permite tipos personalizados y rechaza duplicados y cantidades inválidas sin alterar el diseño',async()=>{
  const {w,estado}=editor()
  const nombre=w.get('input[maxlength="30"]')
  await nombre.setValue('Accesible');await nombre.trigger('keydown.enter')
  await w.get('input[type=number]').setValue('2');await boton(w,'Agregar asientos').trigger('click')
  expect(estado.value.asientos).toEqual([{piso:1,tipo:'Accesible'},{piso:1,tipo:'Accesible'}])
  expect(w.get('button.asiento').attributes('aria-label')).toContain('Accesible')
  await nombre.setValue('accesible');await boton(w,'Crear tipo').trigger('click')
  expect(w.get('[role=alert]').text()).toContain('nombre nuevo')
  await w.get('input[type=number]').setValue('101');await boton(w,'Agregar asientos').trigger('click')
  expect(estado.value.asientos).toHaveLength(2)
  expect(w.get('[role=alert]').text()).toContain('100 asientos')
 })
 it('mantiene las reservas bloqueadas al cambiar de piso y filtra los tipos personalizados',async()=>{
  const w=mount(Mapa,{props:{capacidad:3,ocupados:[3],tipo:'Accesible',distribucion:{pisos:2,tipos:['Accesible'],asientos:[{piso:1,tipo:'Normal'},{piso:2,tipo:'Accesible'},{piso:2,tipo:'VIP'}],servicios:[]}}});wrappers.push(w)
  await boton(w,'Piso 2').trigger('click')
  const asientos=w.findAll('button.asiento')
  expect(asientos[0].attributes('disabled')).toBeUndefined()
  expect(asientos[1].attributes('disabled')).toBeDefined()
  await asientos[0].trigger('click')
  expect(w.emitted('alternar')).toEqual([[2]])
  expect(asientos[1].attributes('aria-label')).toContain('ocupado')
 })
 it('mantiene el mapa sin plantilla compatible con VIP y ocupación',()=>{
  const w=mount(Mapa,{props:{capacidad:5,vip:[1],ocupados:[2],seleccionados:[5]}});wrappers.push(w)
  expect(w.findAll('button.asiento')).toHaveLength(5)
  expect(w.findAll('button.asiento')[0].attributes('aria-label')).toContain('VIP')
  expect(w.findAll('button.asiento')[0].attributes('disabled')).toBeUndefined()
  expect(w.findAll('button.asiento')[1].attributes('disabled')).toBeDefined()
  expect(w.findAll('button.asiento')[4].attributes('aria-pressed')).toBe('true')
 })
})
