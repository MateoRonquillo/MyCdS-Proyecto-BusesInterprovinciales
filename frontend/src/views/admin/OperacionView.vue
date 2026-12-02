<script setup>
import { computed, nextTick, onMounted, ref, useId, watch } from 'vue'
import { useRoute } from 'vue-router'
import { SECCIONES_ADMIN, SECCIONES_COOPERATIVA } from '../../router/catalogos'
import PanelLayout from '../../components/panel/PanelLayout.vue'
import AppModal from '../../components/ui/AppModal.vue'
import AppIcon from '../../components/ui/AppIcon.vue'
import SelectorImagen from '../../components/ui/SelectorImagen.vue'
import SelectorDestino from '../../components/cliente/SelectorDestino.vue'
import EditorDistribucion from '../../components/admin/EditorDistribucion.vue'
import HojaTrabajo from '../../components/admin/HojaTrabajo.vue'
import { useAuthStore } from '../../stores/auth'
import { useAppStore } from '../../stores/app'
import { request } from '../../services/http'
import { imagenCiudadUrl } from '../../services/api'
import { useDestinosStore } from '../../stores/destinos'
import { normalizar } from '../../utils/texto'
const props=defineProps({catalogo:{type:String,default:'buses'}})
const auth=useAuthStore(), destinos=useDestinosStore(), route=useRoute()
const app=useAppStore()
const admin=computed(()=>auth.rolFront==='ADMINISTRADOR')
const opciones=computed(()=>admin.value?SECCIONES_ADMIN:SECCIONES_COOPERATIVA)
const titulos={cooperativas:'Cooperativas',buses:admin.value?'Flota de transporte':'Mis Vehículos',rutas:'Rutas y recorridos',frecuencias:'Frecuencias',jornadas:'Hoja de trabajo',configuracion:'Identidad del servicio','mi-cooperativa':'Mi cooperativa'}
titulos.oficinistas='Oficinistas'
Object.assign(titulos, { ciudades:'Ciudades', 'modelos-bus':'Modelos de bus', 'grupos-bus':'Grupos de buses', 'plantillas-bus':'Plantillas de asientos', planificacion:'Hoja de trabajo', jornadas:'Hoja de trabajo', promociones:'Promociones' })
const descripciones={cooperativas:'Organiza las cooperativas que forman parte del servicio.',buses:'Unidades, características y distribución de asientos.',rutas:'Itinerarios claros, con tiempos y paradas intermedias.',frecuencias:'Conecta cada ruta con un bus, horario y tarifa.',jornadas:'Planifica las salidas y los días de parada de cada unidad.',configuracion:'Una identidad consistente en todos los puntos de contacto.','mi-cooperativa':'Identidad y datos de contacto de tu cooperativa.'}
Object.assign(descripciones, {
 ciudades:'Consulta el catálogo por provincia y añade localidades para usarlas en rutas y paradas.',
 oficinistas:'Crea cuentas para el personal de ventanilla y gestiona sus accesos.',
 'modelos-bus':'Define plantillas de capacidad, carrocería, chasis y asientos VIP.',
 'grupos-bus':'Agrupa unidades de una cooperativa por servicio, base o zona de operación.',
 'plantillas-bus':'Diseña la distribución de asientos que podrás reutilizar en la flota.',
})
const seccionValida=v=>props.catalogo==='mi-cooperativa'?'mi-cooperativa':opciones.value.includes(v)?v:props.catalogo
const tab=ref(seccionValida(route.query.seccion)), items=ref([]), error=ref(''), aviso=ref(''), cargando=ref(false), ocupado=ref(false)
const consultaRutas=computed(()=>tab.value==='rutas'&&admin.value)
const puedeEditar=item=>tab.value==='ciudades'?!item.base:tab.value!=='rutas'||(!admin.value&&!!item.cooperativa_id)
const edicion=ref(null), form=ref({}), paradas=ref([]), modal=ref(false), confirmar=ref(null), errorForm=ref(''), errorApoyo=ref(''), buscar=ref(''), pagina=ref(1)
const ficha=ref(null), errorFicha=ref('')
const erroresCampos=ref({})
const busesSeleccionados=ref([])
const idFormulario=useId()
const relaciones=ref({cooperativas:[],buses:[],rutas:[],frecuencias:[]}), geografia=ref([])
const catalogoCiudades=computed(()=>geografia.value.flatMap(provincia=>provincia.ciudades.map(ciudad=>({
 valor:ciudad.valor, ciudad:ciudad.nombre, provincia:provincia.nombre, provincia_id:provincia.id, alias:ciudad.alias,
}))))
const rutaAnterior=ref(null)
const ciudadImagen=ref(null), imagenPendiente=ref(null), errorImagenCiudad=ref('')
const leyendoImagenCiudad=ref(false), guardandoImagenCiudad=ref(false)
const imagenActualCiudad=computed(()=>ciudadImagen.value?.tiene_imagen?imagenCiudadUrl(ciudadImagen.value.id):null)

function abrirImagenCiudad(ciudad){
 ciudadImagen.value=ciudad
 imagenPendiente.value=imagenActualCiudad.value
 errorImagenCiudad.value=''
}

async function guardarImagenCiudad(){
 if(guardandoImagenCiudad.value||leyendoImagenCiudad.value||!ciudadImagen.value)return
 const ciudad=ciudadImagen.value
 guardandoImagenCiudad.value=true
 errorImagenCiudad.value=''
 try{
  await request(`/ciudades/${encodeURIComponent(ciudad.id)}/imagen`,{
   method:'PUT',body:JSON.stringify({imagen:imagenPendiente.value}),
  })
  if(ciudadImagen.value!==ciudad)return
  ciudad.tiene_imagen=!!imagenPendiente.value
  ciudadImagen.value=null
  aviso.value='Imagen de la ciudad actualizada.'
 }catch(e){
  if(ciudadImagen.value===ciudad)errorImagenCiudad.value=e.message
 }finally{
  guardandoImagenCiudad.value=false
 }
}
let claveParada=0
function nuevaParada(parada={}){
 return { clave:++claveParada, anterior:parada.ciudad, ciudad:parada.ciudad||'',
  horas:parada.minutos==null?0:Math.floor(parada.minutos/60),
  minutos:parada.minutos==null?'':parada.minutos%60,
  porcentaje_tarifa:parada.proporcion_tarifa==null?'':Number((parada.proporcion_tarifa*100).toFixed(6)) }
}
const hoy=new Date().toLocaleDateString('en-CA',{timeZone:'America/Guayaquil'}), fecha=ref(hoy)
const diasHoja=ref(7)
const camposEmpresa=[
 ['nombre','Nombre comercial'],['razon_social','Razón social'],['ruc','RUC'],['representante_legal','Representante legal'],
 ['permiso_operacion','Referencia del permiso de operación'],['activo','Cooperativa activa','checkbox'],
]
const camposContacto=[
 ['telefono','Teléfono','tel'],['correo_contacto','Correo administrativo','email'],['direccion','Dirección administrativa'],
 ['sitio_web','Sitio web','url'],['logo_url','Logo','imagen'],['color_principal','Color de identidad','color'],
]
const datosOpcionales=['telefono','correo_contacto','direccion','razon_social','ruc','representante_legal','permiso_operacion']
const reglasEmpresa={
 nombre:{min:2,max:100,ayuda:'Escribe el nombre que los pasajeros reconocerán al buscar viajes.'},
 razon_social:{min:2,max:150,ayuda:'Escribe la denominación registrada de la empresa.'},
 ruc:{max:13,patron:/^[0-9]{13}$/,mensaje:'Ingresa un RUC de 13 dígitos, sin espacios ni guiones.',ayuda:'Usa los 13 dígitos del RUC de la cooperativa.'},
 representante_legal:{min:2,max:150,ayuda:'Ingresa los nombres y apellidos del representante.'},
 permiso_operacion:{max:150,ayuda:'Ingresa el número o la referencia del documento de operación.'},
 telefono:{min:7,max:30,patron:/^\+?[0-9 ().-]+$/,mensaje:'Ingresa un teléfono con números. Puedes usar + al inicio, espacios, paréntesis o guiones.',ayuda:'Ejemplo: +593 99 123 4567.'},
 correo_contacto:{max:100,patron:/^[^\s@]+@[^\s@]+\.[^\s@]+$/,mensaje:'Ingresa un correo válido, por ejemplo contacto@ejemplo.com.',ayuda:'Usa la dirección del contacto administrativo.'},
 direccion:{max:255,ayuda:'Incluye calle, número y ciudad de la oficina.'},
 sitio_web:{max:255,mensaje:'Ingresa una dirección válida que empiece con https:// o http://.',ayuda:'Ejemplo: https://www.ejemplo.com.'},
 color_principal:{ayuda:'Selecciona el color de la cooperativa para la vista previa.'},
}
const relacionesOpcionales=['frecuencia_id','modelo_id','grupo_id','plantilla_id']
const camposDistribucion=[['capacidad_asientos','Capacidad de asientos','number'],['asientos_vip','Distribución de asientos','mapa']]
const camposModelo=[['chasis','Marca del chasis'],['carroceria','Marca de la carrocería'],...camposDistribucion]
const nombrePlantilla=ref(''), guardandoPlantilla=ref(false), creandoPlantilla=ref(false)
const capacidadMapa=computed(()=>Math.min(100,Math.max(0,Math.floor(Number(form.value.capacidad_asientos)||0))))
const vipMapa=computed(()=>String(form.value.asientos_vip||'').split(',').filter(Boolean).map(Number))

