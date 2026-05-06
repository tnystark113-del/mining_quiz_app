"""Performance analytics and chart-ready data generation."""

from __future__ import annotations

from collections import Counter, defaultdict

from app.database.db import Database


class AnalyticsService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def dashboard_metrics(self, user_id: int) -> dict:
        rows = self.db.fetchall(
            "SELECT * FROM quiz_results WHERE user_id = ? ORDER BY attempted_at",
            (user_id,),
        )
        if not rows:
            return {
                "tests_attempted": 0,
                "average_score": 0,
                "accuracy": 0,
                "speed_qpm": 0,
                "xp": 0,
                "streak": 0,
                "daily_goal": 20,
                "goal_progress": 0,
                "trend": [],
                "subject_progress": {},
                "accuracy_progress": [],
                "topic_heatmap": {},
                "weak_topics": [],
                "recent_tests": [],
                "performance_cards": [],
            }

        user_row = self.db.fetchone(
            "SELECT xp, streak, daily_goal, weak_topics, performance_trend FROM users WHERE id = ?",
            (user_id,),
        )
        attempted = len(rows)
        average_score = sum(row["score"] for row in rows) / attempted
        accuracy = sum(row["accuracy"] for row in rows) / attempted
        speed_qpm = sum(row["speed_qpm"] for row in rows) / attempted
        trend = [
            {
                "attempted_at": row["attempted_at"],
                "score": row["score"],
                "accuracy": row["accuracy"],
            }
            for row in rows
        ]
        subject_progress = defaultdict(list)
        weak_counter = Counter()
        recent_tests: list[dict] = []
        for row in rows:
            subject_progress[row["subject"] or "Mixed"].append(row["score"])
            weak_counter.update(self.db.loads(row["wrong_topics"], []) or [])
            recent_tests.append(
                {
                    "quiz_type": row["quiz_type"],
                    "score": row["score"],
                    "accuracy": row["accuracy"],
                    "attempted_at": row["attempted_at"],
                }
            )
        subject_average = {
            subject: round(sum(values) / max(len(values), 1), 2)
            for subject, values in subject_progress.items()
        }
        accuracy_progress = [
            {"attempted_at": row["attempted_at"], "accuracy": row["accuracy"]}
            for row in rows
        ]
        performance_cards = [
            {"title": "Average Score", "value": round(average_score, 2)},
            {"title": "Accuracy", "value": f"{round(accuracy, 2)}%"},
            {"title": "Speed", "value": f"{round(speed_qpm, 2)} qpm"},
            {"title": "Weak Topics", "value": len(weak_counter)},
        ]
        return {
            "tests_attempted": attempted,
            "average_score": round(average_score, 2),
            "accuracy": round(accuracy, 2),
            "speed_qpm": round(speed_qpm, 2),
            "xp": user_row["xp"] if user_row else 0,
            "streak": user_row["streak"] if user_row else 0,
            "daily_goal": user_row["daily_goal"] if user_row else 20,
            "goal_progress": min(attempted, user_row["daily_goal"] if user_row else 20),
            "trend": trend,
            "subject_progress": subject_average,
            "accuracy_progress": accuracy_progress,
            "topic_heatmap": dict(weak_counter),
            "weak_topics": [topic for topic, _ in weak_counter.most_common(5)],
            "recent_tests": list(reversed(recent_tests[-5:])),
            "performance_cards": performance_cards,
        }

    def comparison_cards(self, user_id: int) -> list[dict]:
        rows = self.db.fetchall(
            "SELECT subject, AVG(score) AS avg_score, AVG(accuracy) AS avg_accuracy FROM quiz_results WHERE user_id = ? GROUP BY subject",
            (user_id,),
        )
        return [
            {
                "subject": row["subject"] or "Mixed",
                "avg_score": round(row["avg_score"] or 0, 2),
                "avg_accuracy": round(row["avg_accuracy"] or 0, 2),
            }
            for row in rows
        ]

    def notification_summary(self, user_id: int) -> list[dict]:
        rows = self.db.fetchall(
            """
            SELECT title, body, category, created_at
            FROM notifications
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 5
            """,
            (user_id,),
        )
        return [dict(row) for row in rows]
