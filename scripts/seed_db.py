"""Idempotent fictional seed data script for CampusConnect.

All internships, events, users, and notifications created here are clearly
labeled fictional sample records for local development and demonstration.

Usage:
    python scripts/seed_db.py
"""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from app.extensions import db
from app.models import (
    Application,
    Event,
    Internship,
    Notification,
    Skill,
    Team,
    TeamMember,
    User,
    UserSkill,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_or_create_skill(name: str, category: str) -> Skill:
    skill = db.session.scalar(db.select(Skill).filter_by(name=name))
    if skill is None:
        skill = Skill(name=name, category=category)
        db.session.add(skill)
        db.session.flush()
    return skill


def _get_or_create_user(
    email: str,
    full_name: str,
    password: str,
    role: str = "student",
    **profile_fields,
) -> tuple[User, bool]:
    user = db.session.scalar(db.select(User).filter_by(email=email))
    if user is not None:
        return user, False
    user = User(full_name=full_name, email=email, role=role, **profile_fields)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    return user, True


def seed_database(config_name: str | None = None) -> dict[str, int]:
    """Populate the database with clearly labeled fictional demo data.

    Safety rule: Demo seeding (fictional student accounts and default admin
    credentials) is strictly blocked when running in production.
    """
    env = (config_name or os.getenv("FLASK_ENV", "development")).strip().lower()
    if env == "production":
        raise RuntimeError(
            "Refusing to run demo seed script in production. "
            "Create real administrator accounts securely instead."
        )

    app = create_app(config_name)

    admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@campusconnect.local")
    admin_password = os.getenv("SEED_ADMIN_PASSWORD") or "ChangeMe123!"

    counts = {
        "skills": 0,
        "users": 0,
        "internships": 0,
        "applications": 0,
        "teams": 0,
        "team_members": 0,
        "events": 0,
        "notifications": 0,
    }

    with app.app_context():
        db.create_all()

        # 1. Skills catalog
        skill_data = [
            ("Python", "Programming"),
            ("JavaScript", "Programming"),
            ("Java", "Programming"),
            ("C++", "Programming"),
            ("Flask", "Web"),
            ("HTML/CSS", "Web"),
            ("SQL", "Data"),
            ("Git", "Tools"),
            ("Machine Learning", "Data"),
            ("UI/UX Design", "Design"),
        ]
        skills_map: dict[str, Skill] = {}
        for name, category in skill_data:
            existing = db.session.scalar(db.select(Skill).filter_by(name=name))
            if existing is None:
                existing = _get_or_create_skill(name, category)
                counts["skills"] += 1
            skills_map[name] = existing

        # 2. Fictional demo users (1 admin + 2 students)
        admin, created = _get_or_create_user(
            email=admin_email,
            full_name="CampusConnect Admin (Demo)",
            password=admin_password,
            role="admin",
            branch="Administration",
            bio="Demo administrator account for managing listings and events.",
        )
        if created:
            counts["users"] += 1

        student1, created = _get_or_create_user(
            email="aarav.sharma@example.edu",
            full_name="Aarav Sharma",
            password="StudentDemo123!",
            role="student",
            branch="Computer Science",
            semester=4,
            bio="Second-year CSE student exploring backend web dev and hackathons.",
            interests="Web Development, Open Source, AI",
            github_url="https://github.com/example-aarav",
            linkedin_url="https://linkedin.com/in/example-aarav",
        )
        if created:
            counts["users"] += 1

        student2, created = _get_or_create_user(
            email="priya.nair@example.edu",
            full_name="Priya Nair",
            password="StudentDemo123!",
            role="student",
            branch="Information Technology",
            semester=4,
            bio="Interested in UI/UX design, frontend apps, and data storytelling.",
            interests="Design Systems, Frontend, Analytics",
            github_url="https://github.com/example-priya",
            linkedin_url="https://linkedin.com/in/example-priya",
        )
        if created:
            counts["users"] += 1

        # Link skills to demo students
        for user, pairs in [
            (student1, [("Python", "Intermediate"), ("Flask", "Beginner"), ("SQL", "Beginner"), ("Git", "Intermediate")]),
            (student2, [("JavaScript", "Intermediate"), ("HTML/CSS", "Advanced"), ("UI/UX Design", "Intermediate"), ("Python", "Beginner")]),
        ]:
            for skill_name, proficiency in pairs:
                skill = skills_map[skill_name]
                exists = db.session.scalar(
                    db.select(UserSkill).filter_by(user_id=user.id, skill_id=skill.id)
                )
                if exists is None:
                    db.session.add(
                        UserSkill(user_id=user.id, skill_id=skill.id, proficiency=proficiency)
                    )

        # 3. Fictional demo internships (clearly labeled [DEMO] and is_demo=True)
        today = date.today()
        internship_data = [
            {
                "title": "[DEMO] Junior Python Backend Intern",
                "company": "Asterisk Labs (Fictional)",
                "location": "Remote",
                "work_mode": "Remote",
                "stipend": "₹12,000 / month (Sample)",
                "duration": "2 months",
                "description": (
                    "Fictional demo listing for CampusConnect testing. Work on REST "
                    "endpoints, SQLite queries, and automated tests alongside mentors."
                ),
                "required_skills": "Python, Flask, SQL, Git",
                "external_url": "https://example.com/demo-python-intern",
                "deadline": today + timedelta(days=18),
            },
            {
                "title": "[DEMO] Frontend UI Development Intern",
                "company": "PixelCraft Studios (Fictional)",
                "location": "Bengaluru (Sample)",
                "work_mode": "Hybrid",
                "stipend": "₹15,000 / month (Sample)",
                "duration": "3 months",
                "description": (
                    "Fictional demo listing. Build responsive Bootstrap layouts, accessible "
                    "forms, and interactive dashboard widgets."
                ),
                "required_skills": "HTML/CSS, JavaScript, UI/UX Design, Git",
                "external_url": "https://example.com/demo-frontend-intern",
                "deadline": today + timedelta(days=25),
            },
            {
                "title": "[DEMO] Data Analytics Intern",
                "company": "Northstar Metrics (Fictional)",
                "location": "Remote",
                "work_mode": "Remote",
                "stipend": "₹10,000 / month (Sample)",
                "duration": "2 months",
                "description": (
                    "Fictional demo listing. Clean CSV datasets, write SQL aggregations, "
                    "and summarize insights in simple charts."
                ),
                "required_skills": "Python, SQL, Machine Learning",
                "external_url": "https://example.com/demo-data-intern",
                "deadline": today + timedelta(days=12),
            },
            {
                "title": "[DEMO] Software Engineering Trainee Intern",
                "company": "CloudBridge Tech (Fictional)",
                "location": "Hyderabad (Sample)",
                "work_mode": "On-site",
                "stipend": "₹18,000 / month (Sample)",
                "duration": "6 months",
                "description": (
                    "Fictional demo listing. Pair-program on backend services, write unit "
                    "tests, and participate in code reviews."
                ),
                "required_skills": "Java, C++, SQL, Git",
                "external_url": "https://example.com/demo-swe-intern",
                "deadline": today + timedelta(days=32),
            },
            {
                "title": "[DEMO] Full-Stack Web Intern (Flask + JS)",
                "company": "BrightPath Digital (Fictional)",
                "location": "Pune (Sample)",
                "work_mode": "Hybrid",
                "stipend": "₹14,000 / month (Sample)",
                "duration": "3 months",
                "description": (
                    "Fictional demo listing. Connect Flask APIs with responsive frontend "
                    "components and improve accessibility across student dashboards."
                ),
                "required_skills": "Python, Flask, JavaScript, HTML/CSS, SQL",
                "external_url": "https://example.com/demo-fullstack-intern",
                "deadline": today + timedelta(days=20),
            },
            {
                "title": "[DEMO] Open Source Documentation Contributor",
                "company": "DevCommons Initiative (Fictional)",
                "location": "Remote",
                "work_mode": "Remote",
                "stipend": "Unpaid (Sample)",
                "duration": "6 weeks",
                "description": (
                    "Fictional unpaid learning listing. Write beginner-friendly guides, "
                    "fix typos in README files, and review starter pull requests."
                ),
                "required_skills": "Git, HTML/CSS, Python",
                "external_url": "https://example.com/demo-oss-contributor",
                "deadline": today + timedelta(days=15),
            },
            {
                "title": "[DEMO] UI/UX Product Design Intern",
                "company": "Mosaic Studio (Fictional)",
                "location": "Mumbai (Sample)",
                "work_mode": "Hybrid",
                "stipend": "₹11,000 / month (Sample)",
                "duration": "2 months",
                "description": (
                    "Fictional demo listing. Create wireframes, color palettes, and "
                    "mobile-first prototypes for student productivity tools."
                ),
                "required_skills": "UI/UX Design, HTML/CSS",
                "external_url": "https://example.com/demo-uiux-intern",
                "deadline": today + timedelta(days=9),
            },
            {
                "title": "[DEMO] Cloud Basics Intern (Expired Sample)",
                "company": "Skyline Systems (Fictional)",
                "location": "Bengaluru (Sample)",
                "work_mode": "On-site",
                "stipend": "₹16,000 / month (Sample)",
                "duration": "3 months",
                "description": (
                    "Fictional expired demo listing used to verify that CampusConnect "
                    "clearly labels past deadlines and blocks new applications."
                ),
                "required_skills": "Python, Git, SQL",
                "external_url": "https://example.com/demo-expired-intern",
                "deadline": today - timedelta(days=10),
            },
        ]
        demo_internships: list[Internship] = []
        for item in internship_data:
            existing = db.session.scalar(
                db.select(Internship).filter_by(title=item["title"], company=item["company"])
            )
            if existing is None:
                existing = Internship(**item, is_demo=True, is_active=True, created_by_id=admin.id)
                db.session.add(existing)
                db.session.flush()
                counts["internships"] += 1
            demo_internships.append(existing)

        # 4. Sample applications for Aarav
        sample_apps = [
            (student1, demo_internships[0], "Applied", "Submitted portfolio link (demo note)."),
            (student1, demo_internships[2], "Saved", "Want to revise SQL joins before applying."),
        ]
        for user, internship, status, notes in sample_apps:
            exists = db.session.scalar(
                db.select(Application).filter_by(
                    user_id=user.id, internship_id=internship.id
                )
            )
            if exists is None:
                db.session.add(
                    Application(
                        user_id=user.id,
                        internship_id=internship.id,
                        status=status,
                        notes=notes,
                        applied_at=_utc_now() if status == "Applied" else None,
                    )
                )
                counts["applications"] += 1

        # 5. Sample hackathon team
        team = db.session.scalar(db.select(Team).filter_by(name="CodeSprint Builders (Demo)"))
        if team is None:
            team = Team(
                name="CodeSprint Builders (Demo)",
                event_name="[SAMPLE] Campus Spring Hackathon",
                description=(
                    "Demo team building a student study planner web app. Looking for "
                    "one backend helper and one UI designer."
                ),
                required_skills="Python, Flask, UI/UX Design",
                max_members=4,
                owner_id=student1.id,
                is_open=True,
            )
            db.session.add(team)
            db.session.flush()
            counts["teams"] += 1

        for member_user, role, status, message in [
            (student1, "Owner", "Accepted", "Team creator"),
            (student2, "Member", "Pending", "I can help with responsive UI and Bootstrap!"),
        ]:
            exists = db.session.scalar(
                db.select(TeamMember).filter_by(team_id=team.id, user_id=member_user.id)
            )
            if exists is None:
                db.session.add(
                    TeamMember(
                        team_id=team.id,
                        user_id=member_user.id,
                        role=role,
                        status=status,
                        message=message,
                        joined_at=_utc_now() if status == "Accepted" else None,
                    )
                )
                counts["team_members"] += 1

        # 6. Clearly labeled sample college events
        event_data = [
            {
                "title": "[SAMPLE] Intro to Flask & REST APIs Workshop",
                "description": (
                    "Sample event listing. Hands-on beginner session covering routes, "
                    "templates, and database basics."
                ),
                "category": "Workshop",
                "event_date": _utc_now() + timedelta(days=7),
                "location": "Seminar Hall B (Sample)",
                "organizer": "Coding Club (Demo)",
                "registration_url": "https://example.com/sample-flask-workshop",
            },
            {
                "title": "[SAMPLE] Campus Spring Hackathon",
                "description": (
                    "Sample event listing. 24-hour student hackathon focused on campus "
                    "productivity and sustainability projects."
                ),
                "category": "Hackathon",
                "event_date": _utc_now() + timedelta(days=21),
                "location": "Innovation Lab (Sample)",
                "organizer": "Tech Society (Demo)",
                "registration_url": "https://example.com/sample-hackathon",
            },
            {
                "title": "[SAMPLE] Internship Resume & Interview Clinic",
                "description": (
                    "Sample event listing. Senior students share practical tips on GitHub "
                    "portfolios, resumes, and technical interviews."
                ),
                "category": "Seminar",
                "event_date": _utc_now() + timedelta(days=14),
                "location": "Auditorium 1 (Sample)",
                "organizer": "Placement Cell (Demo)",
                "registration_url": "https://example.com/sample-resume-clinic",
            },
        ]
        for item in event_data:
            exists = db.session.scalar(db.select(Event).filter_by(title=item["title"]))
            if exists is None:
                db.session.add(
                    Event(**item, is_demo=True, is_published=True, created_by_id=admin.id)
                )
                counts["events"] += 1

        # 7. Sample notification for Aarav
        welcome_title = "Welcome to CampusConnect (Demo)"
        exists = db.session.scalar(
            db.select(Notification).filter_by(user_id=student1.id, title=welcome_title)
        )
        if exists is None:
            db.session.add(
                Notification(
                    user_id=student1.id,
                    title=welcome_title,
                    message=(
                        "Sample notification: Priya Nair requested to join "
                        "CodeSprint Builders (Demo)."
                    ),
                    category="team",
                    link="/",
                    is_read=False,
                )
            )
            counts["notifications"] += 1

        db.session.commit()

    print("Seed completed (new records added):", counts)
    return counts


if __name__ == "__main__":
    seed_database()
