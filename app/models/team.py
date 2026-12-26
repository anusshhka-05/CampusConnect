"""Hackathon Team and TeamMember models."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


def _utc_now() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


class Team(db.Model):
    """A hackathon or technical project team looking for collaborators."""

    __tablename__ = "teams"
    __table_args__ = (
        db.CheckConstraint(
            "max_members >= 2 AND max_members <= 10",
            name="ck_teams_max_members",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    event_name = db.Column(db.String(150), nullable=True)
    description = db.Column(db.Text, nullable=False)
    required_skills = db.Column(db.String(500), nullable=True)
    max_members = db.Column(db.Integer, nullable=False, default=4)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_open = db.Column(db.Boolean, nullable=False, default=True)
    is_moderated_hidden = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false(),
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    owner = db.relationship("User", back_populates="created_teams")
    members = db.relationship(
        "TeamMember",
        back_populates="team",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def skills_list(self) -> list[str]:
        """Return required skills split cleanly as a list."""
        if not self.required_skills:
            return []
        return [s.strip() for s in self.required_skills.split(",") if s.strip()]

    def accepted_member_count(self) -> int:
        """Count accepted members and include the owner if their row is missing."""
        accepted = [member for member in self.members if member.status == "Accepted"]
        if any(member.user_id == self.owner_id for member in accepted):
            return len(accepted)
        return len(accepted) + 1

    def __repr__(self) -> str:
        return f"<Team id={self.id} name={self.name!r} max_members={self.max_members}>"


class TeamMember(db.Model):
    """Represents a user's membership or join request for a team."""

    __tablename__ = "team_members"
    __table_args__ = (
        db.UniqueConstraint("team_id", "user_id", name="uq_team_user_membership"),
        db.CheckConstraint(
            "role IN ('Owner', 'Member')",
            name="ck_team_members_role",
        ),
        db.CheckConstraint(
            "status IN ('Pending', 'Accepted', 'Rejected')",
            name="ck_team_members_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(
        db.Integer,
        db.ForeignKey("teams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(30), nullable=False, default="Member")
    status = db.Column(db.String(20), nullable=False, default="Pending", index=True)
    message = db.Column(db.String(300), nullable=True)
    joined_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    team = db.relationship("Team", back_populates="members")
    user = db.relationship("User", back_populates="team_memberships")

    def __repr__(self) -> str:
        return (
            f"<TeamMember team_id={self.team_id} user_id={self.user_id} "
            f"status={self.status!r}>"
        )
