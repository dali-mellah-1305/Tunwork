"""enrichit les donnees issues de l'import de CV

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("cvs", sa.Column("age", sa.Integer(), nullable=True))
    op.add_column("cvs", sa.Column("region", sa.String(length=120), nullable=True))
    op.add_column("cvs", sa.Column("professional_objective", sa.Text(), nullable=True))
    op.add_column("cvs", sa.Column("years_experience", sa.Integer(), nullable=True))

    op.add_column("cv_experiences", sa.Column("start_date_precision", sa.String(length=10), nullable=True))
    op.add_column("cv_experiences", sa.Column("end_date_precision", sa.String(length=10), nullable=True))
    op.add_column("cv_education_entries", sa.Column("start_date_precision", sa.String(length=10), nullable=True))
    op.add_column("cv_education_entries", sa.Column("end_date_precision", sa.String(length=10), nullable=True))
    op.add_column("cv_certifications", sa.Column("issue_date_precision", sa.String(length=10), nullable=True))
    op.add_column("cv_certifications", sa.Column("expiry_date_precision", sa.String(length=10), nullable=True))
    op.add_column("cv_projects", sa.Column("start_date_precision", sa.String(length=10), nullable=True))
    op.add_column("cv_projects", sa.Column("end_date_precision", sa.String(length=10), nullable=True))

    # Le mode batch produit le meme ALTER sur PostgreSQL et permet aussi aux
    # tests contractuels SQLite de reconstruire proprement la table.
    with op.batch_alter_table("cv_languages") as batch_op:
        batch_op.alter_column(
            "level_scale",
            existing_type=sa.String(length=10),
            type_=sa.String(length=20),
            existing_nullable=False,
        )
        batch_op.alter_column(
            "level",
            existing_type=sa.String(length=20),
            nullable=True,
        )


def downgrade() -> None:
    # Une valeur vide n'est utilisee que pour rendre le downgrade possible;
    # l'application n'invente jamais de niveau pendant un import normal.
    op.execute(sa.text("UPDATE cv_languages SET level = '' WHERE level IS NULL"))
    with op.batch_alter_table("cv_languages") as batch_op:
        batch_op.alter_column(
            "level",
            existing_type=sa.String(length=20),
            nullable=False,
        )
        batch_op.alter_column(
            "level_scale",
            existing_type=sa.String(length=20),
            type_=sa.String(length=10),
            existing_nullable=False,
            postgresql_using="level_scale::varchar(10)",
        )

    op.drop_column("cv_projects", "end_date_precision")
    op.drop_column("cv_projects", "start_date_precision")
    op.drop_column("cv_certifications", "expiry_date_precision")
    op.drop_column("cv_certifications", "issue_date_precision")
    op.drop_column("cv_education_entries", "end_date_precision")
    op.drop_column("cv_education_entries", "start_date_precision")
    op.drop_column("cv_experiences", "end_date_precision")
    op.drop_column("cv_experiences", "start_date_precision")

    op.drop_column("cvs", "years_experience")
    op.drop_column("cvs", "professional_objective")
    op.drop_column("cvs", "region")
    op.drop_column("cvs", "age")
