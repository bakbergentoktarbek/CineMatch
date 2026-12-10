"""Initial explicit CineMatch schema. MovieLens users/ratings are not application accounts."""
from alembic import op
import sqlalchemy as sa

revision='0001_initial'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('users',sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('username',sa.String(40),nullable=False,unique=True),sa.Column('email',sa.String(254),nullable=False,unique=True),
        sa.Column('password_hash',sa.String(255),nullable=False),sa.Column('created_at',sa.DateTime(),nullable=False))
    op.create_table('movies',sa.Column('movie_id',sa.Integer(),primary_key=True,autoincrement=False),
        sa.Column('title',sa.String(500),nullable=False),sa.Column('release_year',sa.Integer()),sa.Column('genres',sa.String(300),nullable=False),
        sa.Column('tmdb_id',sa.Integer()),sa.Column('imdb_id',sa.String(20)),sa.Column('historical_rating',sa.Float()),
        sa.Column('historical_rating_count',sa.Integer(),nullable=False),sa.Column('poster_url',sa.String(1000)),
        sa.Column('backdrop_url',sa.String(1000)),sa.Column('overview',sa.String()),sa.Column('runtime',sa.Integer()),
        sa.Column('cast',sa.JSON()),sa.Column('director',sa.String(300)),sa.CheckConstraint('historical_rating_count >= 0'))
    for column in ['title','release_year','historical_rating','historical_rating_count']:
        op.create_index(f'ix_movies_{column}','movies',[column])
    op.create_table('ratings',sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.Column('movie_id',sa.Integer(),sa.ForeignKey('movies.movie_id',ondelete='CASCADE'),nullable=False),
        sa.Column('rating',sa.Float(),nullable=False),sa.Column('created_at',sa.DateTime(),nullable=False),sa.Column('updated_at',sa.DateTime(),nullable=False),
        sa.UniqueConstraint('user_id','movie_id',name='uq_rating_user_movie'),
        sa.CheckConstraint('rating >= 0.5 AND rating <= 5 AND rating * 2 = CAST(rating * 2 AS INTEGER)',name='ck_rating_step'))
    op.create_index('ix_ratings_user_id','ratings',['user_id'])
    op.create_index('ix_ratings_movie_id','ratings',['movie_id'])
    op.create_index('ix_ratings_user_updated','ratings',['user_id','updated_at'])
    for name in ['favorites','watchlist']:
        op.create_table(name,sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),
            sa.Column('movie_id',sa.Integer(),sa.ForeignKey('movies.movie_id',ondelete='CASCADE'),primary_key=True),
            sa.Column('created_at',sa.DateTime(),nullable=False))
        op.create_index(f'ix_{name}_movie_id',name,['movie_id'])
    op.create_table('user_preferences',sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),
        sa.Column('preferred_genres',sa.JSON(),nullable=False),sa.Column('selected_model',sa.String(30),nullable=False),
        sa.CheckConstraint("selected_model IN ('popularity','content','linear','ridge','mlp','xgboost')",name='ck_preference_model'))

def downgrade():
    for name in ['user_preferences','watchlist','favorites','ratings','movies','users']:
        op.drop_table(name)
