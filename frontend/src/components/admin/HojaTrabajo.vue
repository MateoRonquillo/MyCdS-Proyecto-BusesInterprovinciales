<script setup>
import { computed, ref } from 'vue'
import AppIcon from '../ui/AppIcon.vue'
import AppModal from '../ui/AppModal.vue'
import { normalizar } from '../../utils/texto'
import { request } from '../../services/http'

const props = defineProps({
  jornadas:{type:Array,default:()=>[]}, opciones:{type:Object,default:()=>({})},
  inicio:{type:String,required:true}, dias:{type:Number,default:7},
  buscar:{type:String,default:''}, cargando:Boolean,
})
const emit = defineEmits(['eliminar','actualizar'])
const mostrarInactivas=ref(false)
const grupoElegido=ref(''), accion=ref(''), seleccion=ref({}), formulario=ref({})
const ocupado=ref(false), error=ref(''), aviso=ref(''), planesReemplazo=ref([])
const circuitos=computed(()=>props.opciones.circuitos||[])
const pares=computed(()=>circuitos.value.flatMap(c=>c.pares.map(p=>({...p,grupo_id:c.grupo_id}))))
const pendientes=computed(()=>pares.value.filter(p=>!p.vuelta_id&&(!grupoElegido.value||p.grupo_id===Number(grupoElegido.value))))
const siguienteDia=(fecha,delta=1)=>{const d=new Date(`${fecha}T00:00:00Z`);d.setUTCDate(d.getUTCDate()+delta);return d.toISOString().slice(0,10)}
const frecuencia=id=>(props.opciones.frecuencias||[]).find(f=>f.id===id)
const grupoNombre=id=>(props.opciones.grupos||[]).find(g=>g.id===id)?.nombre||`Grupo #${id}`
const salidasParaParada=computed(()=>planesReemplazo.value.filter(j=>j.fecha===seleccion.value.fecha&&j.frecuencia_id!=null&&
  pares.value.some(p=>p.ida_id===j.frecuencia_id&&p.vuelta_id&&p.grupo_id===bus(seleccion.value.bus_id)?.grupo_id)&&j.bus_id!==seleccion.value.bus_id))
const paradaDisponible=computed(()=>[seleccion.value.fecha,siguienteDia(seleccion.value.fecha||props.inicio)].every(d=>
  planesReemplazo.value.filter(j=>j.fecha===d&&j.bus_id===seleccion.value.bus_id).length===1))
