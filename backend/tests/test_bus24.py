from test_release import entorno, imagen
from test_migraciones import migration_database


def test_identidad_persistencia_permisos_y_compatibilidad(entorno):
    c, _, estado = entorno
    url = '/api/v1/configuracion'
    for uid in [1, 2, 3, 4]:
        estado['usuario'] = uid
        assert c.put(url, json={'nombre': 'Marca', 'color_principal': '#123456'}).status_code == 403
    estado['usuario'] = 5
    datos = {'nombre': 'Rutas de Ecuador', 'color_principal': '#185a4d', 'titulo_inicio': 'Tu viaje comienza aquí',
             'descripcion_servicio': 'Conectamos ciudades.', 'subtitulo_inicio': 'Elige tu próxima salida.'}
    assert c.put(url, json=datos).status_code == 200
    assert c.get(url).json()['titulo_inicio'] == datos['titulo_inicio']
    assert c.put(url, json={'nombre': 'Nuevo nombre', 'color_principal': '#123456'}).status_code == 200
    assert c.get(url).json()['titulo_inicio'] == datos['titulo_inicio']
    for campo, valor in [('titulo_inicio', 'x'), ('subtitulo_inicio', 'x' * 251), ('descripcion_servicio', 'x' * 201), ('color_principal', 'javascript:bad')]:
        assert c.put(url, json={**datos, campo: valor}).status_code == 422
    assert c.get(url).json()['nombre'] == 'Nuevo nombre'


def test_destinos_publicos_indican_imagen_sin_publicar_blob(entorno):
    c, _, estado = entorno
    estado['usuario'] = 5
    ciudades = c.get('/api/v1/ciudades').json()
    cuenca = next(ciudad for ciudad in ciudades if ciudad['nombre'] == 'Cuenca')
    url = f"/api/v1/ciudades/{cuenca['id']}/imagen"
    assert c.put(url, json={'imagen': imagen()}).status_code == 204
    destino = next(d for d in c.get('/api/v1/destinos').json()['ciudades'] if d['ciudad'] == 'Cuenca')
    assert destino['tiene_imagen'] and destino['imagen_id'] == cuenca['id']
    assert 'imagen' not in destino
    assert c.get(url).headers['content-type'] == 'image/png'


def test_migracion_identidad_conserva_datos_y_defaults(migration_database):
    import sqlalchemy as sa
    from alembic import command
    from test_migraciones import BACKEND, config_for
    engine = migration_database
    config = config_for(BACKEND / 'alembic')
    command.upgrade(config, 'b10000000023')
    with engine.begin() as db:
        db.execute(sa.text("INSERT INTO configuracion (id,nombre,color_principal,soporte,redes_sociales) VALUES (1,'Marca previa','#123456','soporte previo','red previa')"))
    command.upgrade(config, 'head')
    command.check(config)
    with engine.connect() as db:
        row = db.execute(sa.text('SELECT * FROM configuracion WHERE id=1')).mappings().one()
        assert row['nombre'] == 'Marca previa' and row['soporte'] == 'soporte previo'
        assert row['titulo_inicio'] == 'Viaja en bus por Ecuador'
    command.downgrade(config, 'b10000000023')
    with engine.connect() as db:
        assert db.execute(sa.text('SELECT nombre FROM configuracion WHERE id=1')).scalar_one() == 'Marca previa'
    command.upgrade(config, 'head')