const credenciales=ref(null), claveVisible=ref(false), avisoCopia=ref('')
const etapaCoop=ref(0), tituloEtapa=ref(null), leyendoLogo=ref(false)
const etapaBus=ref(0)
const formularioBus=computed(()=>tab.value==='buses')
const datosBus=computed(()=>formularioBus.value&&etapaBus.value===0)
const rolesBus=[['chofer','Chofer'],['ayudante','Ayudante']]
const personalBus=ref({})
function prepararPersonal(item){
 personalBus.value=Object.fromEntries(rolesBus.map(([rol])=>[rol,{
  seleccion:item?.[`${rol}_id`]??'', nombre:'', correo:'', password:'',
 }]))
}
function personalDisponible(rol){
 return (relaciones.value.tripulacion||[]).filter(u=>u.rol===rol&&u.cooperativa_id===Number(form.value.cooperativa_id))
}
const etapasBus=['Datos y fotografía','Distribución de asientos']
const identidadUnica=computed(()=>['configuracion','mi-cooperativa'].includes(tab.value))
const altaCooperativa=computed(()=>tab.value==='cooperativas'&&!edicion.value)
const formularioCoop=computed(()=>['cooperativas','mi-cooperativa'].includes(tab.value))
const etapasCoop=computed(()=>altaCooperativa.value?['Datos de la empresa','Contacto e identidad','Revisión']:['Datos de la empresa','Contacto e identidad'])
const tituloModal=computed(()=>formularioCoop.value
 ? altaCooperativa.value?'Nueva cooperativa':`Editar · ${form.value.nombre || titulos[tab.value]}`
 : tab.value==='rutas' ? (edicion.value?'Editar ruta':'Nueva ruta')
 : `${edicion.value?'Editar':'Crear'} · ${titulos[tab.value]}`)
