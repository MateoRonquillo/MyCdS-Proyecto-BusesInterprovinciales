import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { createMemoryHistory, createRouter, createWebHistory } from 'vue-router'
import ViajesView from '../src/views/cliente/ViajesView.vue'
import { useReservaStore } from '../src/stores/reserva'
import { readFileSync } from 'node:fs'

const css = readFileSync('src/design-system.css', 'utf8')

import { request, descargar } from '../src/services/http'
import { useAuthStore } from '../src/stores/auth'
import { useTemaStore } from '../src/stores/tema'
import { useDestinosStore } from '../src/stores/destinos'
import ThemePicker from '../src/components/ui/ThemePicker.vue'
import SelectorDestino from '../src/components/cliente/SelectorDestino.vue'
import TarjetaViaje from '../src/components/cliente/TarjetaViaje.vue'
import ReservaView from '../src/views/cliente/ReservaView.vue'
import AdminSidebar from '../src/components/admin/AdminSidebar.vue'
import Venta from '../src/views/oficinista/VentaPresencialView.vue'
import Compras from '../src/views/cliente/ComprasView.vue'
import Abordaje from '../src/views/personal/AbordajeView.vue'

vi.mock('../src/services/http',()=>({
 request:vi.fn(),
 descargar:vi.fn(),
 leerImagen:vi.fn(async()=> 'data:image/png;base64,imagen')
}))

const wrappers=[]

const stubLink={
 props:['to'],
 template:'<a :href="typeof to===\'string\'?to:to?.path"><slot/></a>'
}

function montar(componente,options={}){
 const w=mount(componente,{
  global:{
   plugins:[createPinia()],
   mocks:{$route:{fullPath:'/'}},
   stubs:{RouterLink:stubLink}
  },
  attachTo:document.body,
  ...options
 })
 wrappers.push(w)
 return w
}

function boton(w,texto){
 return w.findAll('button').find(b=>b.text().includes(texto))
}

const viaje={
 id:1,
 fecha:'2030-01-01',
 origen:'Quito',
 destino:'Cuenca',
 origen_orden:0,
 destino_orden:2,
 hora_salida:'08:00',
 hora_llegada:'16:00',
 precio:20,
 asientos_disponibles:5,
 cooperativa:{nombre:'Cooperativa Test'},
 numero_disco:'01',
 placa:'AAA-0001',
 asientos_vip:[1]
}

beforeEach(()=>{
 vi.clearAllMocks()
 localStorage.clear()
 document.documentElement.removeAttribute('data-theme')
 setActivePinia(createPinia())
 request.mockResolvedValue([])
})

afterEach(()=>{
 wrappers.splice(0).forEach(w=>w.unmount())
 document.body.innerHTML=''
})

describe('Tema y destinos por provincia',()=>{
 it('aplica, persiste y recupera la preferencia sin depender del servidor',async()=>{
  const meta=document.createElement('meta')
  meta.name='theme-color'
  document.head.appendChild(meta)

  const w=montar(ThemePicker)
  const store=useTemaStore()
  store.iniciar()

  await w.get('select').setValue('oscuro')

  expect(document.documentElement.dataset.theme).toBe('oscuro')
  expect(meta.content).toBe('#0d1117')
  expect(localStorage.getItem('pasajes-tema')).toBe('oscuro')

  await w.get('select').setValue('claro')

  expect(document.documentElement.dataset.theme).toBe('claro')
  expect(meta.content).toBe('#f4f5f1')

  store.oscuroSistema=true
  await w.get('select').setValue('sistema')

  expect(document.documentElement.dataset.theme).toBe('oscuro')

  store.detener()
  meta.remove()
 })

 it('filtra ciudades por provincia y limpia destinos sin conexión al cambiar origen',async()=>{
  request.mockResolvedValue({
   ciudades:[
    {valor:'Quito',ciudad:'Quito',provincia_id:'17',provincia:'Pichincha'},
    {valor:'Cuenca',ciudad:'Cuenca',provincia_id:'01',provincia:'Azuay'},
    {valor:'Loja',ciudad:'Loja',provincia_id:'11',provincia:'Loja'}
   ],
   conexiones:[
    {origen:'Quito',destino:'Cuenca'},
    {origen:'Cuenca',destino:'Loja'}
   ]
  })

  const w=montar(SelectorDestino,{
   props:{modelValue:'',etiqueta:'Destino',origen:'Quito'}
  })

  await flushPromises()

  const [prov,ciudad]=w.findAll('select')

  expect(prov.text()).toContain('Azuay')
  expect(prov.text()).not.toContain('Pichincha')

  await prov.setValue('01')

  expect(ciudad.text()).toContain('Cuenca')
  expect(ciudad.text()).not.toContain('Loja')

  await ciudad.setValue('Cuenca')

  expect(w.emitted('update:modelValue').at(-1)).toEqual(['Cuenca'])

  await w.setProps({modelValue:'Cuenca',origen:'Cuenca'})
  await nextTick()

  expect(w.emitted('update:modelValue').at(-1)).toEqual([''])
 })
})

