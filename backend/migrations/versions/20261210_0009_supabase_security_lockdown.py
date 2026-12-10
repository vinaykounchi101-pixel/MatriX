"""Supabase security lockdown: revoke API role privileges, enable RLS, and protect audit_events.

Revision ID: 20261210_0009
Revises: 20261210_0008
Create Date: 2026-12-10 16:25:00

PostgreSQL-specific assumptions:
- MatriX uses custom FastAPI authentication connecting via a single backend database role
  (currently Supabase's `postgres` role with `BYPASSRLS` and object ownership), NOT
  Supabase Auth (`auth.uid()` / `auth.jwt()`).
- On local non-Supabase PostgreSQL instances, roles `anon`, `authenticated`, and
  `service_role` do not exist; all statements targeting those roles check `pg_roles` first
  so local development migrations continue succeeding cleanly.
- All DDL/DCL in this migration is guarded on PostgreSQL dialect so isolated SQLite test
  environments remain unaffected.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "20261210_0009"
down_revision: Union[str, Sequence[str], None] = "20261210_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_MATRIX_TABLES: tuple[str, ...] = (
    "users",
    "organizations",
    "organization_memberships",
    "refresh_tokens",
    "audit_events",
    "teams",
    "team_memberships",
    "accounts",
    "contacts",
    "account_contacts",
    "leads",
    "custom_field_definitions",
    "custom_field_values",
    "crm_duplicate_rules",
    "pipelines",
    "pipeline_stages",
    "opportunities",
)

_SUPABASE_API_ROLES: tuple[str, ...] = ("anon", "authenticated", "service_role")


def _lockdown_postgresql() -> None:
    tables_literal = ", ".join(f"'{name}'" for name in _MATRIX_TABLES)
    roles_literal = ", ".join(f"'{role}'" for role in _SUPABASE_API_ROLES)

    # 1. Revoke global PUBLIC EXECUTE default on functions created by current_user
    #    (PostgreSQL hardwired acldefault grants EXECUTE to PUBLIC globally unless revoked;
    #    a schema-specific REVOKE does not override global defaults across schemas or aclmerge),
    #    AND revoke public-schema default privileges for PUBLIC and Supabase Data API roles.
    op.execute(
        f"""
DO $$
DECLARE
    target_role text;
BEGIN
    EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC', current_user);
    EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC', current_user);
    EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON SEQUENCES FROM PUBLIC', current_user);
    EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM PUBLIC', current_user);

    FOREACH target_role IN ARRAY ARRAY[{roles_literal}]
    LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = target_role) THEN
            EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON TABLES FROM %I', current_user, target_role);
            EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON SEQUENCES FROM %I', current_user, target_role);
            EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM %I', current_user, target_role);
        END IF;
    END LOOP;
END
$$
"""
    )

    # 2. Revoke table, sequence, and function privileges on existing public schema objects
    #    from PUBLIC and Supabase API roles (including service_role, which bypasses RLS).
    op.execute(
        f"""
DO $$
DECLARE
    tbl text;
    target_role text;
BEGIN
    EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC';
    EXECUTE 'REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC';

    FOREACH tbl IN ARRAY ARRAY[{tables_literal}]
    LOOP
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC', tbl);
    END LOOP;

    IF to_regclass('public.alembic_version') IS NOT NULL THEN
        EXECUTE 'REVOKE ALL ON TABLE public.alembic_version FROM PUBLIC';
    END IF;

    FOREACH target_role IN ARRAY ARRAY[{roles_literal}]
    LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = target_role) THEN
            EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', target_role);
            EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM %I', target_role);
            FOREACH tbl IN ARRAY ARRAY[{tables_literal}]
            LOOP
                EXECUTE format('REVOKE ALL ON TABLE public.%I FROM %I', tbl, target_role);
            END LOOP;
            IF to_regclass('public.alembic_version') IS NOT NULL THEN
                EXECUTE format('REVOKE ALL ON TABLE public.alembic_version FROM %I', target_role);
            END IF;
        END IF;
    END LOOP;
END
$$
"""
    )

    # 3. Enable deny-by-default Row-Level Security on all MatriX tables and alembic_version.
    #    No permissive policies are created for anon/authenticated; FastAPI's postgres role
    #    retains access via table ownership and BYPASSRLS without using Supabase Auth.
    for table_name in _MATRIX_TABLES:
        op.execute(f"ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY")

    op.execute(
        """
