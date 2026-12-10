"""Add TMDB cache fields; keep all MovieLens IDs, titles, genres and ratings intact."""
from alembic import op
import sqlalchemy as sa

revision='0002_tmdb_metadata'
down_revision='0001_initial'
branch_labels=None
depends_on=None

def upgrade():
    for name,length in [('title_ru',500),('title_en',500),('original_title',500),('release_date',10),
                        ('overview_language',10),('tmdb_status',30),('tmdb_last_error',50)]:
        op.add_column('movies',sa.Column(name,sa.String(length),nullable=True))
    op.add_column('movies',sa.Column('tmdb_search_text',sa.String(),nullable=True))
    op.add_column('movies',sa.Column('tmdb_updated_at',sa.DateTime(),nullable=True))
    op.add_column('movies',sa.Column('tmdb_retry_after',sa.DateTime(),nullable=True))
    for name in ['title_ru','original_title','tmdb_status']:
        op.create_index(f'ix_movies_{name}','movies',[name])

def downgrade():
    with op.batch_alter_table('movies') as batch:
        for name in ['title_ru','original_title','tmdb_status']:
            batch.drop_index(f'ix_movies_{name}')
        for name in ['title_ru','title_en','original_title','release_date','overview_language','tmdb_status',
                     'tmdb_last_error','tmdb_search_text','tmdb_updated_at','tmdb_retry_after']:
            batch.drop_column(name)
