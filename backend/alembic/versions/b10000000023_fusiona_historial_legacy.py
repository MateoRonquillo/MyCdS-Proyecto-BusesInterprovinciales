"""Une el historial de 1.2.0 con las revisiones históricas de jornadas (BUS-19)."""
revision = "b10000000023"
down_revision = ("b10000000017", "b10000000005")
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    raise RuntimeError(
        "La reconciliación histórica requiere reversión mediante respaldo probado "
        "o corrección hacia adelante; no se permite eliminar asignaciones de jornadas."
    )