it('sugiere ciudades sin exigir tildes y acepta la selección por teclado',async()=>{
 request.mockResolvedValue({
  ciudades:[
   {valor:'Baños',ciudad:'Baños',provincia:'Tungurahua'},
   {valor:'Cuenca',ciudad:'Cuenca',provincia:'Azuay'}
  ],
  conexiones:[
   {origen:'Quito',destino:'Baños'},
   {origen:'Loja',destino:'Cuenca'}
  ],
 })

 const w=montar(SelectorDestino,{
  props:{
   modelValue:'',
   etiqueta:'Destino',
   origen:'Quito',
   compacto:true
  }
 })

 await flushPromises()

 const campo=w.get('[role=combobox]')

 await campo.setValue('BAN')

 expect(w.get('[role=option]').text()).toContain('Baños')
 expect(w.text()).not.toContain('Cuenca')

 await campo.trigger('keydown', { key:'ArrowDown' })
 await campo.trigger('keydown', { key:'Enter' })

 expect(campo.element.value).toBe('Baños')
 expect(w.emitted('update:modelValue').at(-1)).toEqual(['Baños'])

 await w.setProps({modelValue:'Baños',origen:'Loja'})

 expect(campo.element.value).toBe('')
 expect(w.emitted('update:modelValue').at(-1)).toEqual([''])
})

