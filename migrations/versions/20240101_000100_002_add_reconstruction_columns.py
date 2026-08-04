"""Add reconstruction columns to jobs table."""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add reconstruction-related columns to the jobs table."""
    # Add reconstructed_file_path column
    op.add_column('jobs', sa.Column('reconstructed_file_path', sa.String(length=512), nullable=True))
    
    # Add reconstruction_changes column (JSON encoded list)
    op.add_column('jobs', sa.Column('reconstruction_changes', sa.Text(), nullable=True))
    
    # Add reconstruction_applied column
    op.add_column('jobs', sa.Column('reconstruction_applied', sa.Boolean(), default=False, nullable=True))
    
    # Add post_reconstruction_scan column
    op.add_column('jobs', sa.Column('post_reconstruction_scan', sa.Boolean(), nullable=True))


def downgrade() -> None:
    """Remove reconstruction-related columns from the jobs table."""
    op.drop_column('jobs', 'post_reconstruction_scan')
    op.drop_column('jobs', 'reconstruction_applied')
    op.drop_column('jobs', 'reconstruction_changes')
    op.drop_column('jobs', 'reconstructed_file_path')