async function abrirBus(fila,jornada,fecha){
  if(fila.par?.vuelta_id&&frecuencia(fila.clave)?.activo!==false){
    await abrir('reemplazo',{ida_id:fila.par.ida_id,grupo_id:fila.grupo_id,
      fecha:fila.esIda?fecha:siguienteDia(fecha,-1),bus_id:jornada.bus_id})
  }else await abrir(fila.clave==='paradas'?'busParada':'detalle',{fecha,bus_id:jornada.bus_id,jornada})
}
async function usarParada(jornada){
  const sustituto=seleccion.value.bus_id, fecha=seleccion.value.fecha
  await abrir('reemplazo',{ida_id:jornada.frecuencia_id,grupo_id:bus(sustituto)?.grupo_id,fecha,bus_id:jornada.bus_id})
  if(candidatos.value.some(b=>b.id===sustituto))formulario.value.bus_id=sustituto
}
const fechaIda=computed(()=>seleccion.value.fecha||props.inicio)
const candidatos=computed(()=>{
  const grupo=seleccion.value.grupo_id
  const retornos=new Set(pares.value.filter(p=>p.grupo_id===grupo).map(p=>p.vuelta_id))
  return (props.opciones.buses||[]).filter(b=>b.activo!==false&&b.grupo_id===grupo&&b.id!==seleccion.value.bus_id&&
    planesReemplazo.value.some(j=>j.fecha===fechaIda.value&&j.bus_id===b.id&&j.frecuencia_id==null)&&
    [fechaIda.value,siguienteDia(fechaIda.value)].every(d=>planesReemplazo.value.filter(j=>j.fecha===d&&j.bus_id===b.id).length===1)&&
    !planesReemplazo.value.some(j=>j.fecha===fechaIda.value&&j.bus_id===b.id&&retornos.has(j.frecuencia_id)))
})
async function abrir(tipo, datos={}) {
  accion.value=tipo;seleccion.value=datos;error.value='';aviso.value=''
  formulario.value={bus_id:'',dias:2,hora_salida:frecuencia(datos.ida_id)?.hora_salida?.slice(0,5)||'08:00',
    precio:frecuencia(datos.ida_id)?.precio||'',resolucion_ant:''}
  if(tipo==='reemplazo'||tipo==='busParada'){
    ocupado.value=true;planesReemplazo.value=[]
    try{planesReemplazo.value=await request(`/jornadas?fecha=${datos.fecha}&dias=2`)}catch(e){error.value=e.message}
    finally{ocupado.value=false}
  }
}
async function guardarAccion(){
  if(ocupado.value)return
  ocupado.value=true;error.value=''
  try{
    if(accion.value==='regreso')await request(`/frecuencias/${seleccion.value.ida_id}/regreso`,{method:'POST',body:JSON.stringify({hora_salida:formulario.value.hora_salida,precio:Number(formulario.value.precio),resolucion_ant:formulario.value.resolucion_ant})})
    else if(accion.value==='rotacion')await request(`/jornadas/rotacion?grupo_id=${grupoElegido.value}&fecha=${props.inicio}&dias=${props.dias}`,{method:'POST'})
    else if(accion.value==='parada')await request('/jornadas/paradas',{method:'POST',body:JSON.stringify({fecha:seleccion.value.fecha,bus_id:Number(formulario.value.bus_id),dias:Number(formulario.value.dias)})})
    else if(accion.value==='reemplazo')await request('/jornadas/reemplazo',{method:'POST',body:JSON.stringify({fecha:seleccion.value.fecha,frecuencia_id:seleccion.value.ida_id,esperado_bus_id:seleccion.value.bus_id,bus_id:Number(formulario.value.bus_id)})})
    aviso.value=accion.value==='reemplazo'?'Ida y regreso sustituidos. La rotación futura conserva las nuevas posiciones.':'Planificación guardada correctamente.'
    accion.value='';emit('actualizar')
  }catch(e){error.value=e.message}finally{ocupado.value=false}
}
const fechas = computed(() => {
  const base = new Date(`${props.inicio}T00:00:00Z`)
  if (Number.isNaN(base.getTime())) return []
  return Array.from({length:props.dias}, (_, i) => {
    const fecha=new Date(base)
    fecha.setUTCDate(base.getUTCDate()+i)
    return fecha.toISOString().slice(0,10)
  })
})
const fechaCorta = valor => valor.split('-').reverse().join('-')
const bus = id => (props.opciones.buses||[]).find(b=>b.id===id)
const nombreBus = id => bus(id)?.nombre || `Bus #${id}`
const discoBus = id => nombreBus(id).split(' · ')[0]
const ruta = f => (props.opciones.rutas||[]).find(r=>r.id===f?.ruta_id)?.nombre || (f?`Ruta #${f.ruta_id}`:'Frecuencia sin datos')
const filas = computed(() => {
  const frecuencias = new Map((props.opciones.frecuencias||[]).map(f=>[f.id,f]))
  const filas = new Map()
  function fila(frecuenciaId) {
    const clave = frecuenciaId ?? 'paradas'
    if (!filas.has(clave)) {
      const f=frecuencias.get(frecuenciaId)
      const par=pares.value.find(p=>p.ida_id===frecuenciaId||p.vuelta_id===frecuenciaId)
      filas.set(clave, {clave, ruta:frecuenciaId==null?'Buses en parada':f?ruta(f):`Frecuencia #${frecuenciaId}`,
        hora:f?.hora_salida?.slice(0,5)||'', grupo:(props.opciones.grupos||[]).find(g=>g.id===f?.grupo_id)?.nombre||'',
        grupo_id:f?.grupo_id, par, esIda:par?.ida_id===frecuenciaId,
        celdas:new Map(fechas.value.map(fecha=>[fecha,new Map()]))})
    }
    return filas.get(clave)
  }
  for (const f of frecuencias.values()) {
    if ((mostrarInactivas.value||f.activo!==false)&&(!grupoElegido.value||f.grupo_id===Number(grupoElegido.value))) fila(f.id)
  }
  for (const jornada of props.jornadas) {
    if (!fechas.value.includes(jornada.fecha)) continue
    if(!mostrarInactivas.value&&frecuencias.get(jornada.frecuencia_id)?.activo===false)continue
    if(grupoElegido.value&&bus(jornada.bus_id)?.grupo_id!==Number(grupoElegido.value))continue
    const celda=fila(jornada.frecuencia_id).celdas.get(jornada.fecha)
    const anterior=celda.get(jornada.bus_id)
    if (!anterior || (anterior.automatica&&!jornada.automatica)) celda.set(jornada.bus_id,jornada)
  }
  fila(null)
  const orden=new Map(pares.value.flatMap((p,i)=>[[p.ida_id,i*2],[p.vuelta_id,i*2+1]]))
  const consulta=normalizar(props.buscar)
  return [...filas.values()].filter(f=>!consulta||normalizar([
    f.ruta,f.hora,f.grupo,...[...f.celdas.values()].flatMap(c=>[...c.values()].map(j=>nombreBus(j.bus_id))),
  ].join(' ')).includes(consulta)).sort((a,b)=>{
    if (a.clave==='paradas') return 1
    if (b.clave==='paradas') return -1
    return Number(!a.par)-Number(!b.par)||(a.grupo_id||0)-(b.grupo_id||0)||(orden.get(a.clave)??9999)-(orden.get(b.clave)??9999)||a.ruta.localeCompare(b.ruta,'es')||a.hora.localeCompare(b.hora)
  })
})
</script>