it('busca cupo para el grupo y conserva las categorías al abrir la reserva',async()=>{
 sessionStorage.removeItem('reserva-borrador')

 const urlOriginal=window.location.href
 const estadoOriginal=window.history.state
 const pinia=createPinia()

 const router=createRouter({
  history:createWebHistory(),
  routes:[
   {path:'/viajes',name:'viajes',component:ViajesView},
   {
    path:'/reservar',
    name:'reservar',
    component:{template:'<p>Reserva</p>'}
   },
  ]
 })

 const api=vi.fn(async()=>({
  ok:true,
  json:async()=>({
   items:[
    {
     ...viaje,
     cooperativa:{id:1,nombre:'Cooperativa Test'},
     duracion_min:480,
     tipo_viaje:'CON_PARADAS',
     chasis:'Volvo',
     carroceria:'Marcopolo',
     fotografia_url:'/carretera-andina.webp',
     disponibilidad_por_tipo:{VIP:1,NORMAL:4},
     tipos_asiento:['VIP','NORMAL']
    },
    {
     ...viaje,
     id:2,
     cooperativa:{id:2,nombre:'Otra cooperativa'},
     duracion_min:480,
     tipo_viaje:'DIRECTO',
     chasis:'Mercedes-Benz',
     carroceria:'Busscar',
     disponibilidad_por_tipo:{VIP:1,NORMAL:4},
     tipos_asiento:['VIP','NORMAL']
    },
   ]
  })
 }))

 request.mockImplementation(async path=>
  path==='/destinos'?{ciudades:[],conexiones:[]}: []
 )

 vi.stubGlobal('fetch',api)

 try {
  await router.push({
   name:'viajes',
   query:{
    origen:'Quito',
    destino:'Cuenca',
    fecha:viaje.fecha,
    asientos:2
   },
   state:{tiposPasajero:['GENERAL','DISCAPACIDAD']}
  })

  const w=montar(
   {template:'<RouterView />'},
   {global:{plugins:[pinia,router]}}
  )

  await flushPromises()

  expect(api.mock.calls[0][0]).toContain('cantidad_asientos=2')
  expect(api.mock.calls[0][0]).not.toContain('DISCAPACIDAD')
  expect(w.get('summary').text()).toBe('2 pasajeros')

  const selector=w.get('.selector-pasajeros')

  await selector.get('button[aria-label="Agregar un pasajero de la categoría Niño o adolescente"]').trigger('click')

  expect(w.get('summary').text()).toBe('3 pasajeros')
  expect(boton(w,'Elegir asientos')).toBeUndefined()

  await w.get('form').trigger('submit')
  await flushPromises()

  expect(api.mock.calls[1][0]).toContain('cantidad_asientos=3')

  const filtros=w.get('.filtros-card')
  const [chasis,carroceria]=filtros.findAll('.filtros-bus select')

  await chasis.setValue('volvo')
  expect(w.findAll('article.viaje')).toHaveLength(1)

  await carroceria.setValue('busscar')
  expect(w.findAll('article.viaje')).toHaveLength(0)

  await carroceria.setValue('marcopolo')
  expect(w.findAll('article.viaje')).toHaveLength(1)

  const filtroAsiento=filtros.findAll('select').find(
   select=>select.text().includes('VIP')
  )

  await filtroAsiento.setValue('VIP')
  expect(boton(w,'Elegir asientos')).toBeUndefined()

  await filtroAsiento.setValue('NORMAL')

  const detalles=w.get('details.viaje-bus')

  expect(detalles.element.previousElementSibling.classList.contains('viaje-pie')).toBe(true)

  expect(detalles.findAll('dt').map(campo=>campo.text())).toEqual([
   'Placa',
   'Número de disco',
   'Chasis',
   'Carrocería',
   'Tipos de asiento'
  ])

  expect(w.get('.viaje-coop').text()).toContain('Con paradas')
  expect(detalles.get('img').attributes('src')).toBe('/carretera-andina.webp')

  await detalles.get('img').trigger('error')

  expect(detalles.text()).toContain('Fotografía no disponible.')

  await boton(w,'Elegir asientos').trigger('click')
  await flushPromises()

  expect(useReservaStore(pinia).pasajeros.map(p=>p.tipo)).toEqual([
   'GENERAL',
   'DISCAPACIDAD',
   'NINO_ADOLESCENTE'
  ])

 } finally {
  vi.unstubAllGlobals()
  router.options.history.destroy()
  window.history.replaceState(estadoOriginal,'',urlOriginal)
  sessionStorage.removeItem('reserva-borrador')
 }
})

