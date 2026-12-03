import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import Hoja from '../src/components/admin/HojaTrabajo.vue'
import { request } from '../src/services/http'
vi.mock('../src/services/http',()=>({request:vi.fn()}))
beforeEach(()=>{vi.clearAllMocks();request.mockResolvedValue([])})
const opciones={
 buses:[{id:1,nombre:'B01 · AAA-0001'},{id:2,nombre:'B02 · AAA-0002'}],
 rutas:[{id:1,nombre:'Ambato → Quito'},{id:2,nombre:'Quito → Ambato'}],
 frecuencias:[{id:1,ruta_id:1,hora_salida:'08:00:00',activo:true},{id:2,ruta_id:2,hora_salida:'09:00:00',activo:true}],
}
const ida={id:1,bus_id:1,frecuencia_id:1,fecha:'2026-12-02'}
const vuelta={id:2,bus_id:1,frecuencia_id:2,fecha:'2026-12-03'}
const montar=extra=>mount(Hoja,{props:{inicio:'2026-12-02',dias:2,opciones,jornadas:[ida,vuelta],...extra}})

describe('Hoja de trabajo por ruta y fecha',()=>{
 it('sitúa la ida y el regreso del mismo bus en sus fechas y muestra el horario bajo la ruta',()=>{
  const w=montar()
  expect(w.findAll('thead th').map(c=>c.text())).toEqual(['Ruta / horario','02-12-2026','03-12-2026'])
  const filas=w.findAll('tbody tr')
  expect(filas[0].get('th').text()).toContain('Ambato → Quito08:00')
  expect(filas[0].findAll('td')[0].text()).toContain('B01')
  expect(filas[0].findAll('td')[1].text()).toBe('—')
  expect(filas[1].get('th').text()).toContain('Quito → Ambato09:00')
  expect(filas[1].findAll('td')[0].text()).toBe('—')
  expect(filas[1].findAll('td')[1].text()).toContain('B01')
  w.unmount()
 })
 it('conserva las paradas, evita duplicados automáticos y retira únicamente registros persistidos',async()=>{
  const w=montar({jornadas:[{...ida,id:null,automatica:true},ida,{...vuelta,id:null,automatica:true},{id:3,bus_id:2,frecuencia_id:null,fecha:'2026-12-02'}]})
  const filas=w.findAll('tbody tr')
  expect(filas[0].findAll('.asignacion-bus')).toHaveLength(1)
  expect(filas[1].text()).toContain('Automática')
  expect(filas[1].find('.quitar-asignacion').exists()).toBe(false)
  expect(filas[2].get('th').text()).toBe('Buses en parada')
  expect(filas[2].text()).toContain('B02')
  await filas[0].get('.quitar-asignacion').trigger('click')
  expect(w.emitted('eliminar')).toEqual([[ida]])
  w.unmount()
 })
 it('filtra por ruta o placa sin perder el orden de las fechas',async()=>{
  const w=montar({buscar:'AAA-0001'})
  expect(w.findAll('tbody tr')).toHaveLength(2)
  await w.setProps({buscar:'Ambato → Quito'})
  expect(w.findAll('tbody tr')).toHaveLength(1)
  expect(w.get('thead').text()).toContain('03-12-2026')
  await w.setProps({buscar:'Sin coincidencias'})
  expect(w.text()).toContain('No hay coincidencias')
  w.unmount()
 })
 it('genera las fechas al cruzar de año sin desplazar el día',()=>{
  const w=montar({inicio:'2026-12-31'})
  expect(w.findAll('thead time').map(t=>t.text())).toEqual(['31-12-2026','01-01-2027'])
  w.unmount()
 })
})

it('ordena ida y vuelta según el circuito y sustituye el recorrido completo desde un bus en parada',async()=>{
 const opcionesCircuito={...opciones,
  buses:[...opciones.buses.map(b=>({...b,grupo_id:9})),{id:3,nombre:'B03 · AAA-0003',grupo_id:9,activo:true}],
  grupos:[{id:9,nombre:'Circuito'}],
  rutas:[{id:1,nombre:'Quito → Cuenca'},{id:2,nombre:'Cuenca → Quito'}],
  frecuencias:opciones.frecuencias.map(f=>({...f,grupo_id:9})),
  circuitos:[{grupo_id:9,pares:[{ida_id:1,vuelta_id:2}]}]}
 const paradas=[{id:3,bus_id:3,frecuencia_id:null,fecha:'2026-12-02'},{id:4,bus_id:3,frecuencia_id:null,fecha:'2026-12-03'}]
 const w=montar({opciones:opcionesCircuito,jornadas:[ida,vuelta,...paradas]})
 expect(w.findAll('tbody th')[0].text()).toContain('Quito → Cuenca')
 expect(w.findAll('tbody th')[1].text()).toContain('Cuenca → Quito')
 expect(w.findAll('tbody th').at(-1).text()).toContain('Buses en parada')
 request.mockResolvedValueOnce([ida,vuelta,...paradas]).mockResolvedValue({})
 await w.get('button[aria-label="Cambiar bus de Quito → Cuenca, 02-12-2026"]').trigger('click');await flushPromises()
 expect(w.get('dialog').text()).toContain('03-12-2026')
 await w.get('dialog select').setValue('3')
 await w.get('dialog form').trigger('submit');await flushPromises()
 expect(request).toHaveBeenCalledWith('/jornadas/reemplazo',{method:'POST',body:JSON.stringify({fecha:'2026-12-02',frecuencia_id:1,esperado_bus_id:1,bus_id:3})})
 expect(w.emitted('actualizar')).toHaveLength(1)
 w.unmount()
})