<template>
<section class="card hoja-trabajo" aria-label="Planificación por ruta y fecha">
  <div class="controles-plan">
    <label class="form-field">Grupo del circuito<select v-model="grupoElegido"><option value="">Todos los grupos</option><option v-for="grupo in opciones.grupos||[]" :key="grupo.id" :value="grupo.id">{{ grupo.nombre }}</option></select></label>
    <button type="button" class="btn-secondary" :disabled="!grupoElegido||!!pendientes.length||cargando" @click="abrir('rotacion')"><AppIcon name="calendar" :size="17"/>Generar rotación</button>
    <label class="opcion-historial"><input v-model="mostrarInactivas" type="checkbox">Incluir frecuencias inactivas</label>
    <p class="small muted">Ida y vuelta al día siguiente. Cada bus avanza una fila por fecha; las paradas completan el circuito.</p>
  </div>
  <p v-if="pendientes.length" class="aviso-circuito" role="status">Hay {{ pendientes.length }} salidas sin regreso configurado. Completa sus horarios de vuelta antes de generar la rotación.</p>
  <p v-if="aviso" class="aviso-circuito" role="status">{{ aviso }}</p>
  <p v-if="cargando" class="loading-state" role="status">Cargando hoja de trabajo…</p>
  <div v-else-if="!filas.length" class="empty-state"><AppIcon name="calendar" :size="32"/><h3>{{ buscar?'No hay coincidencias':'Todavía no hay frecuencias' }}</h3><p>{{ buscar?'Busca por ruta, horario, grupo o vehículo.':'Registra una frecuencia para organizar las salidas por fecha.' }}</p></div>
  <div v-else class="table-scroll" tabindex="0" role="region" aria-label="Hoja de trabajo, desplázate horizontalmente para consultar las fechas">
    <table class="data-table matriz-hoja">
      <caption>Rutas y horarios por fecha. Pulsa «Cambiar bus» en la fecha que quieras modificar; se reemplazan la ida y su regreso.</caption>
      <thead><tr><th scope="col">Ruta / horario</th><th v-for="fecha in fechas" :key="fecha" scope="col"><time :datetime="fecha">{{ fechaCorta(fecha) }}</time></th></tr></thead>
      <tbody><tr v-for="fila in filas" :key="fila.clave">
        <th scope="row" class="ruta-celda"><strong>{{ fila.ruta }}</strong><small v-if="frecuencia(fila.clave)?.activo===false">Inactiva · historial</small><span v-if="fila.hora" class="hora-ruta">{{ fila.hora }} <span v-if="fila.par?.vuelta_id" class="sentido">{{ fila.esIda?'Ida':'Vuelta' }}</span></span><small v-if="fila.grupo">{{ fila.grupo }}</small><button v-if="fila.esIda&&!fila.par.vuelta_id" type="button" class="btn-quiet configurar-regreso" @click="abrir('regreso',fila.par)">Configurar regreso</button></th>
        <td v-for="fecha in fechas" :key="fecha">
          <div v-if="fila.celdas.get(fecha).size" class="asignaciones">
            <div v-for="jornada in fila.celdas.get(fecha).values()" :key="jornada.bus_id" class="asignacion-bus" :class="{automatica:jornada.automatica}">
              <button type="button" class="unidad bus-seleccionable" :title="nombreBus(jornada.bus_id)" :aria-label="`Opciones de ${nombreBus(jornada.bus_id)}, ${fila.ruta}, ${fechaCorta(fecha)}`" aria-haspopup="dialog" @click="abrirBus(fila,jornada,fecha)"><AppIcon name="bus" :size="16"/><strong>{{ discoBus(jornada.bus_id) }}</strong><AppIcon name="chevron" :size="14"/></button>
              <button v-if="fila.par?.vuelta_id&&frecuencia(fila.clave)?.activo!==false" type="button" class="btn-quiet cambiar-bus" :aria-label="`Cambiar bus de ${fila.ruta}, ${fechaCorta(fecha)}`" @click="abrirBus(fila,jornada,fecha)">Cambiar bus</button>
              <small v-if="jornada.automatica">Automática</small>
              <button v-if="jornada.id!=null&&!jornada.automatica" type="button" class="quitar-asignacion" :aria-label="`Retirar ${nombreBus(jornada.bus_id)} de ${fila.ruta}, ${fechaCorta(fecha)}`" @click="emit('eliminar',jornada)"><AppIcon name="close" :size="14"/></button>
            </div>
          </div>
          <span v-else class="sin-asignacion" aria-label="Sin bus asignado">—</span>
          <button v-if="fila.clave==='paradas'" type="button" class="btn-quiet agregar-parada" :aria-label="`Añadir bus en parada el ${fechaCorta(fecha)}`" @click="abrir('parada',{fecha})">Añadir bus</button>
        </td>
      </tr></tbody>
    </table>
  </div>
