"""Update center for version checks and question bank patches."""

from __future__ import annotations

from PyQt6.QtWidgets import QFileDialog, QLabel, QMessageBox, QPushButton, QTextEdit, QVBoxLayout, QWidget

from app.services.admin_panel import AdminService
from app.services.update_service import UpdateService
from app.ui.components import CardFrame, SectionTitle


class UpdateWidget(QWidget):
    def __init__(self, user, update_service: UpdateService, admin_service: AdminService) -> None:
        super().__init__()
        self.user = user
        self.update_service = update_service
        self.admin_service = admin_service
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.addWidget(SectionTitle("Update Center", "Check releases, apply question-bank patches, and keep the app current"))
        card = CardFrame()
        layout = QVBoxLayout(card)
        check_btn = QPushButton("Check for Updates")
        check_btn.clicked.connect(self._check_updates)
        sample_btn = QPushButton("Create Sample Manifest")
        sample_btn.clicked.connect(self._create_manifest)
        patch_btn = QPushButton("Apply Question Patch CSV")
        patch_btn.clicked.connect(self._apply_patch)
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        layout.addWidget(check_btn)
        layout.addWidget(sample_btn)
        layout.addWidget(patch_btn)
        layout.addWidget(self.output)
        root.addWidget(card)

    def refresh(self) -> None:
        self.output.setText("Use 'Check for Updates' to refresh release information.")

    def _check_updates(self) -> None:
        result = self.update_service.check_for_updates()
        self.output.setText(
            "\n".join(
                [
                    f"Current Version: {result['current_version']}",
                    f"Latest Version: {result['latest_version']}",
                    f"Update Available: {result['update_available']}",
                    f"Notes: {result['notes']}",
                    f"Question Patch: {result['question_patch']}",
                ]
            )
        )

    def _create_manifest(self) -> None:
        path = self.update_service.write_sample_manifest()
        QMessageBox.information(self, "Manifest created", f"Saved to:\n{path}")

    def _apply_patch(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Apply Patch", "", "CSV Files (*.csv)")
        if not path:
            return
        inserted = self.update_service.apply_question_patch(path, created_by=self.user.id)
        self.admin_service.log_action(self.user.id, "question_import", {"count": inserted, "path": path})
        QMessageBox.information(self, "Patch applied", f"Imported {inserted} questions.")
