"""Update center for version checks and question bank patches."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QStyle,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.services.admin_panel import AdminService
from app.services.update_service import UpdateService
from app.ui.assets import ensure_default_assets, optional_icon, replace_asset, reset_generated_assets
from app.ui.components import CardFrame, SectionTitle, show_toast


class UpdateWidget(QWidget):
    def __init__(self, user, update_service: UpdateService, admin_service: AdminService) -> None:
        super().__init__()
        self.user = user
        self.update_service = update_service
        self.admin_service = admin_service
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.addWidget(SectionTitle("Update Center", "Manage release notes, question-bank patches, and generated Flux assets"))
        card = CardFrame()
        layout = QVBoxLayout(card)
        action_row = QHBoxLayout()
        check_btn = QPushButton("Refresh Release Notes")
        check_btn.setIcon(optional_icon("refresh.png", fallback=QStyle.StandardPixmap.SP_BrowserReload, widget=self))
        check_btn.clicked.connect(self._check_updates)
        sample_btn = QPushButton("Create Manifest Template")
        sample_btn.setIcon(optional_icon("save.png", fallback=QStyle.StandardPixmap.SP_DialogSaveButton, widget=self))
        sample_btn.clicked.connect(self._create_manifest)
        patch_btn = QPushButton("Apply Question Patch CSV")
        patch_btn.setIcon(optional_icon("import.png", fallback=QStyle.StandardPixmap.SP_DialogOpenButton, widget=self))
        patch_btn.clicked.connect(self._apply_patch)
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        action_row.addWidget(check_btn)
        action_row.addWidget(sample_btn)
        action_row.addWidget(patch_btn)
        layout.addLayout(action_row)
        layout.addWidget(self.output)
        root.addWidget(card)

        assets_card = CardFrame()
        asset_form = QFormLayout(assets_card)
        self.asset_category = QComboBox()
        self.asset_category.addItems(["wallpapers", "photos", "icons", "default"])
        self.asset_target = QComboBox()
        self.asset_targets = {
            "wallpapers": ["dashboard_bg.jpg", "login_bg.jpg", "leaderboard_bg.jpg", "analytics_bg.jpg", "quiz_bg.jpg", "admin_bg.jpg"],
            "photos": [
                "default_avatar.png",
                "student_avatar.png",
                "faculty_avatar.png",
                "admin_avatar.png",
                "mine_ventilation.png",
                "drilling_machine.png",
                "mining_machinery.png",
                "geology_illustration.png",
            ],
            "icons": [
                "dashboard.png",
                "quiz.png",
                "analytics.png",
                "leaderboard.png",
                "admin.png",
                "settings.png",
                "login.png",
                "logout.png",
                "refresh.png",
                "import.png",
                "export.png",
                "reports.png",
                "certificates.png",
                "notifications.png",
                "bookmarks.png",
                "timer.png",
                "achievements.png",
                "users.png",
                "app.png",
            ],
            "default": ["placeholder.png", "fallback_icon.png"],
        }
        self.asset_category.currentTextChanged.connect(self._refresh_asset_targets)
        replace_btn = QPushButton("Replace Selected Asset")
        replace_btn.setIcon(optional_icon("import.png", fallback=QStyle.StandardPixmap.SP_DialogOpenButton, widget=self))
        replace_btn.clicked.connect(self._replace_asset)
        reset_btn = QPushButton("Reset Generated Defaults")
        reset_btn.setIcon(optional_icon("refresh.png", fallback=QStyle.StandardPixmap.SP_BrowserReload, widget=self))
        reset_btn.clicked.connect(self._reset_assets)
        asset_form.addRow("", QLabel("Asset Gallery Controls"))
        asset_form.addRow("Asset Type", self.asset_category)
        asset_form.addRow("Asset Name", self.asset_target)
        asset_form.addRow("", replace_btn)
        asset_form.addRow("", reset_btn)
        root.addWidget(assets_card)
        self._refresh_asset_targets()

    def refresh(self) -> None:
        ensure_default_assets()
        self.output.setText("Refresh release notes to view version status, patch notes, and available question-bank updates.")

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

    def _refresh_asset_targets(self) -> None:
        self.asset_target.clear()
        self.asset_target.addItems(self.asset_targets.get(self.asset_category.currentText(), []))

    def _replace_asset(self) -> None:
        filters = {
            "wallpapers": "Images (*.jpg *.jpeg *.png)",
            "photos": "Images (*.png *.jpg *.jpeg)",
            "icons": "Images and SVG (*.png *.svg *.jpg *.jpeg)",
            "default": "Images (*.png *.jpg *.jpeg *.svg)",
        }
        category = self.asset_category.currentText()
        source, _ = QFileDialog.getOpenFileName(self, "Replace Asset", "", filters.get(category, "All Files (*)"))
        if not source:
            return
        try:
            target = replace_asset(category, source, self.asset_target.currentText())
            ensure_default_assets()
        except Exception as exc:
            QMessageBox.warning(self, "Asset update failed", str(exc))
            return
        self.admin_service.log_action(self.user.id, "asset_replaced", {"category": category, "target": str(target)})
        show_toast(self, "Asset replaced", "success")
        QMessageBox.information(self, "Asset replaced", f"Updated:\n{target}")

    def _reset_assets(self) -> None:
        if QMessageBox.question(self, "Reset Assets", "Regenerate the default wallpapers, icons, and photos?") != QMessageBox.StandardButton.Yes:
            return
        count = reset_generated_assets()
        self.admin_service.log_action(self.user.id, "assets_reset", {"count": count})
        show_toast(self, "Default assets regenerated", "success")
        QMessageBox.information(self, "Assets regenerated", f"Regenerated default asset set.\nPrevious generated files replaced: {count}")