</section>
<AppModal :abierto="!!accion" :ocupado="ocupado" :titulo="({regreso:'Configurar regreso',rotacion:'Generar rotación',parada:'Añadir bus en parada',reemplazo:'Cambiar bus de ida y regreso',busParada:'Opciones del bus en parada',detalle:'Opciones de la asignación'})[accion]" @cerrar="accion=''">
  <form class="form-plan" @submit.prevent="guardarAccion">
    <p v-if="error" class="alert error" role="alert">{{ error }}</p>
    <template v-if="accion==='busParada'">
      <p><strong>{{ nombreBus(seleccion.bus_id) }}</strong> está en parada el {{ fechaCorta(seleccion.fecha) }}. Elige la salida que reemplazará junto con su regreso del día siguiente.</p>
      <p v-if="!ocupado&&!paradaDisponible" class="small muted">Para intercambiar ambos trayectos debe tener una única posición planificada también al día siguiente.</p>
      <div v-else class="opciones-salida"><button v-for="salida in salidasParaParada" :key="salida.frecuencia_id" type="button" class="btn-secondary" @click="usarParada(salida)">Reemplazar {{ discoBus(salida.bus_id) }} · {{ ruta(frecuencia(salida.frecuencia_id)) }} · {{ frecuencia(salida.frecuencia_id)?.hora_salida?.slice(0,5) }}</button><p v-if="!ocupado&&!salidasParaParada.length">No hay idas del mismo grupo disponibles para este día.</p></div>
    </template>
    <template v-else-if="accion==='detalle'">
      <p><strong>{{ nombreBus(seleccion.bus_id) }}</strong> · {{ fechaCorta(seleccion.fecha) }}.</p>
      <p>Esta frecuencia no tiene un circuito activo de ida y vuelta. Configúralo en Frecuencias para habilitar el reemplazo de ambos trayectos.</p>
    </template>
    <template v-else-if="accion==='regreso'">
      <p>Ida: <strong>{{ ruta(frecuencia(seleccion.ida_id)) }}</strong>. El regreso recorrerá la ruta inversa al día siguiente. Revisa sus datos antes de guardarlo.</p>
      <label class="form-field">Hora del regreso<input v-model="formulario.hora_salida" type="time" required></label>
      <label class="form-field">Tarifa del regreso (USD)<input v-model.number="formulario.precio" type="number" min="0.01" max="1000" step="0.01" required></label>
      <label class="form-field">Referencia de resolución ANT<input v-model.trim="formulario.resolucion_ant" minlength="3" maxlength="150" required></label>
    </template>
    <template v-else-if="accion==='rotacion'">
      <p>Se registrará la diagonal del grupo <strong>{{ grupoNombre(Number(grupoElegido)) }}</strong> desde {{ fechaCorta(inicio) }} durante {{ dias }} días, con ida, vuelta al día siguiente y buses restantes en parada.</p>
      <p class="small muted">Si hay asignaciones incompatibles o reservas que impiden el cambio, se conserva la planificación existente y no se aplica una rotación parcial.</p>
    </template>
    <template v-else-if="accion==='parada'">
      <p>Registra disponibilidad desde el <strong>{{ fechaCorta(seleccion.fecha) }}</strong>. Para cubrir una ida y su regreso, el vehículo debe estar en parada ambos días.</p>
      <label class="form-field">Vehículo<select v-model.number="formulario.bus_id" required><option disabled value="">Seleccionar…</option><option v-for="unidad in (opciones.buses||[]).filter(b=>b.activo!==false&&(!grupoElegido||b.grupo_id===Number(grupoElegido)))" :key="unidad.id" :value="unidad.id">{{ unidad.nombre }}</option></select></label>
      <label class="form-field">Días consecutivos<input v-model.number="formulario.dias" type="number" min="1" max="14" required></label>
    </template>
    <template v-else-if="accion==='reemplazo'">
      <p><strong>{{ ruta(frecuencia(seleccion.ida_id)) }}</strong>. Se reemplazará <strong>{{ nombreBus(seleccion.bus_id) }}</strong> en la ida del {{ fechaCorta(fechaIda) }} y en el regreso del {{ fechaCorta(siguienteDia(fechaIda)) }}.</p>
      <label class="form-field">Bus en parada<select v-model.number="formulario.bus_id" required :disabled="ocupado"><option disabled value="">Seleccionar…</option><option v-for="unidad in candidatos" :key="unidad.id" :value="unidad.id">{{ unidad.nombre }}</option></select></label>
      <p v-if="!ocupado&&!candidatos.length" class="small muted">No hay unidades del mismo grupo con una posición compatible para ambos días. Revisa las salidas y las paradas.</p>
      <p class="small muted">Solo un bus en parada en la fecha de ida puede efectuar el reemplazo. Los dos vehículos intercambian sus posiciones, incluidas las jornadas futuras registradas, para conservar la diagonal. La tripulación de las jornadas que cambian debe revisarse. Las reservas compatibles se trasladan al bus asignado conservando asiento, recorrido, importe y código de boleto. Se comprueban la capacidad y las plazas VIP antes de aplicar el intercambio completo.</p>
    </template>
    <div class="form-actions"><button type="button" class="btn-secondary" :disabled="ocupado" @click="accion=''">Cancelar</button><button v-if="!['busParada','detalle'].includes(accion)" class="btn-primary" :disabled="ocupado||(accion==='reemplazo'&&!candidatos.length)">{{ ocupado?'Guardando…':accion==='reemplazo'?'Confirmar reemplazo':accion==='rotacion'?'Generar rotación':'Guardar' }}</button></div>
  </form>
