"""Asignación de chofer por jornada."""
from alembic import op
from app.db.migration_compat import ensure_jornada_assignment

revision = 'b10000000020'
down_revision = 'b10000000019'
branch_labels = None
depends_on = None


def upgrade():
    ensure_jornada_assignment('chofer')


def downgrade():
    op.drop_constraint('fk_jornada_chofer', 'jornadas', type_='foreignkey')
    op.drop_constraint('uq_jornada_chofer', 'jornadas', type_='unique')
    op.drop_column('jornadas', 'chofer_id')
