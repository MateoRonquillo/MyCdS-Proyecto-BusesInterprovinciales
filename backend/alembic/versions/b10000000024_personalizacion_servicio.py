"""Textos públicos configurables del servicio (BUS-24)."""
from alembic import op
import sqlalchemy as sa

revision = "b10000000024"
down_revision = "b10000000023"
branch_labels = None
depends_on = None

CAMPOS = [
    ("descripcion_servicio", 200, "Una mejor forma de planificar tus viajes por Ecuador."),
    ("titulo_inicio", 100, "Viaja en bus por Ecuador"),
    ("subtitulo_inicio", 250, "Compara horarios y cooperativas, elige tu asiento y lleva tu boleto digital."),
]


def upgrade():
    for nombre, longitud, valor in CAMPOS:
        op.add_column("configuracion", sa.Column(nombre, sa.String(longitud), nullable=False, server_default=valor))


def downgrade():
    for nombre, _, _ in reversed(CAMPOS):
        op.drop_column("configuracion", nombre)
