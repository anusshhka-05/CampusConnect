"""Model package exports.

Importing models here ensures SQLAlchemy knows about every table whenever
`db.create_all()` is called.
"""

from app.models.event import EVENT_CATEGORIES, Event
from app.models.internship import (
    ACTIVE_APPLICATION_STATUSES,
    APPLICATION_STATUSES,
    WORK_MODES,
    Application,
    Internship,
)
from app.models.notification import Notification
from app.models.resource import RESOURCE_REVIEW_STATUSES, Resource
from app.models.team import Team, TeamMember
from app.models.user import Skill, User, UserSkill

__all__ = [
    "ACTIVE_APPLICATION_STATUSES",
    "APPLICATION_STATUSES",
    "EVENT_CATEGORIES",
    "WORK_MODES",
    "Application",
    "Event",
    "Internship",
    "Notification",
    "Resource",
    "RESOURCE_REVIEW_STATUSES",
    "Skill",
    "Team",
    "TeamMember",
    "User",
    "UserSkill",
]
