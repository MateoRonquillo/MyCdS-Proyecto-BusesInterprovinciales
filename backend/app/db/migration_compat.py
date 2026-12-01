"""Reconciliación acotada de las dos revisiones renumeradas de jornadas."""
from alembic import op
import sqlalchemy as sa


def ensure_jornada_assignment(role):
    if role not in {"chofer", "ayudante"}:
        raise ValueError("Asignación de jornada desconocida")
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    column_name = f"{role}_id"
    column = next((c for c in inspector.get_columns("jornadas") if c["name"] == column_name), None)
    if column is not None and (not isinstance(column["type"], sa.Integer) or not column["nullable"]):
        raise RuntimeError(f"jornadas.{column_name} no coincide con la columna histórica esperada")
    unique_name = f"uq_jornada_{role}"
    foreign_name = f"fk_jornada_{role}"
    uniques = inspector.get_unique_constraints("jornadas")
    foreign_keys = inspector.get_foreign_keys("jornadas")
    unique = next((c for c in uniques if c["name"] == unique_name), None)
    foreign = next((c for c in foreign_keys if c["name"] == foreign_name), None)
    if unique is not None and unique["column_names"] != [column_name, "fecha"]:
        raise RuntimeError(f"La restricción {unique_name} tiene una definición inesperada")
    if foreign is not None and (
        foreign["constrained_columns"] != [column_name]
        or foreign["referred_table"] != "usuarios"
        or foreign["referred_columns"] != ["id"]
    ):
        raise RuntimeError(f"La restricción {foreign_name} tiene una definición inesperada")
    with op.batch_alter_table("jornadas") as batch:
        if column is None:
            batch.add_column(sa.Column(column_name, sa.Integer(), nullable=True))
        if unique is None:
            batch.create_unique_constraint(unique_name, [column_name, "fecha"])
        if foreign is None:
            batch.create_foreign_key(foreign_name, "usuarios", [column_name], ["id"])
