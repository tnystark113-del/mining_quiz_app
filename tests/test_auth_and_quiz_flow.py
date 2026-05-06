from app.auth.service import AuthService
from app.database.db import Database
from app.services.quiz_engine import QuizEngine
from app.services.question_manager import QuestionManager


def test_auth_recovery_and_admin_reset(tmp_path):
    db = Database(tmp_path / "test.sqlite")
    db.initialize()
    auth = AuthService(db)
    auth.register(
        "admin",
        "Administrator",
        "AdminPass1",
        role="admin",
        security_question="What city were you born in?",
        security_answer="Ranchi",
    )
    auth.register(
        "student",
        "Student One",
        "StudentPass1",
        role="student",
        security_question="What city were you born in?",
        security_answer="Ranchi",
    )

    recovery_code = auth.issue_recovery_code("student")
    auth.reset_password_with_recovery_code("student", recovery_code, "StudentPass2")
    user = auth.login("student", "StudentPass2", role="student")
    assert user.user_id == "student"

    auth.admin_reset_password("admin", "AdminPass1", "student", "StudentPass3")
    relogged = auth.login("student", "StudentPass3", role="student")
    assert relogged.user_id == "student"


def test_real_quiz_session_submission(tmp_path):
    db = Database(tmp_path / "test.sqlite")
    db.initialize()
    auth = AuthService(db)
    question_manager = QuestionManager(db)
    quiz_engine = QuizEngine(db)

    admin = auth.register(
        "admin",
        "Administrator",
        "AdminPass1",
        role="admin",
        security_question="What city were you born in?",
        security_answer="Ranchi",
    )
    student = auth.register(
        "student",
        "Student One",
        "StudentPass1",
        role="student",
        security_question="What city were you born in?",
        security_answer="Ranchi",
    )

    question_manager.add_question(
        {
            "subject": "Mining Engineering",
            "topic": "Mine Ventilation",
            "difficulty": "medium",
            "question_type": "mcq",
            "status": "approved",
            "question_text": "Which instrument measures airflow?",
            "option_a": "Anemometer",
            "option_b": "Clinometer",
            "option_c": "Hydrometer",
            "option_d": "Barometer",
            "correct_option": "A",
            "explanation": "Anemometer measures airflow.",
            "marks": 1,
            "negative_marks": 0.25,
            "time_limit_sec": 60,
        },
        created_by=admin.id,
        approved_by=admin.id,
    )

    session = quiz_engine.create_session(student.id, "Full Mock Test", subject="Mining Engineering", limit=1)
    question = session["state"]["questions"][0]
    quiz_engine.record_response(session["id"], question["id"], selected_option="A", remaining_sec=55)
    result = quiz_engine.submit_session(session["id"])

    assert result["correct_count"] == 1
    assert result["wrong_count"] == 0
    assert result["total_questions"] == 1
