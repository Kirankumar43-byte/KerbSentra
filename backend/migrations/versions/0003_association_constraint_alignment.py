from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_constraint_alignment"
down_revision: str | None = "0002_phase4_telemetry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ASSOCIATIONS = (
    ("user_roles", "pk_user_roles", "uq_user_roles_user_role", ("user_id", "role_id")),
    (
        "role_permissions",
        "pk_role_permissions",
        "uq_role_permissions_role_permission",
        ("role_id", "permission_id"),
    ),
)


def _constraint_state(bind: sa.Connection, table: str) -> tuple[str | None, set[str]]:
    inspector = sa.inspect(bind)
    primary_key = inspector.get_pk_constraint(table).get("name")
    uniques = {
        str(constraint["name"])
        for constraint in inspector.get_unique_constraints(table)
        if constraint.get("name")
    }
    return primary_key, uniques


def _rename_constraint(table: str, old_name: str, new_name: str) -> None:
    statement = sa.text(f'ALTER TABLE "{table}" RENAME CONSTRAINT "{old_name}" TO "{new_name}"')
    op.get_bind().execute(statement)


def upgrade() -> None:
    bind = op.get_bind()
    for table, primary_key_name, unique_name, columns in _ASSOCIATIONS:
        primary_key, uniques = _constraint_state(bind, table)
        if primary_key == unique_name:
            _rename_constraint(table, unique_name, primary_key_name)
            primary_key, uniques = _constraint_state(bind, table)
        if unique_name not in uniques:
            op.create_unique_constraint(unique_name, table, list(columns))


def downgrade() -> None:
    bind = op.get_bind()
    for table, primary_key_name, unique_name, _columns in _ASSOCIATIONS:
        primary_key, uniques = _constraint_state(bind, table)
        if unique_name in uniques:
            op.drop_constraint(unique_name, table, type_="unique")
            primary_key, uniques = _constraint_state(bind, table)
        if primary_key == primary_key_name:
            _rename_constraint(table, primary_key_name, unique_name)