it('oculta las frecuencias inactivas sin perder su historial y mantiene la pareja primero',async()=>{
 const w=montar({opciones:{...opciones,
  frecuencias:[...opciones.frecuencias.map(f=>({...f,grupo_id:9})),{id:3,ruta_id:1,hora_salida:'13:00',activo:false}],
  circuitos:[{grupo_id:9,pares:[{ida_id:1,vuelta_id:2}]}]},
  jornadas:[ida,vuelta,{...ida,id:3,frecuencia_id:3}]})
 expect(w.findAll('tbody tr')).toHaveLength(3)
 await w.get('input[type="checkbox"]').setValue(true)
 expect(w.findAll('tbody tr')).toHaveLength(4)
 expect(w.findAll('tbody th')[0].text()).toContain('Ida')
 expect(w.findAll('tbody th')[1].text()).toContain('Vuelta')
 expect(w.findAll('tbody th')[2].text()).toContain('Inactiva · historial')
 w.unmount()
})

it('pulsar el regreso abre el cambio de la ida del día anterior y ofrece solo paradas de ambos días',async()=>{
 const propias=opciones.buses.map(b=>({...b,grupo_id:9,activo:true}))
 const paradas=[{bus_id:2,frecuencia_id:null,fecha:'2026-12-02'},{bus_id:2,frecuencia_id:null,fecha:'2026-12-03'}]
 request.mockResolvedValueOnce([ida,vuelta,...paradas]).mockResolvedValue({})
 const w=montar({opciones:{...opciones,buses:[...propias,{id:3,nombre:'Ajeno',grupo_id:10,activo:true},{id:4,nombre:'Sin parada',grupo_id:9,activo:true}],
  frecuencias:opciones.frecuencias.map(f=>({...f,grupo_id:9})),circuitos:[{grupo_id:9,pares:[{ida_id:1,vuelta_id:2}]}]}})
 await w.findAll('tbody tr')[1].get('.bus-seleccionable').trigger('click');await flushPromises()
 expect(request).toHaveBeenCalledWith('/jornadas?fecha=2026-12-02&dias=2')
 expect(w.findAll('dialog select option').map(o=>o.text())).toEqual(['Seleccionar…','B02 · AAA-0002'])
 await w.get('dialog select').setValue('2')
 await w.get('dialog form').trigger('submit');await flushPromises()
 expect(request).toHaveBeenLastCalledWith('/jornadas/reemplazo',{method:'POST',body:JSON.stringify({fecha:'2026-12-02',frecuencia_id:1,esperado_bus_id:1,bus_id:2})})
 w.unmount()
})

it('pulsar una parada permite elegir la salida y preselecciona ese bus como sustituto',async()=>{
 const paradas=[{id:3,bus_id:2,frecuencia_id:null,fecha:'2026-12-02'},{id:4,bus_id:2,frecuencia_id:null,fecha:'2026-12-03'}]
 request.mockResolvedValue([ida,vuelta,...paradas])
 const w=montar({opciones:{...opciones,buses:opciones.buses.map(b=>({...b,grupo_id:9,activo:true})),
  frecuencias:opciones.frecuencias.map(f=>({...f,grupo_id:9})),circuitos:[{grupo_id:9,pares:[{ida_id:1,vuelta_id:2}]}]},jornadas:[ida,vuelta,...paradas]})
 await w.findAll('tbody tr')[2].findAll('.bus-seleccionable')[0].trigger('click');await flushPromises()
 await w.get('.opciones-salida button').trigger('click');await flushPromises()
 expect(w.get('dialog select').element.value).toBe('2')
 expect(w.get('dialog').text()).toContain('03-12-2026')
 w.unmount()
})

it('ofrece intercambios con otra salida y con una parada que tiene salida al día siguiente',async()=>{
 const buses=opciones.buses.map(b=>({...b,grupo_id:9,activo:true}))
 buses.push({id:3,nombre:'B03 · AAA-0003',grupo_id:9,activo:true})
 const planes=[ida,vuelta,{bus_id:2,frecuencia_id:null,fecha:'2026-12-02'},
  {bus_id:2,frecuencia_id:1,fecha:'2026-12-03'},
  {bus_id:3,frecuencia_id:3,fecha:'2026-12-02'},{bus_id:3,frecuencia_id:4,fecha:'2026-12-03'}]
 request.mockResolvedValue(planes)
 const w=montar({opciones:{...opciones,buses,
  frecuencias:[...opciones.frecuencias.map(f=>({...f,grupo_id:9})),{id:3,ruta_id:1,grupo_id:9,hora_salida:'12:00'},{id:4,ruta_id:2,grupo_id:9,hora_salida:'14:00'}],
  circuitos:[{grupo_id:9,pares:[{ida_id:1,vuelta_id:2},{ida_id:3,vuelta_id:4}]}]},jornadas:planes})
 await w.get('button[aria-label="Cambiar bus de Ambato → Quito, 02-12-2026"]').trigger('click');await flushPromises()
 expect(w.findAll('dialog select option').map(o=>o.text())).toEqual(['Seleccionar…','B02 · AAA-0002','B03 · AAA-0003'])
 expect(w.get('dialog').text()).toContain('Las reservas compatibles se trasladan')
 await w.get('dialog select').setValue('3');await w.get('dialog form').trigger('submit');await flushPromises()
 expect(request).toHaveBeenLastCalledWith('/jornadas/reemplazo',{method:'POST',body:JSON.stringify({fecha:'2026-12-02',frecuencia_id:1,esperado_bus_id:1,bus_id:3})})
 await w.findAll('tbody tr').at(-1).findAll('.bus-seleccionable')[0].trigger('click');await flushPromises()
 expect(w.find('.opciones-salida button').exists()).toBe(true)
 w.unmount()
})
