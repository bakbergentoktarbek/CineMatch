"""Refresh legacy caches once to check for Kazakh overviews; preserve movie data."""
from alembic import op
import sqlalchemy as sa

revision = '0003_kazakh_overviews'
down_revision = '0002_tmdb_metadata'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('movies', sa.Column('tmdb_locale_version', sa.Integer(), nullable=True))


def downgrade():
    with op.batch_alter_table('movies') as batch:
        batch.drop_column('tmdb_locale_version')