</AppModal>
</template>

<style scoped>
.hoja-trabajo { overflow:hidden; }
.table-scroll { overflow:auto; max-width:100%; }
.table-scroll:focus-visible { outline:2px solid var(--brand); outline-offset:-2px; }
.matriz-hoja { width:100%; border-collapse:separate; border-spacing:0; }
caption { padding:14px 20px; text-align:left; color:var(--muted); font-size:12px; }
.matriz-hoja thead th { white-space:nowrap; min-width:145px; border-bottom:1px solid var(--border); }
.matriz-hoja th:first-child { position:sticky; left:0; z-index:1; min-width:220px; max-width:280px; border-right:1px solid var(--border); background:var(--surface); }
.matriz-hoja thead th:first-child { background:var(--surface-soft); z-index:2; }
.matriz-hoja td { vertical-align:top; border-right:1px solid var(--border); height:88px; }
.ruta-celda { text-align:left; vertical-align:top; padding:16px 20px; font-size:13px; font-weight:400; }
.ruta-celda strong,.hora-ruta,.ruta-celda small { display:block; }
.hora-ruta { margin-top:7px; font-variant-numeric:tabular-nums; font-weight:650; }
.ruta-celda small { margin-top:6px; color:var(--muted); }
.asignaciones { display:grid; gap:8px; }
.asignacion-bus { display:flex; align-items:center; flex-wrap:wrap; gap:6px; padding:7px 8px; border:1px solid var(--border); border-radius:7px; background:var(--brand-soft); }
.unidad { display:flex; align-items:center; gap:6px; }
.bus-seleccionable { flex:1; min-height:36px; border:0; padding:4px; border-radius:4px; background:transparent; color:inherit; cursor:pointer; text-align:left; }
.bus-seleccionable:hover { background:var(--surface); }
.bus-seleccionable:focus-visible { outline:2px solid var(--brand); outline-offset:2px; }
.bus-seleccionable strong { flex:1; }
.cambiar-bus { flex-basis:100%; padding:4px; text-align:left; font-size:12px; }
.opcion-historial { display:flex; align-items:center; gap:8px; font-size:12px; color:var(--muted); }
.opciones-salida { display:grid; gap:8px; }
.asignacion-bus small { font-size:10px; color:var(--muted); }
.automatica { border-style:dashed; }
.quitar-asignacion { display:grid; place-items:center; margin-left:auto; width:32px; min-height:32px; padding:0; border:0; border-radius:4px; color:var(--muted); background:transparent; cursor:pointer; }
.quitar-asignacion:hover { color:var(--danger); background:var(--surface); }
.quitar-asignacion:focus-visible { outline:2px solid var(--brand); }
.sin-asignacion { color:var(--muted); }
.controles-plan { display:flex; align-items:end; flex-wrap:wrap; gap:12px; padding:16px 20px; border-bottom:1px solid var(--border); }
.controles-plan p { flex-basis:100%; margin:0; }
.controles-plan .btn-secondary { display:flex; align-items:center; gap:7px; }
.aviso-circuito { margin:0; padding:12px 20px; color:var(--muted); font-size:12px; background:var(--surface-soft); }
.form-plan { display:grid; gap:16px; }
.form-plan p { margin:0; line-height:1.6; }
.sentido { color:var(--muted); font-size:11px; margin-left:8px; font-weight:400; }
.ruta-celda { text-transform:none; letter-spacing:normal; }
.configurar-regreso,.agregar-parada,.reemplazar { font-size:11px; min-height:36px; }
.agregar-parada { display:block; margin-top:6px; }
@media(max-width:600px) { .matriz-hoja th:first-child { min-width:170px; max-width:170px; } .ruta-celda { padding:12px; } }
</style>