describe('Reserva en línea',()=>{
 it('exige elegir asientos antes de pedir pasajeros y completa datos por cédula',async()=>{
  sessionStorage.removeItem('reserva-borrador')

  const pinia = createPinia()
  const auth = useAuthStore(pinia)

  auth.usuario = {
   nombre:'Pasajera Prueba',
   cedula:'1710034073',
   correo:'pasajera@example.test',
   rol:'cliente'
  }

  const router = createRouter({
   history:createMemoryHistory(),
   routes:[
    {
     path:'/viajes',
     name:'viajes',
     component:TarjetaViaje,
     props:{viaje:{...viaje,duracion_min:480}}
    },
    {
     path:'/reservar',
     name:'reservar',
     component:ReservaView
    },
    {
     path:'/compras',
     name:'compras',
     component:Compras
    },
   ],
  })

  const compra = {
   id:8,
   asiento:2,
   precio:20,
   estado:'PENDIENTE',
   vence_en:new Date(Date.now()+300000).toISOString()
  }

  const api = vi.fn(async url => ({
   ok:true,
   json:async()=>{
    if (url.includes('/disponibilidad/')) {
     return {
      capacidad_total:4,
      asientos_ocupados:[1]
     }
    }

    if (url.endsWith('/tarifas/calcular')) {
     return {
      subtotal:20,
      descuento_total:0,
      impuestos:0,
      total:20,
      detalle:[
       {
        precio_unitario:20,
        descuento:0,
        total:20
       }
      ]
     }
    }

    if (url.endsWith('/reservas/lote')) return [compra]

    throw new Error(`Ruta inesperada: ${url}`)
   }
  }))

  request.mockImplementation(async path => {
   if (path === '/auth/pasajero-registrado') {
    return {
     nombre:'Pasajera Prueba',
     correo:'pasajera.registrada@example.test'
    }
   }

   if (path === '/reservas/historial') {
    return [{
     ...viaje,
     ...compra,
     reserva_id:8,
     tipo_pasajero:'GENERAL',
     fecha_viaje:viaje.fecha
    }]
   }

   return []
  })

  vi.stubGlobal('fetch',api)

  try {
   await router.push('/viajes')

   const w = montar(
    {template:'<RouterView />'},
    {global:{plugins:[pinia,router]}}
   )

   await boton(w,'Elegir asientos').trigger('click')
   await flushPromises()

   expect(boton(w,'Continuar a pasajeros').element.disabled).toBe(true)
   expect(w.text()).not.toContain('Nombres y apellidos')

   await w.get('button[aria-label^="Asiento 2,"]').trigger('click')
   await boton(w,'Continuar a pasajeros').trigger('click')

   expect(w.text()).toContain('Pasajero 1 · Asiento 2')
   expect(w.text()).toContain('Nombres y apellidos')

   expect(w.get('input[type="email"]').element.value).toBe('pasajera@example.test')

   await w.get('input[inputmode="numeric"]').setValue('3000000004')
   await boton(w,'Buscar pasajero registrado').trigger('click')
   await flushPromises()

   expect(request).toHaveBeenCalledWith(
    '/auth/pasajero-registrado',
    {
     method:'POST',
     body:JSON.stringify({cedula:'3000000004'})
    }
   )

   const correo = w.get('input[type="email"]')

   expect(correo.element.value).toBe('pasajera.registrada@example.test')

   await correo.setValue('correo-invalido')
   await boton(w,'Ver resumen').trigger('click')

   expect(w.text()).toContain('Ingresa un correo electrónico válido.')

   await correo.setValue('pasajera.registrada@example.test')
   await boton(w,'Ver resumen').trigger('click')
   await flushPromises()

   expect(w.text()).toContain('Precio unitario')
   expect(w.text()).toContain('Total a pagar')

   await boton(w,'Reservar y continuar al pago').trigger('click')
   await flushPromises()

   expect(router.currentRoute.value.fullPath).toBe('/compras?pagar=8')
   expect(w.get('dialog[open]').text()).toContain('Transferencia bancaria')

   const reservaEnviada = api.mock.calls.find(
    ([url])=>url.endsWith('/reservas/lote')
   )

   expect(
    JSON.parse(reservaEnviada[1].body).pasajeros[0]
   ).toMatchObject({
    asiento:2,
    pasajero_nombre:'Pasajera Prueba',
    pasajero_correo:'pasajera.registrada@example.test',
   })

  } finally {
   vi.unstubAllGlobals()
   sessionStorage.removeItem('reserva-borrador')
  }
 })
})

describe('Navegación por rol',()=>{
 for(const [rol,permitido,prohibido] of [
  ['admin','Identidad del servicio',null],
  ['cooperativa','Mi flota','Venta presencial'],
  ['oficinista','Nueva venta','Configuración'],
  ['chofer','Control de abordaje','Mi flota'],
  ['ayudante','Control de abordaje','Revisión de pagos']
 ]){
  it(`ofrece los accesos correspondientes a ${rol}`,async()=>{
   const w=montar(AdminSidebar)
   const auth=useAuthStore()

   auth.usuario={
    nombre:'Prueba',
    correo:'test@example.test',
    rol
   }

   auth.token='token'

   await nextTick()

   expect(w.text()).toContain(permitido)

   if(prohibido)expect(w.text()).not.toContain(prohibido)
  })
 }
})

