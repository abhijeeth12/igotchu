from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.create_table("notes", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("owner_id", sa.Uuid(), nullable=False),
                    sa.Column("title", sa.String(200), nullable=False), sa.Column("body", sa.String(10000), nullable=False))
    op.add_column("notes", sa.Column("archived", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("notes", "archived")
