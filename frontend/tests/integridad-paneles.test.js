import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { readFileSync } from 'node:fs'
import { useAuthStore } from '../src/stores/auth'
import { crearRouter } from '../src/router'
import { request } from '../src/services/http'
import { SESION_EXPIRADA } from '../src/services/sesion'
import Resumen from '../src/views/panel/ResumenView.vue'
import Operacion from '../src/views/admin/OperacionView.vue'
import App from '../src/App.vue'
vi.mock('../src/services/http', () => ({ request: vi.fn(), descargar: vi.fn(), leerImagen: vi.fn() }))
const wrappers=[]
const Link={props:['to'],template:'<a><slot/></a>'}
const vacio={template:'<div>Panel</div>'}
function usuario(rol='admin') {
  const pinia=createPinia();setActivePinia(pinia)
  const auth=useAuthStore(pinia)
  auth.usuario={nombre:'Operador',correo:'operador@example.test',rol};auth.token='token-vigente'
  localStorage.setItem('token',auth.token);localStorage.setItem('usuario',JSON.stringify(auth.usuario))
  return {pinia,auth}
}
function montar(component,pinia,router){
  const w=mount(component,{attachTo:document.body,global:{plugins:router?[pinia,router]:[pinia],mocks:router?{}:{$route:{fullPath:'/admin'}},stubs:{RouterLink:Link}}})
  wrappers.push(w);return w
}
beforeEach(()=>{vi.clearAllMocks();localStorage.clear();request.mockResolvedValue([])})
afterEach(()=>{wrappers.splice(0).forEach(w=>w.unmount());document.body.innerHTML='';vi.unstubAllGlobals()})