describe('Venta presencial',()=>{
 it('calcula en servidor y reintenta exactamente la misma venta si se pierde la respuesta',async()=>{
  let intentos=0

  request.mockImplementation(async(path,options)=>{
   if(path==='/destinos')return {
    ciudades:[
     {valor:'Quito',ciudad:'Quito',provincia_id:'17',provincia:'Pichincha'},
     {valor:'Cuenca',ciudad:'Cuenca',provincia_id:'01',provincia:'Azuay'}
    ],
    conexiones:[
     {origen:'Quito',destino:'Cuenca'}
    ]
   }

   if(path.startsWith('/viajes?'))return {items:[viaje]}

   if(path.startsWith('/reservas/disponibilidad/'))return {
    capacidad_total:5,
    asientos_ocupados:[3]
   }

   if(path==='/tarifas/calcular')return {
    total:20,
    descuento_total:0
   }

   if(path==='/auth/pasajero-registrado')return {
    nombre:'Pasajero Prueba'
   }

   if(path==='/ventas/presencial'){
    intentos++

    if(intentos===1)throw new TypeError('Conexión interrumpida')

    return {
     reserva_id:5,
     pago_id:2,
     precio:20,
     asiento:2,
     estado:'CONFIRMADA'
    }
   }

   return []
  })

  const w=montar(Venta)

  await flushPromises()

  // Los selectores se cubren en su prueba; se emiten ciudades válidas al buscador.
  const selects=w.findAllComponents(SelectorDestino)

  selects[0].vm.$emit('update:modelValue','Quito')
  selects[1].vm.$emit('update:modelValue','Cuenca')

  await nextTick()
  await w.get('form').trigger('submit')
  await flushPromises()
  await boton(w,'Elegir viaje').trigger('click')
  await flushPromises()

  expect(w.find('button[aria-label="Asiento 3, normal, ocupado"]').attributes('disabled')).toBeDefined()

  await w.get('button[aria-label="Asiento 2, normal, libre"]').trigger('click')
  await boton(w,'Continuar con el pasajero').trigger('click')

  await w.get('input[inputmode="numeric"]').setValue('1710034065')
  await boton(w,'Buscar pasajero registrado').trigger('click')
  await flushPromises()

  expect(request).toHaveBeenCalledWith(
   '/auth/pasajero-registrado',
   {
    method:'POST',
    body:JSON.stringify({cedula:'1710034065'})
   }
  )

  expect(w.get('input[autocomplete="name"]').element.value).toBe('Pasajero Prueba')

  await w.get('form').trigger('submit')
  await flushPromises()

  expect(w.text()).toContain('Conexión interrumpida')
  expect(w.text()).toContain('Reintentar la misma venta')

  await w.get('form').trigger('submit')
  await flushPromises()

  expect(w.text()).toContain('Venta completada')

  const llamadas=request.mock.calls.filter(
   ([path])=>path==='/ventas/presencial'
  )

  expect(llamadas).toHaveLength(2)
  expect(llamadas[0][1].body).toBe(llamadas[1][1].body)

  expect(request.mock.calls.some(
   ([path])=>path==='/pagos'||path==='/reservas'
  )).toBe(false)
 })
})

