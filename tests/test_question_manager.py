import csv

import pytest

from app.database.db import Database
from app.services.question_manager import QuestionManager


def _create_admin_user(db: Database) -> int:
    return db.execute(
        """
        INSERT INTO users(user_id, name, password_hash, role, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("admin", "Administrator", "hashed", "admin", db.now()),
    )


def _sample_payload(**overrides):
    payload = {
        "subject": "Mining Engineering",
        "topic": "Mine Ventilation",
        "difficulty": "medium",
        "question_text": "Which instrument is commonly used to measure airflow in mine ventilation?",
        "option_a": "Anemometer",
        "option_b": "Clinometer",
        "option_c": "Barometer",
        "option_d": "Hydrometer",
        "correct_option": "A",
        "explanation": "An anemometer measures air velocity.",
        "marks": 1,
        "negative_marks": 0.25,
        "time_limit_sec": 60,
        "tags": ["ventilation", "instrumentation"],
        "question_type": "mcq",
        "status": "approved",
    }
    payload.update(overrides)
    return payload


def test_question_crud_roundtrip(tmp_path):
    db = Database(tmp_path / "test.sqlite")
    db.initialize()
    admin_id = _create_admin_user(db)
    manager = QuestionManager(db)

    question_id = manager.add_question(_sample_payload(), created_by=admin_id, approved_by=admin_id)
    stored = manager.get_question(question_id)

    assert stored is not None
    assert stored["status"] == "approved"
    assert stored["approved_by"] == admin_id
    assert stored["tags"] == ["ventilation", "instrumentation"]

    manager.update_question(
        question_id,
        _sample_payload(topic="Mine Safety", correct_option="B", status="pending"),
        approved_by=admin_id,
    )
    updated = manager.get_question(question_id)

    assert updated is not None
    assert updated["topic"] == "Mine Safety"
    assert updated["correct_option"] == "B"
    assert updated["status"] == "pending"
    assert updated["approved_by"] is None

    manager.set_status(question_id, "approved", admin_id=admin_id)
    approved = manager.get_question(question_id)
    assert approved is not None
    assert approved["status"] == "approved"
    assert approved["approved_by"] == admin_id

    search_results = manager.search(keyword="airflow", subject="Mining Engineering", topic="Mine Safety")
    assert [row["id"] for row in search_results] == [question_id]

    manager.delete_question(question_id)
    assert manager.get_question(question_id) is None


def test_question_import_export_and_distinct_values(tmp_path):
    db = Database(tmp_path / "test.sqlite")
    db.initialize()
    manager = QuestionManager(db)

    first_id = manager.add_question(_sample_payload(tags="ventilation, airflow", status="pending"))
    second_id = manager.add_question(
        _sample_payload(
            topic="Rock Mechanics",
            difficulty="hard",
            question_text="Which property describes rock resistance to deformation?",
            correct_option="C",
            status="approved",
        )
    )

    assert first_id != second_id

    export_path = tmp_path / "questions.csv"
    template_path = tmp_path / "template.csv"

    manager.export_to_csv(export_path)
    manager.export_template(template_path)

    exported_rows = list(csv.DictReader(export_path.open("r", encoding="utf-8")))
    template_headers = next(csv.reader(template_path.open("r", encoding="utf-8")))

    assert len(exported_rows) == 2
    assert exported_rows[0]["tags"]
    assert "question_text" in template_headers
    assert manager.distinct_values("topic") == ["Mine Ventilation", "Rock Mechanics"]

    imported_db = Database(tmp_path / "imported.sqlite")
    imported_db.initialize()
    imported_manager = QuestionManager(imported_db)
    imported_count = imported_manager.import_from_csv(export_path)

    assert imported_count == 2
    imported_rows = imported_manager.search(status="approved")
    assert len(imported_rows) == 1
    assert imported_rows[0]["topic"] == "Rock Mechanics"


def test_question_validation_rejects_invalid_option(tmp_path):
    db = Database(tmp_path / "test.sqlite")
    db.initialize()
    manager = QuestionManager(db)

    with pytest.raises(ValueError, match="Correct option"):
        manager.add_question(_sample_payload(correct_option="Z"))
