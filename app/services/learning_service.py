"""Learning tools: concept cards, spaced repetition, mistakes, and calculators."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

from app.database.db import Database
from app.models.constants import CALCULATOR_DEFINITIONS, MINING_KNOWLEDGE_BASE


class LearningService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def concept_cards(self, subject: str | None = None, topic: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM concept_cards WHERE 1=1"
        params: list[Any] = []
        if subject:
            sql += " AND subject = ?"
            params.append(subject)
        if topic:
            sql += " AND topic = ?"
            params.append(topic)
        rows = self.db.fetchall(sql + " ORDER BY topic", params)
        cards = []
        for row in rows:
            payload = dict(row)
            payload["formulas"] = self.db.loads(payload.get("formulas"), []) or []
            payload["definitions"] = self.db.loads(payload.get("definitions"), []) or []
            payload["shortcuts"] = self.db.loads(payload.get("shortcuts"), []) or []
            payload["common_mistakes"] = self.db.loads(payload.get("common_mistakes"), []) or []
            cards.append(payload)
        return cards

    def topic_study_pack(self, topic: str) -> dict[str, Any]:
        cards = self.concept_cards(topic=topic)
        if cards:
            return cards[0]
        fallback = MINING_KNOWLEDGE_BASE.get(topic)
        if fallback:
            return fallback
        return {
            "title": topic,
            "theory": "No study card is available yet for this topic.",
            "formulas": [],
            "definitions": [],
            "shortcuts": [],
            "common_mistakes": [],
            "law_reference": "",
        }

    def due_revisions(self, user_id: int) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            """
            SELECT r.*, q.question_text, q.topic
            FROM revision_schedule r
            JOIN questions q ON q.id = r.question_id
            WHERE r.user_id = ? AND r.status = 'pending' AND datetime(r.due_at) <= datetime('now')
            ORDER BY r.due_at ASC
            """,
            (user_id,),
        )
        return [dict(row) for row in rows]

    def complete_revision(self, revision_id: int) -> None:
        self.db.execute(
            "UPDATE revision_schedule SET status = 'done', last_completed_at = ? WHERE id = ?",
            (self.db.now(), revision_id),
        )

    def mistake_summary(self, user_id: int) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            """
            SELECT m.*, q.question_text, q.topic, q.explanation
            FROM mistake_book m
            JOIN questions q ON q.id = m.question_id
            WHERE m.user_id = ?
            ORDER BY m.wrong_count DESC, m.last_wrong_at DESC
            """,
            (user_id,),
        )
        return [dict(row) for row in rows]

    def weak_topics(self, user_id: int) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            """
            SELECT notes AS topic, wrong_count
            FROM mistake_book
            WHERE user_id = ?
            ORDER BY wrong_count DESC, last_wrong_at DESC
            LIMIT 6
            """,
            (user_id,),
        )
        return [dict(row) for row in rows]

    def calculate(self, calculator_key: str, values: list[float]) -> dict[str, Any]:
        if calculator_key not in CALCULATOR_DEFINITIONS:
            raise ValueError("Unsupported calculator.")
        if calculator_key == "air_quantity":
            result = values[0] * values[1]
        elif calculator_key == "fan_pressure":
            result = values[0] * (values[1] ** 2)
        elif calculator_key == "blasting_charge":
            result = values[0] * values[1]
        elif calculator_key == "powder_factor":
            if values[1] == 0:
                raise ValueError("Explosive quantity cannot be zero.")
            result = values[0] / values[1]
        elif calculator_key == "tonnage":
            result = values[0] * values[1]
        elif calculator_key == "slope_angle":
            if values[1] == 0:
                raise ValueError("Horizontal distance cannot be zero.")
            result = math.degrees(math.atan(values[0] / values[1]))
        else:
            raise ValueError("Calculator is not implemented.")

        definition = CALCULATOR_DEFINITIONS[calculator_key]
        return {
            "title": definition["title"],
            "formula": definition["formula"],
            "value": round(result, 4),
            "unit": definition["unit"],
            "computed_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        }

    def mining_law_cards(self) -> list[dict[str, Any]]:
        law_topics = [
            "DGMS Rules",
            "Mine Safety",
            "Mine Legislation",
            "Mine Rescue",
            "Mine Ventilation",
        ]
        cards = []
        for topic in law_topics:
            study = self.topic_study_pack(topic)
            cards.append(
                {
                    "topic": topic,
                    "title": study.get("title", topic),
                    "summary": study.get("theory", ""),
                    "law_reference": study.get("law_reference", ""),
                }
            )
        return cards