describe('Revisión de pagos y acceso',()=>{
 it('muestra y aprueba los cinco boletos desde una sola revisión',async()=>{
  const reservas=Array.from({length:5},(_,i)=>({
   reserva_id:i+1,
   pasajero_nombre:`Pasajero ${i+1}`,
   precio:20,
   tipo_pasajero:i===4?'ADULTO_MAYOR':'GENERAL',
   estado:'PAGO_EN_REVISION',
   origen:'Quito',
   destino:'Cuenca'
  }))

  const pagos=reservas.map(r=>({
   id:r.reserva_id,
   reserva_id:r.reserva_id,
   monto:20,
   lote_id:'compra',
   estado:'PENDIENTE',
   metodo_pago:'TRANSFERENCIA'
  }))

  request.mockImplementation(async path=>
   path==='/reservas/historial'?reservas:
   path==='/pagos'?pagos:[]
  )

  const w=montar(Compras,{
   props:{oficina:true,vistaInicial:'pagos'}
  })

  await flushPromises()

  expect(w.findAll('button').filter(
   b=>b.text()==='Revisar pago'
  )).toHaveLength(1)

  await boton(w,'Revisar pago').trigger('click')

  const revision=w.get('dialog[open]')

  expect(revision.text()).toContain('USD 100.00')
  expect(revision.findAll('tbody tr')).toHaveLength(5)

  expect(boton(revision,'Aprobar y emitir 5 boletos').element.disabled).toBe(true)

  await revision.get('input[type="checkbox"]').setValue(true)
  await boton(revision,'Aprobar y emitir 5 boletos').trigger('click')
  await flushPromises()

  expect(request.mock.calls.filter(
   ([path])=>path.endsWith('/aprobar')
  )).toEqual([
   [
    '/pagos/1/aprobar',
    {
     method:'POST',
     body:JSON.stringify({descuento_verificado:true})
    }
   ],
  ])
 })

 it('reinicia el respaldo de descuento y el motivo entre pagos distintos',async()=>{
  const reservas=[1,2].map(id=>({
   reserva_id:id,
   pasajero_nombre:`Pasajero ${id}`,
   precio:10,
   tipo_pasajero:'ADULTO_MAYOR',
   estado:'PAGO_EN_REVISION',
   origen:'Quito',
   destino:'Cuenca',
   fecha_viaje:'2030-01-01',
   hora_salida:'08:00',
   asiento:id
  }))

  request.mockImplementation(async path=>
   path==='/reservas/historial'?reservas:
   path==='/pagos'?[1,2].map(id=>({
    id,
    reserva_id:id,
    monto:10,
    estado:'PENDIENTE',
    metodo_pago:'TRANSFERENCIA'
   })):[]
  )

  const w=montar(Compras,{
   props:{oficina:true,vistaInicial:'pagos'}
  })

  await flushPromises()

  await w.findAll('button').filter(
   b=>b.text()==='Revisar pago'
  )[0].trigger('click')

  await nextTick()

  const dialog=w.findAll('dialog').find(
   d=>d.attributes('open')!==undefined
  )

  await dialog.get('input[type=checkbox]').setValue(true)
  await dialog.get('textarea').setValue('Motivo del primer pago')

  await dialog.get('button[aria-label="Cerrar diálogo"]').trigger('click')

  await w.findAll('button').filter(
   b=>b.text()==='Revisar pago'
  )[1].trigger('click')

  await nextTick()

  const segundo=w.findAll('dialog').find(
   d=>d.attributes('open')!==undefined
  )

  expect(segundo.get('input[type=checkbox]').element.checked).toBe(false)
  expect(segundo.get('textarea').element.value).toBe('')

  expect(boton(segundo,'Aprobar y emitir boleto').attributes('disabled')).toBeDefined()
 })

 it('verifica primero el código y registra el abordaje solo al confirmarlo',async()=>{
  request.mockImplementation(async path=>
   path==='/panel/opciones'?{
    frecuencias:[],
    rutas:[],
    buses:[]
   }:
   path.startsWith('/panel/manifiesto')?[]:
   path==='/boletos/validar'?{
    reserva_id:8,
    pasajero:'Pasajero Prueba',
    asiento:4,
    tipo_pasajero:'GENERAL',
    origen:'Quito',
    destino:'Cuenca',
    bus:'01'
   }:
   path==='/boletos/abordar'?{
    reserva_id:8,
    pasajero:'Pasajero Prueba',
    asiento:4
   }:[]
  )

  const w=montar(Abordaje)

  await flushPromises()

  await w.get('input[autocomplete=off]').setValue(
   JSON.stringify({
    tipo:'boleto-interprovincial',
    codigo:'codigo-valido-123456789012345'
   })
  )

  await w.get('form').trigger('submit')
  await flushPromises()

  expect(w.text()).toContain('Boleto válido para hoy')

  expect(request.mock.calls.some(
   ([p])=>p==='/boletos/abordar'
  )).toBe(false)

  await boton(w,'Confirmar abordaje').trigger('click')
  await flushPromises()

  expect(w.text()).toContain('Acceso registrado')

  expect(request.mock.calls.filter(
   ([p])=>p==='/boletos/abordar'
  )).toHaveLength(1)
 })
})

