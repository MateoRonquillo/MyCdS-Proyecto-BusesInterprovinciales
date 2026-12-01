"""Reconoce el identificador histórico de asignación de chofer (BUS-19).

Las operaciones se reconcilian en b10000000020. Este nodo conserva las bases
que ya aplicaron la antigua revisión, sin modificar alembic_version a mano.
"""
revision = "b10000000004"
down_revision = "b10000000003"
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
