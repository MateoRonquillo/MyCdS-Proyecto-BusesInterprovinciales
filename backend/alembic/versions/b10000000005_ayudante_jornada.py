"""Asignación de ayudante por jornada."""
from alembic import op
from app.db.migration_compat import ensure_jornada_assignment

revision = 'b10000000022'
down_revision = 'b10000000021'
branch_labels = None
depends_on = None


def upgrade():
    ensure_jornada_assignment('ayudante')


def downgrade():
    op.drop_constraint('fk_jornada_ayudante', 'jornadas', type_='foreignkey')
    op.drop_constraint('uq_jornada_ayudante', 'jornadas', type_='unique')
    op.drop_column('jornadas', 'ayudante_id')
