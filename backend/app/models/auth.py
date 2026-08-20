"""Local users and minimal request audit metadata."""

from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from app import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False, unique=True, index=True)
    display_name = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="viewer", index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )
    last_login_at = db.Column(db.DateTime)

    VALID_ROLES = {"admin", "energy_admin", "project_manager", "operator", "viewer"}

    community_assignments = db.relationship(
        "UserCommunityAccess",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def set_password(self, password):
        if not password or len(password) < 10:
            raise ValueError("密码至少需要10个字符")
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return bool(password) and check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "display_name": self.display_name,
            "role": self.role,
            "community_ids": sorted(item.community_id for item in self.community_assignments),
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
        }


class UserCommunityAccess(db.Model):
    __tablename__ = "user_community_access"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    community_id = db.Column(
        db.Integer,
        db.ForeignKey("communities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    user = db.relationship("User", back_populates="community_assignments")
    community = db.relationship("Community")

    __table_args__ = (
        db.UniqueConstraint("user_id", "community_id", name="uix_user_community"),
    )


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.String(36), nullable=False, unique=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    username = db.Column(db.String(80), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)
    method = db.Column(db.String(10), nullable=False)
    path = db.Column(db.String(255), nullable=False, index=True)
    endpoint = db.Column(db.String(120))
    status_code = db.Column(db.Integer, nullable=False, index=True)
    resource_id = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)

    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "request_id": self.request_id,
            "user_id": self.user_id,
            "username": self.username,
            "role": self.role,
            "method": self.method,
            "path": self.path,
            "endpoint": self.endpoint,
            "status_code": self.status_code,
            "resource_id": self.resource_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