DO $$
BEGIN
    IF to_regclass('public.alembic_version') IS NOT NULL THEN
        EXECUTE 'ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY';
    END IF;
END
$$
"""
    )

    # 4. Enforce PostgreSQL-level append-only immutability on audit_events against
    #    UPDATE, DELETE, and TRUNCATE (even by table owner / service_role).
    op.execute(
        """
CREATE OR REPLACE FUNCTION public.prevent_audit_events_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'audit_events is append-only: % operations are prohibited', TG_OP;
END;
$$
"""
    )
    op.execute(
        """
CREATE TRIGGER trg_audit_events_prevent_update_delete
BEFORE UPDATE OR DELETE ON public.audit_events
FOR EACH ROW
EXECUTE FUNCTION public.prevent_audit_events_mutation()
"""
    )
    op.execute(
        """
CREATE TRIGGER trg_audit_events_prevent_truncate
BEFORE TRUNCATE ON public.audit_events
FOR EACH STATEMENT
EXECUTE FUNCTION public.prevent_audit_events_mutation()
"""
    )
    op.execute(
        f"""
DO $$
DECLARE
    target_role text;
BEGIN
    REVOKE ALL ON FUNCTION public.prevent_audit_events_mutation() FROM PUBLIC;
    FOREACH target_role IN ARRAY ARRAY[{roles_literal}]
    LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = target_role) THEN
            EXECUTE format('REVOKE ALL ON FUNCTION public.prevent_audit_events_mutation() FROM %I', target_role);
        END IF;
    END LOOP;
END
$$
"""
    )


def _unlock_postgresql() -> None:
    tables_literal = ", ".join(f"'{name}'" for name in _MATRIX_TABLES)
    roles_literal = ", ".join(f"'{role}'" for role in _SUPABASE_API_ROLES)

    # 1. Remove append-only triggers and function without touching audit_events rows.
    op.execute(
        "DROP TRIGGER IF EXISTS trg_audit_events_prevent_truncate ON public.audit_events"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_audit_events_prevent_update_delete ON public.audit_events"
    )
    op.execute("DROP FUNCTION IF EXISTS public.prevent_audit_events_mutation()")

    # 2. Disable Row-Level Security on MatriX tables and alembic_version without dropping data.
    op.execute(
        """
DO $$
BEGIN
    IF to_regclass('public.alembic_version') IS NOT NULL THEN
        EXECUTE 'ALTER TABLE public.alembic_version DISABLE ROW LEVEL SECURITY';
    END IF;
END
$$
"""
    )
    for table_name in reversed(_MATRIX_TABLES):
        op.execute(f"ALTER TABLE public.{table_name} DISABLE ROW LEVEL SECURITY")

    # 3. Restore pre-0009 global PUBLIC function EXECUTE default (matching PostgreSQL acldefault)
    #    and schema-specific Supabase role privileges and default privileges cleanly without
    #    broadening PUBLIC grants beyond the verified pre-migration state or dropping data.
    op.execute(
        f"""
DO $$
DECLARE
    tbl text;
    target_role text;
BEGIN
    EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I GRANT EXECUTE ON FUNCTIONS TO PUBLIC', current_user);

    FOREACH target_role IN ARRAY ARRAY[{roles_literal}]
    LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = target_role) THEN
            EXECUTE format('GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO %I', target_role);
            EXECUTE format('GRANT ALL ON ALL FUNCTIONS IN SCHEMA public TO %I', target_role);
            FOREACH tbl IN ARRAY ARRAY[{tables_literal}]
            LOOP
                EXECUTE format('GRANT ALL ON TABLE public.%I TO %I', tbl, target_role);
            END LOOP;
            IF to_regclass('public.alembic_version') IS NOT NULL THEN
                EXECUTE format('GRANT ALL ON TABLE public.alembic_version TO %I', target_role);
            END IF;

            EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT ALL ON TABLES TO %I', current_user, target_role);
            EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT ALL ON SEQUENCES TO %I', current_user, target_role);
            EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT ALL ON FUNCTIONS TO %I', current_user, target_role);
        END IF;
    END LOOP;
END
$$
"""
    )


def upgrade() -> None:
    if op.get_context().dialect.name == "postgresql":
        _lockdown_postgresql()


def downgrade() -> None:
    if op.get_context().dialect.name == "postgresql":
        _unlock_postgresql()