describe('Gestión de catálogos',()=>{
 it('permite elegir cooperativa y ruta por nombre sin introducir IDs',async()=>{
  const {createRouter,createMemoryHistory}=await import('vue-router')

  const {default:Operacion}=await import('../src/views/admin/OperacionView.vue')

  const pinia=createPinia()
  const auth=useAuthStore(pinia)

  auth.usuario={
   nombre:'Admin',
   correo:'admin@example.test',
   rol:'admin'
  }

  auth.token='token'

  const router=createRouter({
   history:createMemoryHistory(),
   routes:[
    {
     path:'/admin/buses',
     component:{template:'<div></div>'}
    },
    {
     path:'/operacion',
     component:{template:'<div></div>'}
    }
   ]
  })

  await router.push('/admin/buses')
  await router.isReady()

  request.mockImplementation(async path=>
   path==='/panel/opciones'?{
    cooperativas:[
     {id:10,nombre:'Cooperativa Test'}
    ],
    buses:[
     {id:20,nombre:'01 · AAA-0001',cooperativa_id:10}
    ],
    rutas:[
     {id:30,nombre:'Quito → Cuenca'}
    ],
    frecuencias:[]
   }:
   path==='/ubicaciones'?{provincias:[]}:[]
  )

  const w=montar(Operacion,{
   props:{catalogo:'buses'},
   global:{
    plugins:[pinia,router],
    stubs:{RouterLink:stubLink}
   }
  })

  await flushPromises()

  await boton(w,'Nuevo registro').trigger('click')
  await nextTick()

  const dialog=w.findAll('dialog').find(
   d=>d.attributes('open')!==undefined
  )

  expect(dialog.get('select').text()).toContain('Cooperativa Test')
  expect(dialog.text()).not.toContain('ID de cooperativa')

  await dialog.get('button[aria-label="Cerrar diálogo"]').trigger('click')

  await router.push('/operacion?seccion=frecuencias')
  await flushPromises()

  expect(router.currentRoute.value.fullPath).toBe('/operacion?seccion=frecuencias')

  await boton(w,'Nuevo registro').trigger('click')
  await nextTick()

  const frecuencia=w.findAll('dialog').find(
   d=>d.attributes('open')!==undefined
  )

  expect(frecuencia.get('select[id$="-ruta_id"]').text()).toContain('Quito → Cuenca')

  expect(frecuencia.get('select[id$="-bus_id"]').text()).toContain('AAA-0001')
 })
})

it('mantiene contraste de texto AA en los colores base de ambos temas',()=>{
 function luminancia(hex){
  if(hex.length===4){
   hex='#'+hex.slice(1).split('').map(c=>c+c).join('')
  }

  const valores=[1,3,5]
   .map(i=>parseInt(hex.slice(i,i+2),16)/255)
   .map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4)

  return valores.reduce(
   (v,c,i)=>v+c*[.2126,.7152,.0722][i],
   0
  )
 }

 const temas=[
  css.slice(0,css.indexOf(':root[data-theme')),
  css.slice(css.indexOf(':root[data-theme'),css.indexOf('body{'))
 ]

 for(const tema of temas){
  const valores=Object.fromEntries(
   [...tema.matchAll(/--([\w-]+):(#[0-9a-f]{3,6})/g)]
    .map(m=>[m[1],m[2]])
  )

  for(const [texto,fondo] of [
   ['text','surface'],
   ['muted','surface'],
   ['muted','canvas'],
   ['brand','surface'],
   ['success','success-bg'],
   ['warning','warning-bg'],
   ['danger','danger-bg']
  ]){
   const [oscuro,claro]=[
    luminancia(valores[texto]),
    luminancia(valores[fondo])
   ].sort((a,b)=>a-b)

   expect((claro+.05)/(oscuro+.05)).toBeGreaterThanOrEqual(4.5)
  }
 }
})