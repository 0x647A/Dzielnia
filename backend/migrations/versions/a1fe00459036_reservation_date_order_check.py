"""reservation date order check

Revision ID: a1fe00459036
Revises: 75038fbb171e
Create Date: 2026-06-08 20:25:52.238002

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1fe00459036'
down_revision: Union[str, Sequence[str], None] = '75038fbb171e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add CHECK(date_from <= date_to) to reservations.

    recreate='always' forces SQLite's move-and-copy table rebuild; without it
    batch mode's 'auto' heuristic skips the rebuild for a bare CHECK addition
    and the constraint is silently not applied to a pre-existing table.
    """
    with op.batch_alter_table('reservations', schema=None, recreate='always') as batch_op:
        batch_op.create_check_constraint('ck_reservation_dates', 'date_from <= date_to')


def downgrade() -> None:
    """Drop the date-order CHECK constraint."""
    with op.batch_alter_table('reservations', schema=None, recreate='always') as batch_op:
        batch_op.drop_constraint('ck_reservation_dates', type_='check')
