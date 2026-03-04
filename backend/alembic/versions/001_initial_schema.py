"""Initial schema

Revision ID: 001
Revises: 
Create Date: 2024-01-01 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import oracle, postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Detect database dialect for compatibility
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind else None
    
    # Use database-agnostic JSON or dialect-specific implementation
    # SQLAlchemy's sa.JSON handles Oracle 12c+ native JSON automatically
    if dialect_name == 'oracle':
        # Oracle 12c+ supports JSON natively via sa.JSON
        json_type = sa.JSON
        timestamp_default = sa.text('CURRENT_TIMESTAMP')
        boolean_default = sa.text('1')  # Oracle uses 1/0 for boolean
    elif dialect_name == 'postgresql':
        # PostgreSQL JSON
        json_type = postgresql.JSON(astext_type=sa.Text())
        timestamp_default = sa.text('now()')
        boolean_default = sa.text('true')
    else:
        # Default: use generic JSON (works for most databases)
        json_type = sa.JSON
        timestamp_default = sa.text('CURRENT_TIMESTAMP')  # SQL standard, works for most databases
        boolean_default = sa.text('true')
    
    # Create wound_sessions table
    op.create_table(
        'wound_sessions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('session_name', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=timestamp_default, nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_wound_sessions_id'), 'wound_sessions', ['id'], unique=False)

    # Create wound_measurements table
    op.create_table(
        'wound_measurements',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('session_id', sa.Integer(), nullable=False),
        sa.Column('image_path', sa.String(512), nullable=False),
        sa.Column('image_filename', sa.String(255), nullable=False),
        sa.Column('uploaded_at', sa.DateTime(timezone=True), server_default=timestamp_default, nullable=True),
        sa.Column('marker_data', json_type, nullable=True),
        sa.Column('annotation_data', json_type, nullable=True),
        sa.Column('area_mm2', sa.Float(), nullable=True),
        sa.Column('stability_weight', sa.Float(), nullable=True),
        sa.Column('is_accepted', sa.Boolean(), nullable=True, server_default=boolean_default),
        sa.Column('risk_score', sa.Float(), nullable=True),
        sa.Column('risk_tier', sa.String(50), nullable=True),
        sa.Column('expected_area_mm2', sa.Float(), nullable=True),
        sa.Column('deviation_percentage', sa.Float(), nullable=True),
        sa.Column('measured_at', sa.DateTime(timezone=True), server_default=timestamp_default, nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['wound_sessions.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_wound_measurements_id'), 'wound_measurements', ['id'], unique=False)

    # Create healing_curves table
    op.create_table(
        'healing_curves',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('curve_name', sa.String(100), nullable=False),
        sa.Column('curve_type', sa.String(50), nullable=False),
        sa.Column('parameters', json_type, nullable=False),
        sa.Column('curve_data', json_type, nullable=True),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('healing_curves')
    op.drop_index(op.f('ix_wound_measurements_id'), table_name='wound_measurements')
    op.drop_table('wound_measurements')
    op.drop_index(op.f('ix_wound_sessions_id'), table_name='wound_sessions')
    op.drop_table('wound_sessions')

