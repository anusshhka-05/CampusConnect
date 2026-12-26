"""Phase 3 tests: team discovery, memberships, permissions, and capacity."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import inspect

from app.extensions import db
from app.models import Notification, Skill, Team, TeamMember, User, UserSkill
from app.services.team_matching import compute_team_skill_match


def _user(db_session, email: str, role: str = "student") -> User:
    user = User(
        full_name=email.split("@")[0].title(),
        email=email,
        role=role,
        branch="Computer Science",
        semester=4,
    )
    user.set_password("SecurePass123!")
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, email: str) -> None:
    response = client.post(
        "/auth/login",
        data={"email": email, "password": "SecurePass123!"},
    )
    assert response.status_code == 302


def _team(db_session, owner: User, name: str, **kwargs) -> Team:
    team = Team(
        name=name,
        event_name=kwargs.get("event_name", "Campus Hackathon"),
        description=kwargs.get("description", f"Building a project with {name}."),
        required_skills=kwargs.get("required_skills", "Python, Design"),
        max_members=kwargs.get("max_members", 4),
        owner_id=owner.id,
        is_open=kwargs.get("is_open", True),
    )
    db_session.add(team)
    db_session.flush()
    db_session.add(
        TeamMember(
            team_id=team.id,
            user_id=owner.id,
            role="Owner",
            status="Accepted",
            joined_at=datetime.now(timezone.utc),
        )
    )
    db_session.commit()
    return team


def _team_form_data(**overrides) -> dict[str, str]:
    data = {
        "name": "Campus Builders",
        "event_name": "Spring Hackathon",
        "description": "Building a sustainable campus companion app.",
        "required_skills": "Python, Flask, Python",
        "max_members": "3",
        "is_open": "y",
    }
    data.update(overrides)
    return data


def test_team_creation_validates_fields_and_adds_leader_as_member(client, db_session):
    owner = _user(db_session, "owner@example.edu")
    _login(client, owner.email)

    invalid = client.post(
        "/teams/new",
        data=_team_form_data(name="x", max_members="11"),
    )
    assert invalid.status_code == 200
    assert "Team name must be 3 to 120 characters" in invalid.get_data(as_text=True)
    assert "Team size must be between 2 and 10" in invalid.get_data(as_text=True)
    assert db_session.scalar(db.select(db.func.count(Team.id))) == 0

    response = client.post(
        "/teams/new", data=_team_form_data(), follow_redirects=True
    )
    assert response.status_code == 200
    team = db_session.scalar(db.select(Team).filter_by(name="Campus Builders"))
    assert team is not None
    assert team.owner_id == owner.id
    assert team.required_skills == "Python, Flask"
    leader = db_session.scalar(
        db.select(TeamMember).filter_by(team_id=team.id, user_id=owner.id)
    )
    assert leader is not None
    assert (leader.role, leader.status) == ("Owner", "Accepted")
    assert team.accepted_member_count() == 1


def test_team_search_skill_availability_and_skill_match(client, db_session):
    leader = _user(db_session, "leader@example.edu")
    student = _user(db_session, "match@example.edu")
    team = _team(db_session, leader, "Python Pioneers", required_skills="Python, Flask")
    closed = _team(
        db_session, leader, "Closed Designers", required_skills="Figma", is_open=False
    )
    python = Skill(name="Python", category="Programming")
    db_session.add(python)
    db_session.flush()
    db_session.add(UserSkill(user_id=student.id, skill_id=python.id, proficiency="Advanced"))
    db_session.commit()
    _login(client, student.email)

    response = client.get("/teams/?q=Hackathon&skill=Python&availability=open")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert team.name in html
    assert closed.name not in html
    assert "50% match" in html

    all_teams = client.get("/teams/?availability=all")
    assert closed.name in all_teams.get_data(as_text=True)
    match = compute_team_skill_match(["py"], team)
    assert match.score == 50
    assert match.matched_skills == ["Python"]
    assert match.missing_skills == ["Flask"]


def test_join_request_duplicate_rejection_retry_and_notifications(client, db_session):
    owner = _user(db_session, "owner@example.edu")
    applicant = _user(db_session, "applicant@example.edu")
    team = _team(db_session, owner, "Open Team")
    _login(client, applicant.email)

    response = client.post(
        f"/teams/{team.id}/request", data={"message": "I can build the API."}
    )
    assert response.status_code == 302
    request_row = db_session.scalar(
        db.select(TeamMember).filter_by(team_id=team.id, user_id=applicant.id)
    )
    assert request_row is not None
    assert (request_row.status, request_row.message) == (
        "Pending",
        "I can build the API.",
    )
    assert db_session.scalar(
        db.select(Notification).filter_by(
            user_id=owner.id, title="New team join request"
        )
    ) is not None

    client.post(f"/teams/{team.id}/request", data={"message": "Duplicate"})
    assert db_session.scalar(
        db.select(db.func.count(TeamMember.id)).filter_by(
            team_id=team.id, user_id=applicant.id
        )
    ) == 1
    client.post("/auth/logout")

    _login(client, owner.email)
    assert client.post(
        f"/teams/{team.id}/requests/{request_row.id}/reject"
    ).status_code == 302
    db_session.refresh(request_row)
    assert request_row.status == "Rejected"
    client.post("/auth/logout")

    _login(client, applicant.email)
    client.post(
        f"/teams/{team.id}/request", data={"message": "I can own the API."}
    )
    db_session.refresh(request_row)
    assert request_row.status == "Pending"
    assert request_row.message == "I can own the API."


def test_leader_accepts_request_and_full_team_stops_recruiting(client, db_session):
    owner = _user(db_session, "owner@example.edu")
    first = _user(db_session, "first@example.edu")
    next_applicant = _user(db_session, "next@example.edu")
    team = _team(db_session, owner, "Small Team", max_members=2)
    pending = TeamMember(
        team_id=team.id,
        user_id=first.id,
        status="Pending",
        message="I can contribute.",
    )
    db_session.add(pending)
    db_session.commit()
    _login(client, owner.email)

    response = client.post(
        f"/teams/{team.id}/requests/{pending.id}/accept", follow_redirects=True
    )
    assert response.status_code == 200
    db_session.refresh(team)
    db_session.refresh(pending)
    assert pending.status == "Accepted"
    assert pending.joined_at is not None
    assert team.is_open is False
    assert team.accepted_member_count() == team.max_members

    client.post("/auth/logout")
    _login(client, next_applicant.email)
    client.post(f"/teams/{team.id}/request")
    assert db_session.scalar(
        db.select(TeamMember).filter_by(team_id=team.id, user_id=next_applicant.id)
    ) is None


def test_full_team_cannot_accept_another_pending_request(client, db_session):
    owner = _user(db_session, "owner@example.edu")
    accepted = _user(db_session, "accepted@example.edu")
    pending_user = _user(db_session, "pending@example.edu")
    team = _team(db_session, owner, "Already Full", max_members=2)
    accepted_row = TeamMember(
        team_id=team.id, user_id=accepted.id, status="Accepted", role="Member"
    )
    pending_row = TeamMember(
        team_id=team.id, user_id=pending_user.id, status="Pending", role="Member"
    )
    db_session.add_all([accepted_row, pending_row])
    db_session.commit()
    _login(client, owner.email)

    response = client.post(
        f"/teams/{team.id}/requests/{pending_row.id}/accept", follow_redirects=True
    )
    assert response.status_code == 200
    db_session.refresh(pending_row)
    db_session.refresh(team)
    assert pending_row.status == "Pending"
    assert team.is_open is False
    assert team.accepted_member_count() == 2


def test_only_team_leader_can_edit_or_resolve_requests(client, db_session):
    owner = _user(db_session, "owner@example.edu")
    other = _user(db_session, "other@example.edu")
    requester = _user(db_session, "requester@example.edu")
    team = _team(db_session, owner, "Permission Team")
    pending = TeamMember(team_id=team.id, user_id=requester.id, status="Pending")
    db_session.add(pending)
    db_session.commit()
    _login(client, other.email)

    assert client.get(f"/teams/{team.id}/edit").status_code == 403
    assert client.post(f"/teams/{team.id}/requests/{pending.id}/accept").status_code == 403
    assert client.post(f"/teams/{team.id}/requests/{pending.id}/reject").status_code == 403
    assert client.post(f"/teams/{team.id}/request").status_code == 302
    assert client.post(f"/teams/{team.id}/requests/9999/accept").status_code == 403
    db_session.refresh(pending)
    assert pending.status == "Pending"


def test_leader_edits_team_and_cannot_reopen_it_without_a_free_seat(
    client, db_session
):
    owner = _user(db_session, "owner@example.edu")
    member = _user(db_session, "member@example.edu")
    team = _team(db_session, owner, "Managed Team", max_members=2)
    db_session.add(
        TeamMember(
            team_id=team.id,
            user_id=member.id,
            status="Accepted",
            role="Member",
        )
    )
    db_session.commit()
    _login(client, owner.email)

    full_open = client.post(
        f"/teams/{team.id}/edit",
        data=_team_form_data(
            name="Managed Team",
            max_members="2",
            is_open="y",
        ),
    )
    assert full_open.status_code == 200
    assert "A full team cannot accept requests" in full_open.get_data(as_text=True)
    db_session.refresh(team)
    assert team.is_open is True

    response = client.post(
        f"/teams/{team.id}/edit",
        data=_team_form_data(
            name="Managed Team Updated",
            event_name="Updated Hackathon",
            max_members="3",
            is_open="y",
        ),
        follow_redirects=True,
    )
    assert response.status_code == 200
    db_session.refresh(team)
    assert team.name == "Managed Team Updated"
    assert team.event_name == "Updated Hackathon"
    assert team.max_members == 3
    assert team.is_open is True


def test_join_request_details_are_private_to_leader_and_requester(
    client, db_session
):
    owner = _user(db_session, "owner@example.edu")
    requester = _user(db_session, "requester@example.edu")
    observer = _user(db_session, "observer@example.edu")
    team = _team(db_session, owner, "Private Requests")
    pending = TeamMember(
        team_id=team.id,
        user_id=requester.id,
        status="Pending",
        message="Private request message",
    )
    db_session.add(pending)
    db_session.commit()

    _login(client, observer.email)
    observer_page = client.get(f"/teams/{team.id}")
    assert observer_page.status_code == 200
    assert "Private request message" not in observer_page.get_data(as_text=True)
    client.post("/auth/logout")

    _login(client, owner.email)
    owner_page = client.get(f"/teams/{team.id}")
    assert "Private request message" in owner_page.get_data(as_text=True)


def test_admin_cannot_create_or_join_student_teams(client, db_session):
    admin = _user(db_session, "admin@example.edu", role="admin")
    owner = _user(db_session, "owner@example.edu")
    team = _team(db_session, owner, "Student Team")
    _login(client, admin.email)

    assert client.get("/teams/new").status_code == 403
    assert client.post(f"/teams/{team.id}/request").status_code == 403


def test_team_dashboard_integration_and_schema_uses_existing_columns(client, db_session):
    owner = _user(db_session, "owner@example.edu")
    team = _team(db_session, owner, "Dashboard Team")
    pending_user = _user(db_session, "pending@example.edu")
    db_session.add(
        TeamMember(team_id=team.id, user_id=pending_user.id, status="Pending")
    )
    db_session.commit()
    _login(client, owner.email)

    response = client.get("/dashboard/")
    assert response.status_code == 200
    assert "Hackathon Teams" in response.get_data(as_text=True)
    assert team.name in response.get_data(as_text=True)
    assert "1 pending request" in response.get_data(as_text=True)

    team_columns = {column["name"] for column in inspect(db.engine).get_columns("teams")}
    membership_columns = {
        column["name"] for column in inspect(db.engine).get_columns("team_members")
    }
    assert {
        "name",
        "event_name",
        "description",
        "required_skills",
        "max_members",
        "owner_id",
        "is_open",
    } <= team_columns
    assert {
        "team_id",
        "user_id",
        "role",
        "status",
        "message",
        "joined_at",
    } <= membership_columns


def test_reinitializing_existing_team_schema_preserves_team_records(db_session):
    owner = _user(db_session, "owner@example.edu")
    team = _team(db_session, owner, "Keep Existing Team")
    member_id = db_session.scalar(
        db.select(TeamMember.id).filter_by(team_id=team.id, user_id=owner.id)
    )

    db.create_all()

    assert db.session.get(Team, team.id) is not None
    assert db.session.get(TeamMember, member_id) is not None
