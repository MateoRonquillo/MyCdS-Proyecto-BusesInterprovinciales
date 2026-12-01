"""Regresión de revisiones históricas sobre MySQL desechable, nunca sobre la app."""
import os
from pathlib import Path
import shutil

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory


BACKEND = Path(__file__).resolve().parents[1]


def config_for(directory):
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(directory))
    return config


@pytest.fixture
def migration_database(monkeypatch):
    url = os.getenv("MIGRATION_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requiere MySQL desechable: MIGRATION_TEST_DATABASE_URL")
    parsed = sa.engine.make_url(url)
    if not parsed.drivername.startswith("mysql") or not (parsed.database or "").endswith("_migration_test"):
        pytest.fail("Use una base MySQL desechable con sufijo _migration_test")
    engine = sa.create_engine(url)
    if sa.inspect(engine).get_table_names():
        pytest.fail("La base de migración debe estar vacía")
    monkeypatch.setenv("DATABASE_URL", url)
    yield engine
    # Solo se alcanza tras comprobar motor, nombre y base inicialmente vacía.
    with engine.connect() as connection:
        connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
        for table in sa.inspect(connection).get_table_names():
            connection.exec_driver_sql("DROP TABLE " + connection.dialect.identifier_preparer.quote(table))
        connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        connection.commit()
    engine.dispose()


def legacy_directory(tmp_path):
    """Reproduce el grafo anterior a la renumeración de chofer/ayudante."""
    source = BACKEND / "alembic"
    target = tmp_path / "legacy"
    (target / "versions").mkdir(parents=True)
    shutil.copy(source / "env.py", target / "env.py")
    graph = ScriptDirectory.from_config(config_for(source))
    for revision in graph.walk_revisions(base="base", head="b10000000003"):
        shutil.copy(revision.path, target / "versions" / Path(revision.path).name)
    for revision, parent, role in [
        ("b10000000004", "b10000000003", "chofer"),
        ("b10000000005", "b10000000004", "ayudante"),
    ]:
        (target / "versions" / f"{revision}.py").write_text(f'''from alembic import op
import sqlalchemy as sa
revision = {revision!r}
down_revision = {parent!r}
branch_labels = depends_on = None
def upgrade():
    op.add_column('jornadas', sa.Column('{role}_id', sa.Integer(), nullable=True))
    op.create_unique_constraint('uq_jornada_{role}', 'jornadas', ['{role}_id', 'fecha'])
    op.create_foreign_key('fk_jornada_{role}', 'jornadas', 'usuarios', ['{role}_id'], ['id'])
def downgrade():
    raise RuntimeError('Fixture histórica de upgrade')
''')
    return target


@pytest.mark.parametrize("starting_revision", ["base", "b10000000004", "b10000000005", "b10000000017"])
def test_upgrade_preserva_jornadas_historicas(migration_database, tmp_path, starting_revision):
    engine = migration_database
    current = config_for(BACKEND / "alembic")
    if starting_revision != "base":
        initial = config_for(legacy_directory(tmp_path)) if starting_revision in {"b10000000004", "b10000000005"} else current
        command.upgrade(initial, starting_revision)
        with engine.begin() as db:
            db.execute(sa.text("INSERT INTO cooperativas (id,nombre) VALUES (1,'Cooperativa test')"))
            db.execute(sa.text("INSERT INTO usuarios (id,nombre,correo,cedula,rol,activo) VALUES (1,'Chofer test','chofer@example.test','123456789012345','chofer',1)"))
            db.execute(sa.text("INSERT INTO buses (id,placa,numero_disco,capacidad_asientos,cooperativa_id,activo) VALUES (1,'TEST-001','1',10,1,1)"))
            db.execute(sa.text("INSERT INTO jornadas (id,bus_id,fecha,chofer_id) VALUES (1,1,'2030-01-01',1)"))
            if starting_revision != "b10000000004":
                db.execute(sa.text("INSERT INTO usuarios (id,nombre,correo,cedula,rol,activo) VALUES (2,'Ayudante test','ayudante@example.test','123456789012346','ayudante',1)"))
                db.execute(sa.text("UPDATE jornadas SET ayudante_id=2 WHERE id=1"))
    command.upgrade(current, "head")
    command.check(current)
    # Repetir el arranque no debe volver a ejecutar DDL ni duplicar datos.
    command.upgrade(current, "head")
    with engine.connect() as db:
        assert db.execute(sa.text("SELECT version_num FROM alembic_version")).scalars().all() == [ScriptDirectory.from_config(current).get_current_head()]
        if starting_revision != "base":
            assert db.execute(sa.text("SELECT chofer_id FROM jornadas WHERE id=1")).scalar_one() == 1
            if starting_revision != "b10000000004":
                assert db.execute(sa.text("SELECT ayudante_id FROM jornadas WHERE id=1")).scalar_one() == 2
    columns = {column["name"] for column in sa.inspect(engine).get_columns("jornadas")}
    assert {"chofer_id", "ayudante_id"} <= columns