const etiquetaGuardar=computed(()=>{
 if(ocupado.value)return 'Guardando…'
 if(datosBus.value)return 'Continuar a asientos'
 if(formularioBus.value&&!edicion.value)return 'Registrar bus'
 if(formularioCoop.value && etapaCoop.value<etapasCoop.value.length-1)return 'Continuar'
 return altaCooperativa.value?'Crear cooperativa':'Guardar cambios'
})
function cerrarCredenciales(){
 credenciales.value=null
 claveVisible.value=false
 avisoCopia.value=''
}
async function copiarCredencial(campo){
 const actual=credenciales.value
 try {
  await navigator.clipboard.writeText(actual[campo])
  if(credenciales.value===actual)avisoCopia.value=campo==='correo'?'Correo copiado.':'Contraseña copiada.'
 } catch {
  if(credenciales.value===actual)avisoCopia.value='No se pudo copiar. Selecciona el texto para copiarlo manualmente.'
 }
}
const campos={
 oficinistas:[['nombre','Nombre completo'],['correo','Correo de acceso','email'],['password','Contraseña','password'],['activo','Cuenta activa','checkbox']],
 cooperativas:[...camposEmpresa,...camposContacto],
 'mi-cooperativa':[...camposEmpresa.filter(([key])=>key!=='activo'),...camposContacto],
 ciudades:[['nombre','Ciudad o localidad'],['provincia_id','Provincia','provincia'],['activo','Ciudad disponible','checkbox']],
 'modelos-bus':[['nombre','Nombre del modelo'],...camposModelo,['activo','Modelo disponible','checkbox']],
 'grupos-bus':[['nombre','Nombre del grupo'],['cooperativa_id','Cooperativa','relacion'],['activo','Grupo activo','checkbox']],
 'plantillas-bus':[['nombre','Nombre de la plantilla'],['cooperativa_id','Cooperativa','relacion'],...camposDistribucion,['activo','Plantilla activa','checkbox']],
 buses:[['placa','Placa'],['numero_disco','Número de disco'],['cooperativa_id','Cooperativa','relacion'],['grupo_id','Grupo de buses','relacion'],['modelo_id','Modelo de bus','relacion'],['chasis','Marca del chasis'],['carroceria','Marca de la carrocería'],['plantilla_id','Plantilla de asientos','relacion'],...camposDistribucion,['fotografia_url','Fotografía del bus','imagen'],['activo','Bus activo','checkbox']],
 rutas:[['origen','Ciudad de origen','ciudad'],['destino','Ciudad de destino','ciudad'],['duracion_estimada_horas','Duración del recorrido (horas)','number'],['activo','Ruta activa','checkbox']],
 frecuencias:[['ruta_id','Ruta','relacion'],['grupo_id','Grupo de buses','relacion'],['bus_id','Bus de referencia del grupo','relacion'],['fecha_inicio','Fecha de inicio','date'],['hora_salida','Hora de salida','time'],['precio','Tarifa completa (USD)','number'],['resolucion_ant','Referencia de resolución ANT'],['activo','Frecuencia activa','checkbox']],
 jornadas:[['fecha','Fecha de trabajo','date'],['bus_id','Bus','relacion'],['frecuencia_id','Frecuencia (vacío = día de parada)','relacion']],
 configuracion:[['nombre','Nombre del servicio'],['logo_url','Logo','imagen'],['color_principal','Color principal','color'],['soporte','Contacto de soporte'],['redes_sociales','Redes sociales'],['aviso_operativo','Aviso operativo público','aviso']],
}
const visibles=computed(()=>campos[tab.value]||[])
const cooperativaSesion=computed(()=>!admin.value&&['buses','grupos-bus','plantillas-bus'].includes(tab.value))
const busesCooperativa=computed(()=>(relaciones.value.buses||[]).filter(b=>b.cooperativa_id===Number(form.value.cooperativa_id)))
const busesDisponibles=computed(()=>busesCooperativa.value.filter(b=>b.activo!==false&&!b.grupo_id))
const busesDelGrupo=computed(()=>edicion.value?busesCooperativa.value.filter(b=>b.grupo_id===edicion.value):[])
const camposEtapa=computed(()=>{
 if(formularioBus.value){
  const asientos=['plantilla_id','asientos_vip']
  return visibles.value.filter(([campo])=>datosBus.value
   ? !['capacidad_asientos','fotografia_url',...asientos].includes(campo)&&
     (!cooperativaSesion.value||campo!=='cooperativa_id')&&
     (!form.value.modelo_id||!['chasis','carroceria'].includes(campo))
   : asientos.includes(campo))
 }
 if(!formularioCoop.value)return visibles.value.filter(([campo])=>campo!=='capacidad_asientos'&&(!cooperativaSesion.value||campo!=='cooperativa_id'))
 if(etapaCoop.value===0)return visibles.value.filter(([campo])=>camposEmpresa.some(([key])=>key===campo))
 return etapaCoop.value===1?camposContacto:[]
})
async function irEtapaBus(etapa){
 etapaBus.value=etapa
 errorForm.value=''
 await nextTick()
 tituloEtapa.value?.focus()
}
async function irEtapa(etapa, enfocar=true) {
 etapaCoop.value=etapa
 errorForm.value=''
 await nextTick()
 if(enfocar)tituloEtapa.value?.focus()
}
function reglaCampo(campo) {
 if(tab.value==='oficinistas')return {nombre:{max:100},correo:{max:100},password:{max:128,ayuda:edicion.value?'Déjala en blanco para conservar la contraseña actual.':'Usa al menos 12 caracteres.'}}[campo]
 if(formularioCoop.value)return reglasEmpresa[campo]
 if(formularioBus.value)return {
  placa:{ayuda:'Ej. ABC-0123. Puedes escribirla con o sin guion.'},
  numero_disco:{ayuda:'Identificador interno de la unidad. Ej. 01 o D01.',max:10},
  chasis:{max:80},carroceria:{max:80},
 }[campo]
}
function validarCampoEmpresa(campo, tipo) {
 const regla=reglasEmpresa[campo]
 if(!regla)return ''
 const valor=(form.value[campo] || '').trim()
 if(!valor)return campo==='nombre'?'Ingresa el nombre comercial de la cooperativa.':''
 if(regla.patron&&!regla.patron.test(valor))return regla.mensaje
 if(tipo==='url'){
  if(!/^https?:\/\//.test(valor))return regla.mensaje
  try {
   const url=new URL(valor)
   if(!['https:','http:'].includes(url.protocol))return regla.mensaje
  } catch { return regla.mensaje }
 }
 if(regla.min&&valor.length<regla.min)return `Ingresa al menos ${regla.min} caracteres.`
 if(regla.max&&valor.length>regla.max)return `Usa como máximo ${regla.max} caracteres.`
 return ''
}
function actualizarError(campo,tipo){
 if(erroresCampos.value[campo])erroresCampos.value[campo]=formularioBus.value
  ? validarIdentificadorBus(campo)
  : validarCampoEmpresa(campo,tipo)
}
function placaCanonica(valor){
 const partes=/^([A-Za-z]{3})(?:\s*-\s*|\s*)([0-9]{3,4})$/.exec(valor.trim())
 return partes&&Number(partes[2])?`${partes[1].toUpperCase()}-${partes[2].padStart(4,'0')}`:''
}
function revisarIdentificadorAlSalir(campo){
 if(datosBus.value&&['placa','numero_disco'].includes(campo)&&form.value[campo].trim())
  erroresCampos.value[campo]=validarIdentificadorBus(campo)
}
function validarIdentificadorBus(campo){
 const anterior=items.value.find(bus=>bus.id===edicion.value)
 const valor=form.value[campo].trim()
 const otros=items.value.filter(bus=>bus.id!==edicion.value)
 if(campo==='placa'){
  if(anterior?.placa===valor)return ''
  const placa=placaCanonica(valor)
  if(!placa)return 'Ingresa tres letras y cuatro dígitos, por ejemplo ABC-0123.'
  return otros.some(bus=>placaCanonica(bus.placa)===placa)?'Esta placa ya está registrada.':''
 }
 if(campo==='numero_disco'){
  const cooperativa=Number(form.value.cooperativa_id)
  if(anterior?.numero_disco===valor&&anterior.cooperativa_id===cooperativa)return ''
  if(!/^[A-Z0-9]{1,10}$/i.test(valor)||!/[0-9]/.test(valor))
   return 'Ingresa hasta 10 letras o números con al menos un dígito, por ejemplo 01 o D01.'
  if(otros.some(bus=>bus.cooperativa_id===cooperativa&&bus.numero_disco.toUpperCase()===valor.toUpperCase()))
   return 'Este número de disco ya está registrado en la cooperativa.'
 }
 return ''
}
async function marcarErrores(errores){
 const primero=Object.keys(errores)[0]
 if(!primero)return
 if(formularioCoop.value)await irEtapa(camposContacto.some(([campo])=>campo===primero)?1:0,false)
 erroresCampos.value=errores
 errorForm.value='Revisa los campos marcados antes de continuar.'
 await nextTick(()=>document.getElementById(`${idFormulario}-${primero}`)?.focus())
}
function mensajeValidacion(campo, detalle){
 const etiqueta=visibles.value.find(([key])=>key===campo)?.[1]
 if(detalle.type==='value_error')return detalle.message.replace(/^Value error, /,'')
 if(detalle.type==='missing')return `Completa el campo ${etiqueta.toLowerCase()}.`
 return reglaCampo(campo)?.mensaje || `Revisa el valor de ${etiqueta.toLowerCase()}.`
}
const filtrados=computed(()=>items.value.filter(item=>{
 if(tab.value==='ciudades'){
  const consulta=normalizar(buscar.value)
  return [item.nombre,item.provincia,...(item.alias||[])].some(valor=>normalizar(valor||'').includes(consulta))
 }
 const valores=Object.values(item)
 if(tab.value==='buses'){
  if(item.modelo_id)valores.push(nombreRelacion('modelos',item.modelo_id))
  if(item.grupo_id)valores.push(nombreRelacion('grupos',item.grupo_id))
 }
 return valores.some(v=>String(v??'').toLowerCase().includes(buscar.value.toLowerCase()))
}))
const paginas=computed(()=>Math.max(1,Math.ceil(filtrados.value.length/8)))
const filas=computed(()=>filtrados.value.slice((pagina.value-1)*8,pagina.value*8))
watch(buscar,()=>pagina.value=1)
watch(()=>form.value.bus_id,()=>{if(tab.value==='jornadas'&&form.value.frecuencia_id&&!opcionesCampo('frecuencia_id').some(f=>f.id===Number(form.value.frecuencia_id)))form.value.frecuencia_id=''})
function nombreRelacion(tipo,id){return relaciones.value[tipo]?.find(v=>v.id===id)?.nombre||`#${id}`}
function opcionesCampo(key){
 const unidadSeleccionada=relaciones.value.buses?.find(b=>b.id===Number(form.value.bus_id))
 const tabla={cooperativa_id:'cooperativas',bus_id:'buses',ruta_id:'rutas',frecuencia_id:'frecuencias',modelo_id:'modelos',grupo_id:'grupos',plantilla_id:'plantillas'}[key]
 return (relaciones.value[tabla]||[])
  .filter(v=>key!=='frecuencia_id'||!form.value.bus_id||(v.grupo_id?v.grupo_id===unidadSeleccionada?.grupo_id:v.bus_id===Number(form.value.bus_id)))
  .filter(v=>!['grupo_id','plantilla_id'].includes(key)||tab.value==='frecuencias'||v.cooperativa_id===Number(form.value.cooperativa_id))
  .filter(v=>key!=='bus_id'||tab.value!=='frecuencias'||!form.value.grupo_id||v.grupo_id===Number(form.value.grupo_id))
  .filter(v=>key!=='ruta_id'||v.cooperativa_id==null||!form.value.bus_id||
    v.cooperativa_id===relaciones.value.buses.find(b=>b.id===Number(form.value.bus_id))?.cooperativa_id)
  .filter(v=>v.activo!==false||v.id===Number(form.value[key]))
  .map(v=>({...v,nombre:v.nombre||`${nombreRelacion('rutas',v.ruta_id)} · ${v.hora_salida?.slice(0,5)}`}))
}
function cambiarRelacion(key) {
 if(key==='bus_id'&&tab.value==='frecuencias'&&form.value.ruta_id&&
    !opcionesCampo('ruta_id').some(r=>r.id===form.value.ruta_id))form.value.ruta_id=''
 if(key==='cooperativa_id'&&tab.value==='grupos-bus')busesSeleccionados.value=[]
 if(key==='cooperativa_id'&&tab.value==='buses'){
  prepararPersonal()
  const plantillaAnterior=form.value.plantilla_id
  for(const relacion of ['grupo_id','plantilla_id']){
   if(!opcionesCampo(relacion).some(op=>op.id===form.value[relacion]))form.value[relacion]=''
  }
  if(plantillaAnterior&&!form.value.plantilla_id){
   form.value.distribucion=null
   form.value.capacidad_asientos=''
   form.value.asientos_vip=''
   cambiarRelacion('plantilla_id')
  }
 }
 if(key==='grupo_id'&&tab.value==='frecuencias'&&form.value.grupo_id){
  form.value.bus_id=opcionesCampo('bus_id')[0]?.id||''
 }
 if(!['modelo_id','plantilla_id'].includes(key))return
 const modelo=opcionesCampo('modelo_id').find(m=>m.id===form.value.modelo_id)
 if(key==='modelo_id'&&modelo){
  form.value.chasis=modelo.chasis
  form.value.carroceria=modelo.carroceria
 }
 if(key==='modelo_id'&&form.value.plantilla_id)return
 const origen=opcionesCampo('plantilla_id').find(p=>p.id===form.value.plantilla_id)||modelo
 if(!origen)return
 form.value.capacidad_asientos=origen.capacidad_asientos
 form.value.asientos_vip=origen.asientos_vip
 form.value.distribucion=origen.distribucion||null
 errorForm.value=''
}
function actualizarDistribucion(distribucion){
 form.value.distribucion=distribucion
 form.value.capacidad_asientos=distribucion.asientos.length
 form.value.asientos_vip=distribucion.asientos.flatMap((a,i)=>a.tipo==='VIP'?[i+1]:[]).join(',')
 errorForm.value=''
}
function relacionRequerida(key){
 if(key==='grupo_id'&&!admin.value&&!edicion.value&&['buses','frecuencias'].includes(tab.value))return true
 return !relacionesOpcionales.includes(key)
}
async function guardarPlantillaDesdeBus(){
 if(guardandoPlantilla.value||!nombrePlantilla.value.trim()||!capacidadMapa.value||!form.value.cooperativa_id)return
 guardandoPlantilla.value=true
 errorForm.value=''
 try {
  const plantilla=await request('/plantillas-bus',{method:'POST',body:JSON.stringify({
   nombre:nombrePlantilla.value.trim(),...(admin.value?{cooperativa_id:Number(form.value.cooperativa_id)}:{}),
   capacidad_asientos:Number(form.value.capacidad_asientos),asientos_vip:form.value.asientos_vip,
   distribucion:form.value.distribucion,activo:true,
  })})
  await cargarRelaciones()
  form.value.plantilla_id=plantilla.id
  creandoPlantilla.value=false
 } catch(e){errorForm.value=e.message}
 finally {guardandoPlantilla.value=false}
}
async function verFicha(item){
 errorFicha.value=''
 ficha.value={id:item.id,nombre:item.nombre,cargando:true}
 try {
  const datos=await request(`/cooperativas/${item.id}/ficha`)
  if (ficha.value?.id===item.id) ficha.value=datos
 } catch (e) {
  if (ficha.value?.id===item.id) { ficha.value.cargando=false; errorFicha.value=e.message }
 }
}
let secuencia=0
async function cargar(){const n=++secuencia;cargando.value=true;error.value='';pagina.value=1
 try{const datos=await request(`/${tab.value}${tab.value==='jornadas'?`?fecha=${fecha.value}&dias=${diasHoja.value}`:''}`);if(n!==secuencia)return;items.value=identidadUnica.value?[datos]:datos}
 catch(e){if(n===secuencia){error.value=e.message;items.value=[]}}finally{if(n===secuencia)cargando.value=false}
}
async function cargarRelaciones(){relaciones.value=await request('/panel/opciones')}
async function cargarApoyos(){
 errorApoyo.value=''
 if(props.catalogo==='mi-cooperativa')return
 const resultados=await Promise.allSettled([cargarRelaciones(),request('/ubicaciones')])
 if(resultados[1].status==='fulfilled')geografia.value=resultados[1].value.provincias
 errorApoyo.value=resultados.filter(r=>r.status==='rejected').map(r=>r.reason.message).join(' ')
}
function recargarPlan(){return Promise.all([cargar(),cargarApoyos()])}
onMounted(async()=>{await cargarApoyos();await cargar()})
watch(tab,()=>{buscar.value='';aviso.value='';modal.value=false;ficha.value=null;confirmar.value=null;ciudadImagen.value=null;cerrarCredenciales();cargar()})
watch([()=>props.catalogo,()=>route.query.seccion],()=>{tab.value=seccionValida(route.query.seccion||props.catalogo)})
function nuevo(item=null){
 edicion.value=item?.id??null;errorForm.value=''
 busesSeleccionados.value=[]
 erroresCampos.value={}
 etapaCoop.value=0
 etapaBus.value=0
 if(formularioBus.value)prepararPersonal(item)
 creandoPlantilla.value=false
 nombrePlantilla.value=''
 form.value=Object.fromEntries(visibles.value.map(([key,,type])=>[key,item?.[key]??(type==='checkbox'?true:type==='color'?'#185a4d':'')]))
 form.value.distribucion=item?.distribucion||null
 leyendoLogo.value=false
 if(['buses','grupos-bus','plantillas-bus'].includes(tab.value)&&!admin.value&&!form.value.cooperativa_id)form.value.cooperativa_id=relaciones.value.cooperativas[0]?.id||''
 if(tab.value==='jornadas')form.value.fecha=item?.fecha||fecha.value
 rutaAnterior.value=tab.value==='rutas'?item:null
 paradas.value=(item?.paradas||[]).map(nuevaParada)
 modal.value=true
}
async function guardar(){if(ocupado.value)return;ocupado.value=true;errorForm.value=''
 try{const datos=Object.fromEntries(visibles.value.map(([key,,type])=>[key,['number','relacion'].includes(type)?(form.value[key]===''?null:Number(form.value[key])):type==='imagen'?(form.value[key]||null):type==='url'||datosOpcionales.includes(key)?(form.value[key].trim()||null):form.value[key]]))
 if(tab.value==='oficinistas')datos.password=datos.password||null
 if(formularioBus.value){
  for(const [rol] of rolesBus){
   const {seleccion,nombre,correo,password}=personalBus.value[rol]
   datos[rol]=seleccion==='nueva'?{nombre,correo,password}:seleccion||null
  }
 }
 const generandoCuenta=altaCooperativa.value
 if('capacidad_asientos' in datos)datos.distribucion=form.value.distribucion
 if(cooperativaSesion.value)delete datos.cooperativa_id
 if(tab.value==='grupos-bus')datos.bus_ids=datos.activo?busesSeleccionados.value:[]
 if(tab.value==='frecuencias'&&!datos.fecha_inicio)datos.fecha_inicio=null
 if(tab.value==='rutas')datos.paradas=paradas.value.map(p=>({ciudad:p.ciudad,minutos:Number(p.horas)*60+Number(p.minutos),proporcion_tarifa:Number(p.porcentaje_tarifa)/100}))
 const singleton=identidadUnica.value
 const resultado=await request(`/${tab.value}${edicion.value&&!singleton?`/${edicion.value}`:''}`,{method:singleton||edicion.value?'PUT':'POST',body:JSON.stringify(datos)})
 if(tab.value==='configuracion')await app.cargar()
 destinos.cargado=false;modal.value=false
 aviso.value=generandoCuenta?'Cooperativa y cuenta de administrador creadas.':'Los cambios se guardaron correctamente.'
 if(generandoCuenta&&resultado.credenciales){
  await nextTick()
  credenciales.value=resultado.credenciales
 }
 await Promise.all([cargar(),cargarApoyos()])
 }catch(e){
  const camposRegistrados=new Set(visibles.value.map(([key])=>key))
  const fallos=Object.fromEntries((e.details||[])
   .filter(d=>d.location?.length===2&&d.location[0]==='body'&&camposRegistrados.has(d.location[1]))
   .map(d=>[d.location[1],mensajeValidacion(d.location[1],d)]))
  if(formularioBus.value&&(Object.keys(fallos).some(campo=>!['capacidad_asientos','asientos_vip','plantilla_id'].includes(campo))||
    (e.details||[]).some(d=>rolesBus.some(([rol])=>d.location?.[1]===rol))||/chofer|ayudante/i.test(e.message)))await irEtapaBus(0)
  if(Object.keys(fallos).length)await marcarErrores(fallos)
  else errorForm.value=e.message
 }finally{ocupado.value=false}
}
async function enviarFormulario() {
 if(leyendoLogo.value)return
 if(datosBus.value){
  if(!edicion.value&&rolesBus.some(([rol])=>!personalBus.value[rol].seleccion)){
   errorForm.value='Asigna una cuenta de chofer y una cuenta de ayudante.'
   return
  }
  const fallos=Object.fromEntries(['placa','numero_disco'].map(campo=>[campo,validarIdentificadorBus(campo)]).filter(([,mensaje])=>mensaje))
  if(Object.keys(fallos).length)return marcarErrores(fallos)
  const anterior=items.value.find(bus=>bus.id===edicion.value)
  if(anterior?.placa!==form.value.placa.trim())form.value.placa=placaCanonica(form.value.placa)
  form.value.numero_disco=form.value.numero_disco.trim()
  erroresCampos.value={}
  return irEtapaBus(1)
 }
 if('capacidad_asientos' in form.value&&!capacidadMapa.value){
  errorForm.value='Agrega al menos un asiento a la distribución.'
  return
 }
 if(formularioCoop.value){
  const camposValidar=etapaCoop.value<etapasCoop.value.length-1?camposEtapa.value:visibles.value
  const fallos=Object.fromEntries(camposValidar.map(([key,,tipo])=>[key,validarCampoEmpresa(key,tipo)]).filter(([,mensaje])=>mensaje))
  if(Object.keys(fallos).length)return marcarErrores(fallos)
  erroresCampos.value={}
  if(etapaCoop.value<etapasCoop.value.length-1)return irEtapa(etapaCoop.value+1)
 }
 return guardar()
}
async function eliminar(){ocupado.value=true;errorForm.value='';try{await request(`/${tab.value}/${confirmar.value.id}`,{method:'DELETE'});destinos.cargado=false;confirmar.value=null;aviso.value=tab.value==='jornadas'?'Jornada eliminada.':'Registro desactivado. El historial se conserva.';await Promise.all([cargar(),cargarApoyos()])}catch(e){errorForm.value=e.message}finally{ocupado.value=false}}
function principal(item){return item.nombre||item.placa||(tab.value==='rutas'?`${item.origen} → ${item.destino}`:tab.value==='frecuencias'?nombreRelacion('rutas',item.ruta_id):nombreRelacion('buses',item.bus_id))}
function detalle(item){return tab.value==='buses'?`${nombreRelacion('cooperativas',item.cooperativa_id)} · Disco ${item.numero_disco}`:tab.value==='frecuencias'?`${nombreRelacion('buses',item.bus_id)} · ${item.resolucion_ant||'Sin referencia ANT'}`:tab.value==='rutas'?`${item.paradas?.length||0} paradas intermedias`:tab.value==='jornadas'?item.fecha:item.telefono||item.soporte||''}
</script>
<template><PanelLayout :titulo="tab==='mi-cooperativa'?'Configuración de la cooperativa':titulos[tab]" :descripcion="descripciones[tab]" :etiqueta="tab==='mi-cooperativa'?'Mi cooperativa':'Gestión de la operación'">
<template v-if="tab==='mi-cooperativa'" #navegacion="{abierta,cerrar}">
  <button v-if="abierta" type="button" class="sidebar-scrim" aria-label="Cerrar navegación" @click="cerrar"></button>
  <aside class="sidebar" :class="{abierta}">
    <RouterLink class="panel-nav-link" to="/cooperativa" @click="cerrar">← Volver al dashboard</RouterLink>
    <h2 class="titulo-ajustes-coop">Mi cooperativa</h2>
    <nav aria-label="Configuración de la cooperativa">
      <a href="#datos-empresa" class="panel-nav-link" @click="cerrar">Datos de la empresa</a>
      <a href="#contacto-identidad" class="panel-nav-link" @click="cerrar">Contacto e identidad</a>
    </nav>
  </aside>
</template>
<template #acciones><button v-if="!consultaRutas" class="btn-primary" :disabled="cargando||(identidadUnica?!items.length:!!errorApoyo)" @click="nuevo(identidadUnica?items[0]:null)"><AppIcon :name="identidadUnica?'settings':'building'" :size="17"/>{{ identidadUnica?'Editar identidad':tab==='cooperativas'?'Nueva cooperativa':tab==='rutas'?'Nueva ruta':tab==='oficinistas'?'Nuevo oficinista':'Nuevo registro' }}</button></template>
<div v-if="errorApoyo" class="alert error" role="alert">No se pudieron cargar las opciones de los formularios. {{ errorApoyo }} <button class="btn-quiet" @click="cargarApoyos">Reintentar opciones</button></div>
<div v-if="aviso" class="alert success" role="status">{{ aviso }}</div><div v-if="error" class="alert error" role="alert">{{ error }} <button class="btn-quiet" @click="cargar">Reintentar</button></div>
<template v-if="tab==='mi-cooperativa'">
  <p v-if="cargando" class="loading-state" role="status">Cargando configuración…</p>
  <div v-else-if="items[0]" class="perfil-cooperativa">
    <section v-for="[id, titulo, camposPerfil] in [['datos-empresa','Datos de la empresa',camposEmpresa], ['contacto-identidad','Contacto e identidad',camposContacto]]" :id="id" :key="id" tabindex="-1" class="card card-body">
      <h2>{{ titulo }}</h2>
      <dl class="detail-list">
        <template v-for="[campo, etiqueta] in camposPerfil" :key="campo">
          <div v-if="campo!=='activo'">
            <dt>{{ etiqueta }}</dt>
            <dd>
              <img v-if="campo==='logo_url' && items[0][campo]" class="logo-cooperativa" :src="items[0][campo]" alt="Logo de la cooperativa" referrerpolicy="no-referrer">
              <template v-else><span v-if="campo==='color_principal' && items[0][campo]" class="color-swatch" :style="{background:items[0][campo]}"></span>{{ items[0][campo] || 'Sin registrar' }}</template>
            </dd>
          </div>
        </template>
      </dl>
    </section>
  </div>
</template>
<template v-else>
<div class="toolbar"><div class="search-control"><AppIcon name="search" :size="17"/><input v-model="buscar" class="control" :aria-label="`Buscar en ${titulos[tab]}`" placeholder="Buscar en los registros…"></div><div class="toolbar-controls"><label v-if="tab==='jornadas'" class="form-field">Desde<input v-model="fecha" type="date" @change="fecha&&cargar()"></label><label v-if="tab==='jornadas'" class="form-field">Días a mostrar<select v-model.number="diasHoja" @change="fecha&&cargar()"><option :value="2">2 días</option><option :value="7">7 días</option><option :value="14">14 días</option></select></label><span class="small muted">{{ tab==='jornadas'?`${items.length} asignaciones`:`${filtrados.length} registros` }}</span><button class="icon-button" :disabled="cargando" aria-label="Actualizar registros" @click="cargar"><AppIcon name="refresh"/></button></div></div>
<p v-if="tab==='jornadas'" class="small muted">Cada fila corresponde a una ruta y horario; las columnas muestran las fechas. Los días de parada aparecen al final. Las asignaciones automáticas están identificadas.</p>
<HojaTrabajo v-if="tab==='jornadas'" :jornadas="items" :opciones="relaciones" :inicio="fecha" :dias="diasHoja" :buscar="buscar" :cargando="cargando" @actualizar="recargarPlan" @eliminar="confirmar=$event;errorForm=''"/>
<template v-else>
<section class="card"><div v-if="cargando" class="loading-state" role="status">Cargando registros…</div><div v-else-if="!filtrados.length" class="empty-state"><AppIcon name="search" :size="32"/><h3>{{ buscar?'No hay coincidencias':'Todavía no hay registros' }}</h3><p>{{ buscar?'Prueba con otro nombre o placa.':'Crea el primer registro para comenzar.' }}</p></div>
<div v-else class="table-scroll"><table class="data-table"><thead><tr><th>{{ tab==='buses'?'Unidad':'Registro' }}</th><th>Información</th><th>{{ tab==='jornadas'?'Asignación':'Estado' }}</th><th>Acciones</th></tr></thead><tbody><tr v-for="item in filas" :key="item.id"><td><button v-if="tab==='grupos-bus'&&!admin" type="button" class="btn-quiet grupo-enlace" @click="nuevo(item)">{{ principal(item) }}</button><strong v-else>{{ principal(item) }}</strong><small>{{ detalle(item) }}</small></td><td><template v-if="tab==='buses'"><strong>{{ item.capacidad_asientos }} asientos</strong><small>{{ item.chasis||'Chasis sin registrar' }} · {{ item.carroceria||'Carrocería sin registrar' }}</small><small v-if="item.modelo_id">{{ nombreRelacion('modelos',item.modelo_id) }}</small><small v-if="item.grupo_id">{{ nombreRelacion('grupos',item.grupo_id) }}</small></template><template v-else-if="tab==='frecuencias'"><strong class="numeric">{{ item.hora_salida?.slice(0,5) }}</strong><small>USD {{ item.precio.toFixed(2) }}</small></template><template v-else-if="tab==='rutas'"><strong>{{ item.duracion_estimada_horas }} horas</strong><small>{{ item.paradas?.map(p=>p.ciudad).join(' · ')||'Recorrido directo' }}</small></template><template v-else-if="tab==='jornadas'"><strong>{{ item.frecuencia_id?`${relaciones.frecuencias.find(f=>f.id===item.frecuencia_id)?.hora_salida?.slice(0,5)||'Frecuencia #'+item.frecuencia_id}`:'Día de parada' }}</strong></template><template v-else-if="tab==='oficinistas'">{{ item.correo }}</template><template v-else-if="tab==='ciudades'">{{ item.provincia || item.provincia_id }}</template><template v-else-if="['modelos-bus','plantillas-bus'].includes(tab)"><strong>{{ item.capacidad_asientos }} asientos</strong><small>{{ tab==='plantillas-bus'?`${item.distribucion?.pisos||1} piso(s) · ${item.distribucion?.servicios?.length||0} servicios`:[item.chasis,item.carroceria].filter(Boolean).join(' · ') }}</small></template><template v-else-if="tab==='grupos-bus'">{{ nombreRelacion('cooperativas',item.cooperativa_id) }}</template><template v-else><img v-if="item.logo_url" class="logo-cooperativa" :src="item.logo_url" alt="Logo" referrerpolicy="no-referrer"><span class="color-swatch" :style="{background:item.color_principal||'#185a4d'}"></span>{{ item.color_principal||'Sin color' }}<small v-if="item.correo_contacto">{{ item.correo_contacto }}</small><small v-if="item.direccion">{{ item.direccion }}</small></template></td><td><span class="status-badge" :class="item.activo===false?'danger':'success'"><i></i>{{ tab==='jornadas'?(item.frecuencia_id?'Salida asignada':'Parada'):item.activo===false?'Inactivo':'Activo' }}</span></td><td><div class="table-actions"><button v-if="tab==='ciudades'" type="button" class="btn-secondary" @click="abrirImagenCiudad(item)">{{ item.tiene_imagen ? 'Cambiar imagen' : 'Adjuntar imagen' }}</button><span v-if="!puedeEditar(item)" class="muted">{{ item.base ? 'Catálogo base' : 'Solo consulta' }}</span><button v-if="tab==='cooperativas'" class="btn-quiet" @click="verFicha(item)">Ver ficha</button><button v-if="tab!=='jornadas'&&puedeEditar(item)" class="btn-secondary" :disabled="!identidadUnica&&!!errorApoyo" @click="nuevo(item)">Editar</button><button v-if="!identidadUnica&&item.activo!==false&&puedeEditar(item)" class="btn-quiet" @click="confirmar=item;errorForm=''">{{ tab==='jornadas'?'Eliminar':tab==='cooperativas'?'Dar de baja':'Desactivar' }}</button></div></td></tr></tbody></table></div></section>
<div v-if="paginas>1" class="toolbar" style="margin-top:16px"><span class="small muted">Página {{ pagina }} de {{ paginas }}</span><div class="toolbar-controls"><button class="btn-secondary" :disabled="pagina===1" @click="pagina--">Anterior</button><button class="btn-secondary" :disabled="pagina===paginas" @click="pagina++">Siguiente</button></div></div>
</template>
</template>
</template>
<AppModal :abierto="modal" :titulo="tituloModal" :ocupado="ocupado||guardandoPlantilla||leyendoLogo" ancho @cerrar="modal=false">
<form :novalidate="formularioCoop" @submit.prevent="enviarFormulario">
<template v-if="formularioBus">
  <ol class="alta-pasos" aria-label="Pasos del registro del bus">
    <li v-for="(etapa,i) in etapasBus" :key="etapa" :aria-current="i===etapaBus?'step':undefined">
      <span>{{ i+1 }}</span>{{ etapa }}
    </li>
  </ol>
  <h3 ref="tituloEtapa" tabindex="-1" class="etapa-titulo">{{ etapasBus[etapaBus] }}</h3>
  <p v-if="!datosBus" class="small muted">{{ form.placa }} · Disco {{ form.numero_disco }}</p>
</template>
<template v-if="formularioCoop">
  <ol class="alta-pasos" aria-label="Pasos de la ficha">
    <li v-for="(etapa,i) in etapasCoop" :key="etapa" :aria-current="i===etapaCoop?'step':undefined">
      <span>{{ i+1 }}</span>{{ etapa }}
    </li>
  </ol>
  <h3 ref="tituloEtapa" tabindex="-1" class="etapa-titulo">{{ etapasCoop[etapaCoop] }}</h3>
</template>
<div v-if="errorForm" class="alert error" role="alert">{{ errorForm }}</div>
<div :class="{ 'alta-bus':datosBus }">
<div class="form-grid"><template v-for="[key,label,type] in camposEtapa" :key="key"><label v-if="type==='checkbox'" class="check-label full-width"><input v-model="form[key]" type="checkbox">{{ label }}</label><div v-else-if="type==='imagen'" class="full-width"><SelectorImagen v-if="modal" v-model="form[key]" :etiqueta="label" @leyendo="leyendoLogo=$event"/><p v-if="erroresCampos[key]" class="form-error" role="alert">{{ erroresCampos[key] }}</p></div><div v-else-if="type==='mapa'" class="editor-mapa full-width">
  <strong>{{ label }}</strong>
  <small v-if="tab==='modelos-bus'">Esta distribución se propone al seleccionar el modelo.</small>
  <small v-if="tab==='buses'">{{ form.plantilla_id?'El diseño parte de la plantilla seleccionada.':form.modelo_id?'El diseño parte de la distribución predeterminada del modelo.':'Configura una distribución para esta unidad.' }} Los ajustes se guardan en este bus.</small>
  <EditorDistribucion v-if="modal" :model-value="form.distribucion" :capacidad="capacidadMapa" :vip="vipMapa" @update:model-value="actualizarDistribucion"/>
  <button v-if="tab==='buses'&&capacidadMapa&&!creandoPlantilla" type="button" class="btn-secondary" @click="creandoPlantilla=true">Guardar diseño como plantilla</button>
  <div v-if="tab==='buses'&&creandoPlantilla" class="form-field">
    <input v-model.trim="nombrePlantilla" aria-label="Nombre de la plantilla nueva" placeholder="Nombre de la plantilla" maxlength="100">
    <button type="button" class="btn-secondary" :disabled="guardandoPlantilla||nombrePlantilla.length<2||!form.cooperativa_id" @click="guardarPlantillaDesdeBus">{{ guardandoPlantilla?'Guardando…':'Crear plantilla' }}</button>
  </div>
</div>
<div v-else-if="type==='ciudad'">
  <SelectorDestino v-if="modal" v-model="form[key]" :etiqueta="label" :catalogo="catalogoCiudades" :valor-anterior="rutaAnterior?.[key]" compacto/>
  <small v-if="erroresCampos[key]" class="campo-error" role="alert">{{ erroresCampos[key] }}</small>
</div>
<label v-else class="form-field"><span>{{ label }} <span v-if="formularioCoop && key==='nombre'" class="campo-obligatorio">(obligatorio)</span><small v-if="datosBus&&['modelo_id','chasis','carroceria'].includes(key)" class="muted"> (opcional)</small></span>
<select v-if="type==='relacion'" :id="`${idFormulario}-${key}`" :aria-invalid="erroresCampos[key] ? 'true' : undefined" :aria-describedby="erroresCampos[key] ? `${idFormulario}-${key}-error` : reglaCampo(key) ? `${idFormulario}-${key}-ayuda` : undefined" v-model="form[key]" :required="relacionRequerida(key)" @change="cambiarRelacion(key)"><option value="" :disabled="relacionRequerida(key)">{{ key==='frecuencia_id'?'Día de parada (sin frecuencia)':relacionesOpcionales.includes(key)?'Sin asignar':'Seleccionar…' }}</option><option v-for="op in opcionesCampo(key)" :key="op.id" :value="op.id">{{ op.nombre }}{{ op.activo===false?' (inactivo)':'' }}</option></select>
<select v-else-if="type==='provincia'" :id="`${idFormulario}-${key}`" :aria-invalid="erroresCampos[key] ? 'true' : undefined" :aria-describedby="erroresCampos[key] ? `${idFormulario}-${key}-error` : reglaCampo(key) ? `${idFormulario}-${key}-ayuda` : undefined" v-model="form[key]" required><option value="" disabled>Seleccionar provincia</option><option v-for="prov in geografia" :key="prov.id" :value="prov.id">{{ prov.nombre }}</option></select>
<textarea v-else-if="type==='aviso'" v-model.trim="form[key]" maxlength="280" rows="3" placeholder="Ej. cambios de terminal, cierres viales o desvíos"></textarea>

<input v-else :id="`${idFormulario}-${key}`" :aria-invalid="erroresCampos[key] ? 'true' : undefined" :aria-describedby="erroresCampos[key] ? `${idFormulario}-${key}-error` : reglaCampo(key) ? `${idFormulario}-${key}-ayuda` : undefined" v-model="form[key]" :type="type||'text'" :min="key==='capacidad_asientos'?1:type==='number'?'0.01':key==='fecha'?hoy:undefined" :max="key==='capacidad_asientos'?100:undefined" :step="key==='capacidad_asientos'?1:type==='number'?'any':undefined"  :minlength="type==='password'?12:undefined" :autocomplete="type==='password'?'new-password':undefined" :required="type==='password'?!edicion:key==='fecha_inicio'?!!form.grupo_id:!['logo_url','sitio_web','fotografia_url','chasis','carroceria','asientos_vip','soporte','redes_sociales',...datosOpcionales].includes(key)" :pattern="key==='ruc'?'[0-9]{13}':undefined"  :maxlength="reglaCampo(key)?.max" @input="actualizarError(key,type)" @blur="revisarIdentificadorAlSalir(key)" :inputmode="key==='ruc'?'numeric':undefined">
<small v-if="erroresCampos[key]" :id="`${idFormulario}-${key}-error`" class="campo-error">{{ erroresCampos[key] }}</small>
<small v-else-if="reglaCampo(key)" :id="`${idFormulario}-${key}-ayuda`">{{ reglaCampo(key).ayuda }}</small>
<small v-if="key==='fecha_inicio'">La hoja de trabajo permite asignaciones desde esta fecha.</small><small v-if="key==='resolucion_ant'">Registra la referencia del documento revisado por la cooperativa.</small></label></template>
<fieldset v-if="tab==='grupos-bus'" class="buses-grupo full-width">
  <legend>Buses del grupo</legend>
  <ul v-if="busesDelGrupo.length" class="buses-asignados">
    <li v-for="bus in busesDelGrupo" :key="bus.id">{{ bus.nombre }}{{ bus.activo===false?' (inactivo)':'' }}</li>
  </ul>
  <template v-if="form.cooperativa_id">
    <h4>Buses disponibles</h4>
    <p v-if="!form.activo" class="information-note warning">Activa el grupo para incorporar buses.</p>
    <p v-else-if="!busesDisponibles.length" class="muted">No hay buses activos sin grupo. Puedes asignar una unidad al registrarla en Mi flota.</p>
    <template v-else>
      <p class="muted">Marca las unidades que quieres incorporar al guardar.</p>
      <div class="buses-disponibles">
        <label v-for="bus in busesDisponibles" :key="bus.id" class="check-label">
          <input v-model="busesSeleccionados" type="checkbox" :value="bus.id"> {{ bus.nombre }}
        </label>
      </div>
    </template>
  </template>
  <p v-else class="muted">Selecciona una cooperativa para ver sus buses.</p>
</fieldset>
<p v-if="formularioCoop&&etapaCoop===0&&form.activo===false" class="information-note warning full-width">Mientras esté inactiva, la cooperativa no podrá iniciar sesión ni ofrecer viajes.</p>
<div v-if="formularioCoop&&etapaCoop===1" class="cooperativa-preview full-width" :style="{borderInlineStartColor:form.color_principal}">
  <img v-if="form.logo_url" :src="form.logo_url" alt="" referrerpolicy="no-referrer">
  <AppIcon v-else name="building" :size="28"/>
  <div><small class="muted">Vista previa de identidad</small><strong>{{ form.nombre || 'Nombre de la cooperativa' }}</strong></div>
</div>
<dl v-if="altaCooperativa&&etapaCoop===2" class="detail-list full-width">
  <div><dt>Cooperativa</dt><dd>{{ form.nombre }}</dd></div>
  <div v-if="form.razon_social"><dt>Razón social</dt><dd>{{ form.razon_social }}</dd></div>
  <div v-if="form.ruc"><dt>RUC</dt><dd>{{ form.ruc }}</dd></div>
  <div v-if="form.permiso_operacion"><dt>Permiso de operación</dt><dd>{{ form.permiso_operacion }}</dd></div>
  <div v-if="form.correo_contacto"><dt>Correo administrativo</dt><dd>{{ form.correo_contacto }}</dd></div>
  <div v-if="form.telefono"><dt>Teléfono</dt><dd>{{ form.telefono }}</dd></div>
  <div v-if="form.direccion"><dt>Dirección administrativa</dt><dd>{{ form.direccion }}</dd></div>
  <div><dt>Estado inicial</dt><dd>{{ form.activo?'Activa':'Inactiva' }}</dd></div>
</dl>
<p v-if="altaCooperativa&&etapaCoop===2" class="information-note full-width">Al crear la cooperativa se generarán su correo de acceso y su contraseña inicial.</p>
<div v-if="tab==='rutas'" class="full-width"><div class="toolbar"><h3 style="font-size:13px;margin:0">Paradas intermedias</h3><button type="button" class="btn-secondary" @click="paradas.push(nuevaParada())">Añadir parada</button></div><div v-for="(p,i) in paradas" :key="p.clave" class="stop-row"><SelectorDestino v-if="modal" v-model="p.ciudad" :etiqueta="`Ciudad de la parada ${i+1}`" :catalogo="catalogoCiudades" :valor-anterior="p.anterior" compacto/><fieldset class="tiempo-parada"><legend>Tiempo desde origen</legend><label class="form-field">Horas<input v-model="p.horas" :aria-label="`Horas desde origen, parada ${i+1}`" type="number" min="0" max="47" step="1" required></label><label class="form-field">Minutos<input v-model="p.minutos" :aria-label="`Minutos desde origen, parada ${i+1}`" type="number" :min="Number(p.horas)>0?0:1" max="59" step="1" required></label></fieldset><label class="form-field">Tarifa acumulada (%)<input v-model="p.porcentaje_tarifa" :aria-label="`Porcentaje de tarifa, parada ${i+1}`" type="number" min="0.1" max="99.9" step="0.1" required><small>Ingresa el porcentaje acumulado desde el origen. Por ejemplo: 25 para 25 %.</small></label><button class="btn-quiet" type="button" :aria-label="`Quitar parada ${i+1}`" @click="paradas.splice(i,1)">Quitar</button></div><p v-if="!paradas.length" class="small muted">Sin paradas: recorrido directo.</p></div>
</div>
<aside v-if="datosBus" aria-label="Vista previa de la fotografía">
  <SelectorImagen v-if="modal" v-model="form.fotografia_url" etiqueta="Fotografía del bus (opcional)" amplia @leyendo="leyendoLogo=$event"/>
  <p v-if="erroresCampos.fotografia_url" class="form-error" role="alert">{{ erroresCampos.fotografia_url }}</p>
</aside>
<section v-if="modal&&datosBus" class="personal-bus full-width" aria-labelledby="tripulacion-bus">
  <h3 id="tripulacion-bus">Tripulación</h3>
  <p class="muted">Selecciona una cuenta de la cooperativa o crea una para cada función.</p>
  <div class="form-grid">
    <fieldset v-for="[rol,etiqueta] in rolesBus" :key="rol" class="card card-body">
      <legend>{{ etiqueta }}</legend>
      <label class="form-field">Cuenta de {{ rol }}
        <select v-model="personalBus[rol].seleccion" :required="!edicion">
          <option value="">{{ edicion ? 'Sin asignar' : 'Seleccionar…' }}</option>
          <option value="nueva">Crear cuenta</option>
          <option v-for="cuenta in personalDisponible(rol)" :key="cuenta.id" :value="cuenta.id">{{ cuenta.nombre }}</option>
          <option v-if="typeof personalBus[rol].seleccion==='number'&&!personalDisponible(rol).some(c=>c.id===personalBus[rol].seleccion)"
            :value="personalBus[rol].seleccion">Cuenta asignada no disponible</option>
        </select>
      </label>
      <template v-if="personalBus[rol].seleccion==='nueva'">
        <label class="form-field">Nombre del {{ rol }}<input v-model.trim="personalBus[rol].nombre" required minlength="2" maxlength="100"></label>
        <label class="form-field">Correo del {{ rol }}<input v-model.trim="personalBus[rol].correo" type="email" required maxlength="100"></label>
        <label class="form-field">Contraseña inicial<input v-model="personalBus[rol].password" type="password" autocomplete="new-password" required minlength="12" maxlength="128"><small>Mínimo 12 caracteres.</small></label>
      </template>
    </fieldset>
  </div>
</section>
</div>
<div class="form-actions">
  <button v-if="formularioBus&&!datosBus" type="button" class="btn-secondary" :disabled="ocupado||guardandoPlantilla" @click="irEtapaBus(0)">Atrás</button>
  <button v-else type="button" class="btn-secondary" :disabled="ocupado||leyendoLogo" @click="formularioCoop&&etapaCoop>0?irEtapa(etapaCoop-1):modal=false">{{ formularioCoop&&etapaCoop>0?'Atrás':'Cancelar' }}</button>
  <button class="btn-primary" :disabled="ocupado||guardandoPlantilla||leyendoLogo">{{ etiquetaGuardar }}</button>
</div></form></AppModal>
<AppModal :abierto="!!credenciales" titulo="Credenciales de la cooperativa" @cerrar="cerrarCredenciales">
  <template v-if="credenciales">
    <p>Guarda la contraseña antes de cerrar. El correo generado funciona como usuario de acceso.</p>
    <dl class="detail-list credenciales">
      <div>
        <dt>Correo de acceso</dt><dd><code>{{ credenciales.correo }}</code></dd>
        <button class="btn-secondary" type="button" @click="copiarCredencial('correo')">Copiar correo</button>
      </div>
      <div>
        <dt>Contraseña inicial</dt><dd><code>{{ claveVisible ? credenciales.password : '••••••••••••' }}</code></dd>
        <button class="btn-quiet" type="button" @click="claveVisible=!claveVisible">{{ claveVisible?'Ocultar':'Mostrar' }}</button>
        <button class="btn-secondary" type="button" @click="copiarCredencial('password')">Copiar contraseña</button>
      </div>
    </dl>
    <p v-if="avisoCopia" class="small" role="status">{{ avisoCopia }}</p>
    <div class="form-actions"><button class="btn-primary" type="button" @click="cerrarCredenciales">Cerrar</button></div>
  </template>
</AppModal>
<AppModal :abierto="!!confirmar" :titulo="tab==='jornadas'?'Eliminar jornada':'Desactivar registro'" :ocupado="ocupado" @cerrar="confirmar=null"><p class="muted">{{ tab==='jornadas'?'Se retirará esta asignación de la hoja de trabajo.':'El registro dejará de estar disponible para nuevas operaciones. Su historial se conservará.' }}</p><p v-if="errorForm" class="alert error" role="alert">{{ errorForm }}</p><div class="form-actions"><button class="btn-secondary" :disabled="ocupado" @click="confirmar=null">Volver</button><button class="btn-danger" :disabled="ocupado" @click="eliminar">{{ ocupado?'Procesando…':'Confirmar' }}</button></div></AppModal>
<AppModal :abierto="!!ficha" :titulo="ficha?.nombre || 'Ficha de cooperativa'" @cerrar="ficha=null">
  <p v-if="ficha?.cargando" role="status">Cargando ficha…</p>
  <p v-else-if="errorFicha" role="alert" class="alert error">{{ errorFicha }}</p>
  <template v-else-if="ficha">
    <dl class="detail-list">
      <div><dt>Estado</dt><dd>{{ ficha.activo?'Activa':'Dada de baja' }}</dd></div>
      <div><dt>Razón social</dt><dd>{{ ficha.razon_social || 'Sin registrar' }}</dd></div>
      <div><dt>RUC</dt><dd>{{ ficha.ruc || 'Sin registrar' }}</dd></div>
      <div><dt>Representante legal</dt><dd>{{ ficha.representante_legal || 'Sin registrar' }}</dd></div>
      <div><dt>Permiso de operación</dt><dd>{{ ficha.permiso_operacion || 'Sin registrar' }}</dd></div>
      <div><dt>Teléfono</dt><dd>{{ ficha.telefono || 'Sin registrar' }}</dd></div>
      <div><dt>Correo</dt><dd>{{ ficha.correo_contacto || 'Sin registrar' }}</dd></div>
      <div><dt>Dirección</dt><dd>{{ ficha.direccion || 'Sin registrar' }}</dd></div>
      <div v-if="ficha.sitio_web"><dt>Sitio web</dt><dd><a :href="ficha.sitio_web" target="_blank" rel="noopener noreferrer">{{ ficha.sitio_web }}</a></dd></div>
      <div><dt>Buses activos</dt><dd>{{ ficha.buses_activos }}</dd></div>
      <div><dt>Frecuencias activas</dt><dd>{{ ficha.frecuencias_activas }}</dd></div>
    </dl>
    <h3>Administradores</h3>
    <p v-if="!ficha.administradores.length" class="muted">Sin cuentas asignadas.</p>
    <ul v-else>
      <li v-for="cuenta in ficha.administradores" :key="cuenta.correo">{{ cuenta.nombre }} · {{ cuenta.correo }}{{ cuenta.activo?'':' (inactiva)' }}</li>
    </ul>
  </template>
</AppModal>
<AppModal :abierto="!!ciudadImagen" :titulo="`Imagen de ${ciudadImagen?.nombre || 'la ciudad'}`"
  :ocupado="leyendoImagenCiudad||guardandoImagenCiudad" @cerrar="ciudadImagen=null">
  <template v-if="ciudadImagen">
    <SelectorImagen :key="ciudadImagen.id" v-model="imagenPendiente" etiqueta="Imagen de la ciudad" amplia
      @leyendo="leyendoImagenCiudad=$event"/>
    <p v-if="errorImagenCiudad" class="alert error" role="alert">{{ errorImagenCiudad }}</p>
    <div class="form-actions">
      <button type="button" class="btn-primary"
        :disabled="leyendoImagenCiudad||guardandoImagenCiudad||imagenPendiente===imagenActualCiudad"
        @click="guardarImagenCiudad">{{ guardandoImagenCiudad?'Guardando…':'Guardar imagen' }}</button>
    </div>
  </template>
</AppModal>
</PanelLayout></template>
<style scoped>.color-swatch{display:inline-block;width:13px;height:13px;border:1px solid var(--border);border-radius:3px;vertical-align:-2px;margin-right:8px}.stop-row{display:grid;grid-template-columns:1.4fr 1fr 1fr auto;gap:12px;margin-bottom:16px;border:1px solid var(--border);border-radius:6px;padding:14px}.tiempo-parada{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0;padding:0;border:0;min-width:0}.tiempo-parada legend{font-size:12px;font-weight:650;margin-bottom:8px}.stop-row .btn-quiet{align-self:start;margin-top:20px}@media(max-width:760px){.stop-row{grid-template-columns:1fr}.stop-row .btn-quiet{margin:0}}
.logo-cooperativa { display: block; width: 48px; height: 48px; object-fit: contain; margin-bottom: 8px }
.credenciales>div { display: flex; flex-wrap: wrap; justify-content: flex-start; align-items: center; gap: 8px }
.credenciales dd { width: 100%; text-align: left; overflow-wrap: anywhere }
.editor-mapa { display:grid; gap:10px }
.personal-bus { grid-column:1/-1; }
.personal-bus h3 { margin:0; }
.personal-bus fieldset { min-width:0; display:grid; gap:12px; }
.alta-bus { display:grid; grid-template-columns:minmax(0, 1fr) minmax(0, 1fr); gap:24px; align-items:start; }
@media (max-width:720px) { .alta-bus { grid-template-columns:1fr; gap:16px; } }
.buses-grupo { min-width:0; margin:0; padding:16px; border:1px solid var(--border); border-radius:9px }
.buses-grupo legend { padding:0 6px; font-weight:650 }
.buses-grupo h4 { margin:8px 0 4px }
.buses-grupo p { margin:6px 0 }
.buses-disponibles, .buses-asignados { max-height:210px; overflow:auto; display:grid; gap:8px; }
.form-field:has(.editor-mapa) { grid-column:1/-1 }
.form-field .campo-error { color: var(--danger); font-weight: 600; }
.form-field [aria-invalid="true"] { border-color: var(--danger); background: var(--danger-bg); }
.campo-obligatorio { color: var(--muted); font-weight: 400; }
.perfil-cooperativa { display:grid; max-width:820px; gap:16px; }
.perfil-cooperativa h2 { margin:0 0 16px; font-size:17px; }
.perfil-cooperativa dd { overflow-wrap:anywhere; min-width:0; }
.grupo-enlace { color:var(--brand); font-weight:650; }
.titulo-ajustes-coop { margin:18px 12px 14px; font-size:20px; }
.sidebar-scrim { border:0; padding:0; }
.alta-pasos { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 20px; padding: 0; list-style: none; }
.alta-pasos li { display: flex; align-items: center; gap: 6px; padding: 6px 10px; border: 1px solid var(--border); border-radius: 8px; color: var(--muted); font-size: 12px; }
.alta-pasos li[aria-current="step"] { border-color: var(--brand); background: var(--brand-soft); color: var(--brand); font-weight: 650; }
.alta-pasos span { display: grid; place-items: center; min-width: 20px; height: 20px; background: var(--surface-soft); border-radius: 50%; }
.etapa-titulo { margin: 0 0 18px; }
.cooperativa-preview { display: flex; align-items: center; gap: 12px; padding: 14px; background: var(--surface-soft); border: 1px solid var(--border); border-inline-start: 4px solid; border-radius: 9px; }
.cooperativa-preview img { width: 44px; height: 44px; object-fit: contain; }
.cooperativa-preview strong, .cooperativa-preview small { display: block; }
</style>