it('usa superficies oscuras grafito y acentos azules, con estados semánticos separados',()=>{
  const css=readFileSync('src/design-system.css','utf8')
  const oscuro=css.slice(css.indexOf(':root[data-theme=oscuro]'),css.indexOf('body{'))
  const colores=Object.fromEntries([...oscuro.matchAll(/--([\w-]+):(#[0-9a-f]{6})/g)].map(m=>[m[1],m[2]]))
  for(const nombre of ['canvas','surface','surface-soft','surface-hover','sidebar','brand','brand-soft']){
    const hex=colores[nombre]
    const [r,g,b]=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16))
    expect(b).toBeGreaterThan(g);expect(g).toBeGreaterThanOrEqual(r)
  }
  expect(colores['success-bg']).not.toBe(colores['surface'])
})

describe('Integridad de rutas por rol',()=>{
 const casos=[
  ['admin',['/admin','/admin/cooperativas','/admin/buses','/admin/rutas','/operacion?seccion=frecuencias','/operacion?seccion=jornadas','/admin/identidad','/admin/oficinistas','/operacion?seccion=ciudades','/promociones','/oficinista/ventas','/oficinista/pagos','/abordaje'],null],
  ['cooperativa',['/cooperativa','/operacion?seccion=rutas','/operacion?seccion=buses','/operacion?seccion=frecuencias','/operacion?seccion=jornadas','/configuracion/cooperativa','/configuracion/cuenta','/promociones'],'/oficinista/ventas'],
  ['oficinista',['/oficinista','/oficinista/ventas','/oficinista/reservas','/oficinista/pagos'],'/admin'],
  ['chofer',['/abordaje','/venta-en-ruta'],'/oficinista/ventas'],['ayudante',['/abordaje','/venta-en-ruta'],'/admin'],
  ['cliente',['/compras','/reservar'],'/admin'],
 ]
 for(const [rol,permitidas,prohibida] of casos){
  it(`resuelve todos los paneles y rechaza accesos ajenos para ${rol}`,async()=>{
   const {auth}=usuario(rol),router=crearRouter(createMemoryHistory())
   for(const path of permitidas){await router.push(path);expect(router.currentRoute.value.fullPath).toBe(path)}
   if(prohibida){await router.push(prohibida);expect(router.currentRoute.value.fullPath).toBe(auth.rutaInicio)}
   if(!['chofer','ayudante'].includes(rol)){await router.push('/venta-en-ruta');expect(router.currentRoute.value.fullPath).toBe(auth.rutaInicio)}
  })
 }
 it('normaliza catálogos para mantener URL y menú alineados',async()=>{
  const {auth}=usuario(),router=crearRouter(createMemoryHistory())
  await router.push('/operacion?seccion=rutas');expect(router.currentRoute.value.path).toBe('/admin/rutas')
  await router.push('/operacion?seccion=modelos-bus');expect(router.currentRoute.value.fullPath).toBe('/admin/buses')
  await router.push('/operacion?seccion=inexistente');expect(router.currentRoute.value.path).toBe('/admin/buses')
  auth.usuario.rol='cooperativa'
  await router.push('/operacion?seccion=grupos-bus');expect(router.currentRoute.value.fullPath).toBe('/operacion?seccion=grupos-bus')
  await router.push('/operacion?seccion=configuracion');expect(router.currentRoute.value.fullPath).toBe('/operacion?seccion=buses')
 })
 it('envía al login sin sesión y conserva el destino solicitado',async()=>{
  setActivePinia(createPinia());const router=crearRouter(createMemoryHistory())
  await router.push('/oficinista/pagos')
  expect(router.currentRoute.value.name).toBe('login');expect(router.currentRoute.value.query.redirect).toBe('/oficinista/pagos')
 })
})

it.each(['chofer','ayudante'])('muestra la venta de %s y la enlaza desde abordaje',async rol=>{
 const {pinia}=usuario(rol),router=crearRouter(createMemoryHistory())
 request.mockImplementation(async path => path === '/panel/opciones' ? {frecuencias:[],rutas:[],buses:[]} : [])
 await router.push('/abordaje')
 const w=montar(App,pinia,router);await flushPromises()
 expect(w.get('nav[aria-label="Navegación del panel"]').text()).toContain('Venta en ruta')
 expect(w.get('main').text()).not.toContain('Actualizar salidas')
 expect(request).not.toHaveBeenCalledWith('/ventas/en-ruta')
 await router.push('/venta-en-ruta');await flushPromises()
 expect(w.get('h1').text()).toBe('Venta en ruta')
 expect(w.get('main').text()).toContain('Actualizar salidas')
 expect(request).toHaveBeenCalledWith('/ventas/en-ruta')
})

it('no oculta fallos de opciones del catálogo al terminar de cargar la tabla',async()=>{
 const {pinia}=usuario()
 const router=createRouter({history:createMemoryHistory(),routes:[{path:'/admin/buses',component:vacio}]})
 await router.push('/admin/buses')
 let fallar=true
 request.mockImplementation(async path=>{
  if(path==='/panel/opciones'){if(fallar)throw new Error('Servicio de opciones no disponible');return {cooperativas:[],buses:[],rutas:[],frecuencias:[]}}
  if(path==='/ubicaciones')return {provincias:[]}
  return []
 })
 const w=montar(Operacion,pinia,router);await flushPromises()
 expect(w.get('[role=alert]').text()).toContain('Servicio de opciones no disponible')
 const nuevo=()=>w.findAll('button').find(b=>b.text().includes('Nuevo registro'))
 expect(nuevo().attributes('disabled')).toBeDefined()
 fallar=false;await w.findAll('button').find(b=>b.text()==='Reintentar opciones').trigger('click');await flushPromises()
 expect(w.find('[role=alert]').exists()).toBe(false);expect(nuevo().attributes('disabled')).toBeUndefined()
})

it('mantiene el resumen de la última fecha aunque una consulta anterior termine después',async()=>{
 const {pinia}=usuario();let primera
 const datos=n=>({buses_activos:n,frecuencias_activas:0,reservas:0,pagos_por_revisar:0,salidas:[]})
 request.mockImplementationOnce(()=>new Promise(resolve=>{primera=resolve})).mockResolvedValue(datos(9))
 const w=montar(Resumen,pinia);await w.get('input[type=date]').setValue('2030-01-02');await w.get('input[type=date]').trigger('change');await flushPromises()
 expect(w.findAll('.metric-value')[0].text()).toBe('9')
 primera(datos(2));await flushPromises();expect(w.findAll('.metric-value')[0].text()).toBe('9')
})

it('recupera una sesión vencida y no invalida una sesión nueva por una respuesta antigua',async()=>{
 const {pinia,auth}=usuario()
 const router=createRouter({history:createMemoryHistory(),routes:[{path:'/panel',component:vacio},{path:'/login',name:'login',component:vacio}]})
 await router.push('/panel');montar(App,pinia,router);await flushPromises()
 const http=await vi.importActual('../src/services/http')
 let responder
 vi.stubGlobal('fetch',vi.fn(()=>new Promise(resolve=>{responder=resolve})))
 const antigua=http.request('/protegido').catch(e=>e)
 localStorage.setItem('token','token-nuevo');auth.token='token-nuevo'
 responder({ok:false,status:401,json:async()=>({})});await antigua;await flushPromises()
 expect(auth.token).toBe('token-nuevo');expect(router.currentRoute.value.path).toBe('/panel')
 vi.stubGlobal('fetch',vi.fn(async()=>({ok:false,status:401,json:async()=>({})})))
 await expect(http.request('/protegido')).rejects.toMatchObject({status:401});await flushPromises()
 expect(auth.estaAutenticado).toBe(false);expect(localStorage.getItem('token')).toBeNull()
 expect(router.currentRoute.value.name).toBe('login');expect(router.currentRoute.value.query.redirect).toBe('/panel')
 expect(router.currentRoute.value.query.sesion).toBe('expirada')
})

it('separa la navegación personal del panel operativo y permite regresar al dashboard',async()=>{
 const {pinia}=usuario('cooperativa')
 const router=crearRouter(createMemoryHistory())
 await router.push('/configuracion/cuenta')
 const w=mount({template:'<RouterView />'},{attachTo:document.body,global:{plugins:[pinia,router]}})
 wrappers.push(w)
 await flushPromises()
 const nav=w.get('nav[aria-label="Navegación de mi cuenta"]')
 expect(nav.findAll('a').map(a=>a.text())).toEqual(['Configuración personal','Información legal','Vías de contacto','Seguridad'])
 expect(w.find('nav[aria-label="Navegación del panel"]').exists()).toBe(false)
 await nav.get('a[href="/configuracion/cuenta/contacto"]').trigger('click')
 await flushPromises()
 expect(w.get('h1').text()).toBe('Vías de contacto')
 expect(document.activeElement).toBe(w.get('.cuenta-panel').element)
 expect(w.get('a[href="/cooperativa"].volver').text()).toContain('Volver al dashboard')
})

it('diseña y renderiza la distribución visual de asientos en EditorDistribucion', async () => {
 const EditorDistribucion = (await import('../src/components/admin/EditorDistribucion.vue')).default
 const w = mount(EditorDistribucion, {
  props: {
   modelValue: {
    pisos: 1,
    tipos: ['Normal', 'VIP'],
    asientos: [{ piso: 1, tipo: 'Normal' }, { piso: 1, tipo: 'VIP' }],
    servicios: [{ piso: 1, tipo: 'Baño', zona: 'Parte trasera' }],
   },
   capacidad: 2,
  },
 })
 expect(w.text()).toContain('Conductor')
 expect(w.text()).toContain('Baño')
})

it('consulta el intervalo elegido al mostrar la hoja de trabajo',async()=>{
 const {pinia}=usuario('cooperativa'),router=crearRouter(createMemoryHistory())
 request.mockImplementation(async path=>path==='/panel/opciones'?{buses:[],rutas:[],frecuencias:[]}:path==='/ubicaciones'?{provincias:[]}:[])
 await router.push('/operacion?seccion=jornadas')
 const w=montar(Operacion,pinia,router);await flushPromises()
 const inicio=w.get('input[type=date]').element.value
 expect(request).toHaveBeenCalledWith(`/jornadas?fecha=${inicio}&dias=7`)
 const selector=w.findAll('select').find(s=>s.text().includes('14 días'))
 await selector.setValue('2');await flushPromises()
 expect(request).toHaveBeenCalledWith(`/jornadas?fecha=${inicio}&dias=2`)
 expect(w.get('h1').text()).toBe('Hoja de trabajo')
})

it('permite asignar a un bus la frecuencia de regreso de su mismo grupo',async()=>{
 const {pinia}=usuario('cooperativa'),router=crearRouter(createMemoryHistory())
 const opciones={buses:[{id:1,nombre:'B01',grupo_id:9,cooperativa_id:1},{id:2,nombre:'B02',grupo_id:9,cooperativa_id:1}],
  rutas:[{id:1,nombre:'Ambato → Quito'},{id:2,nombre:'Quito → Ambato'}],
  frecuencias:[{id:1,bus_id:1,grupo_id:9,ruta_id:1,hora_salida:'08:00'},
   {id:2,bus_id:2,grupo_id:9,ruta_id:2,hora_salida:'09:00'},
   {id:3,bus_id:3,grupo_id:10,ruta_id:1,hora_salida:'12:00'}]}
 request.mockImplementation(async path=>path==='/panel/opciones'?opciones:path==='/ubicaciones'?{provincias:[]}:[])
 await router.push('/operacion?seccion=jornadas')
 const w=montar(Operacion,pinia,router);await flushPromises()
 await w.findAll('button').find(b=>b.text().includes('Nuevo registro')).trigger('click')
 await w.get('select[id$="-bus_id"]').setValue('1')
 const frecuencias=w.get('select[id$="-frecuencia_id"]').findAll('option').map(o=>o.element.value)
 expect(frecuencias).toContain('1');expect(frecuencias).toContain('2');expect(frecuencias).not.toContain('3')
})
