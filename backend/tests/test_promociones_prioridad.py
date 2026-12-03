from datetime import time, timedelta
from sqlalchemy import select, func
from app.models.core_models import Frecuencia, PromocionRuta, Ruta
from app.services.operacion import hoy
from test_release import entorno


def test_promocion_cooperativa_prioriza_sin_confundir_empresas(entorno):
    c, sessions, estado = entorno
    with sessions() as db:
        db.add(Frecuencia(id=2, ruta_id=1, bus_id=2, hora_salida=time(12), precio=30))
        db.commit()
    url='/api/v1/promociones/publicar'
    datos={'cooperativa_id':2,'ruta_ids':[1],'desde':str(hoy()),'hasta':str(hoy())}
    estado['usuario']=4
    assert c.post(url,json=datos).status_code==403
    estado['usuario']=5
    assert c.post(url,json={**datos,'tipo':'DESTACADA'}).status_code==422
    patrocinio=c.post(url,json=datos)
    assert patrocinio.status_code==201,patrocinio.text
    assert patrocinio.json()['cooperativa_id']==2
    assert patrocinio.json()['rutas'][0]['ruta_id']==1
    params={'origen':'Quito','destino':'Cuenca','fecha':str(hoy())}
    def viajes(): return c.get('/api/v1/viajes',params=params).json()['items']
    assert [(v['cooperativa']['id'],v['patrocinado']) for v in viajes()]==[(2,True),(1,False)]
    assert c.get('/api/v1/rutas-destacadas').json()==[]
    assert c.get('/api/v1/viajes',params={**params,'cooperativa_id':1}).json()['items'][0]['patrocinado'] is False
    assert c.patch('/api/v1/promociones/'+str(patrocinio.json()['rutas'][0]['id']),json={'estado':'RETIRADA','motivo':'Prueba'}).status_code==200
    assert [v['cooperativa']['id'] for v in viajes()]==[1,2]


def test_patrocinio_respeta_vigencia_estado_y_ruta(entorno):
    c,sessions,estado=entorno
    params={'origen':'Quito','destino':'Cuenca','fecha':str(hoy())}
    with sessions() as db:
        p=PromocionRuta(cooperativa_id=1,ruta_id=1,desde=hoy()+timedelta(days=1),hasta=hoy()+timedelta(days=2),monto=0,referencia='PATROCINIO-test',comprobante='',estado='APROBADA')
        db.add(p);db.commit();id=p.id
    def patrocinado():return c.get('/api/v1/viajes',params=params).json()['items'][0]['patrocinado']
    assert not patrocinado()
    with sessions() as db:db.get(PromocionRuta,id).desde=hoy();db.commit()
    assert patrocinado()
    with sessions() as db:db.get(PromocionRuta,id).estado='PENDIENTE';db.commit()
    assert not patrocinado()


def test_creacion_multiruta_es_atomica_y_no_acepta_rutas_ajenas(entorno):
    c,sessions,estado=entorno
    estado['usuario']=5
    with sessions() as db:
        db.add_all([Ruta(id=2,origen='Cuenca',destino='Loja',duracion_estimada_horas=4),
                    Ruta(id=3,origen='Guayaquil',destino='Manta',duracion_estimada_horas=3)])
        db.flush()
        db.add_all([Frecuencia(id=2,ruta_id=2,bus_id=1,hora_salida=time(15),precio=10),
                    Frecuencia(id=3,ruta_id=3,bus_id=2,hora_salida=time(8),precio=12)])
        db.commit()
    datos={'cooperativa_id':1,'ruta_ids':[1,2],'desde':str(hoy()),'hasta':str(hoy())}
    url='/api/v1/promociones/publicar'
    for ids in ([1,3],[1,999],[1,1],[]):
        assert c.post(url,json={**datos,'ruta_ids':ids}).status_code==422
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(PromocionRuta))==0
    respuesta=c.post(url,json=datos)
    assert respuesta.status_code==201,respuesta.text
    assert [r['ruta_id'] for r in respuesta.json()['rutas']]==[1,2]
    repetida=c.post(url,json=datos)
    assert [r['id'] for r in repetida.json()['rutas']]==[r['id'] for r in respuesta.json()['rutas']]
    assert {r['cooperativa_id'] for r in c.get('/api/v1/promociones').json()}=={1}
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(PromocionRuta))==2
        referencias=list(db.scalars(select(PromocionRuta.referencia)))
        assert len({ref.rsplit('-',1)[0] for ref in referencias})==1
