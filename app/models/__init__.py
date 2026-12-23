"""Model package exports.

Importing models here ensures SQLAlchemy knows about every table whenever
`db.create_all()` is called.
"""

from app.models.event import EVENT_CATEGORIES, Event
from app.models.internship import APPLICATION_STATUSES, Application, Internship
from app.models.notification import Notification
from app.models.resource import Resource
from app.models.team import Team, TeamMember
from app.models.user import Skill, User, UserSkill

__all__ = [
    "APPLICATION_STATUSES",
    "EVENT_CATEGORIES",
    "Application",
    "Event",
    "Internship",
    "Notification",
    "Resource",
    "Skill",
    "Team",
    "TeamMember",
    "User",
    "UserSkill",
]
