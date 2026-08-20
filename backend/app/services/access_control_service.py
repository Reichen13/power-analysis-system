"""Community-scoped access helpers for the single-community pilot."""

from flask import current_app, g


class AccessControlService:
    """Keep role checks and community scoping consistent across blueprints."""

    UNRESTRICTED_ROLES = {"admin", "energy_admin", "operator"}

    @staticmethod
    def current_user():
        return getattr(g, "current_user", None)

    @classmethod
    def accessible_community_ids(cls):
        """Return ``None`` for unrestricted access, otherwise an allowed ID set."""
        if not current_app.config.get("AUTH_REQUIRED"):
            return None
        user = cls.current_user()
        if not user or user.role in cls.UNRESTRICTED_ROLES:
            return None
        if user.role == "project_manager":
            return {item.community_id for item in user.community_assignments}
        # Read-only must still be fail-closed: no assignment means no community,
        # never an implicit global view over bills, customers or anomaly evidence.
        return {item.community_id for item in user.community_assignments}

    @classmethod
    def can_access_community(cls, community_id):
        if community_id is None:
            return False
        allowed = cls.accessible_community_ids()
        return allowed is None or int(community_id) in allowed

    @classmethod
    def apply_community_scope(cls, query, column):
        allowed = cls.accessible_community_ids()
        if allowed is not None:
            query = query.filter(column.in_(allowed))
        return query

    @classmethod
    def actor_name(cls, payload=None):
        user = cls.current_user()
        if user:
            return user.username
        payload = payload or {}
        return str(payload.get("actor") or "local-operator").strip() or "local-operator"
