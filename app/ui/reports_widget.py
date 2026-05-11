"""Reports, certificates, activity audit, and backup recovery UI."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app import log_major_error, log_minor_error, show_critical_error
from app.services.backup_security import BackupService
from app.services.report_service import ReportService
from app.ui.components import CardFrame, LoadingStrip, SectionTitle, StatCard, show_toast


class ReportsWidget(QWidget):
    def __init__(self, user, report_service: ReportService, backup_service: BackupService) -> None:
        super().__init__()
        self.user = user
        self.report_service = report_service
        self.backup_service = backup_service
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.addWidget(SectionTitle("Reports & Recovery", "Generate audit-ready reports, certificates, restore points, and administrator timelines"))
        self.loading_strip = LoadingStrip("Preparing report intelligence...")
        root.addWidget(self.loading_strip)

        summary_row = QHBoxLayout()
        self.approvals_card = StatCard("Approvals", "0", accent="#22C55E")
        self.rejections_card = StatCard("Rejections", "0", accent="#F59E0B")
        self.deletions_card = StatCard("Deletions", "0", accent="#EF4444")
        self.faculty_uploads_card = StatCard("Faculty Uploads", "0", accent="#8B5CF6")
        self.student_submissions_card = StatCard("Student Submissions", "0", accent="#2F6BFF")
        for card in [
            self.approvals_card,
            self.rejections_card,
            self.deletions_card,
            self.faculty_uploads_card,
            self.student_submissions_card,
        ]:
            summary_row.addWidget(card)
        root.addLayout(summary_row)

        activity_card = CardFrame()
        activity_layout = QVBoxLayout(activity_card)
        activity_header = QHBoxLayout()
        self.activity_filter = QComboBox()
        self.activity_filter.addItem("All Activity", None)
        self.activity_filter.addItem("Approvals", "approvals")
        self.activity_filter.addItem("Rejections", "rejections")
        self.activity_filter.addItem("Deletions", "deletions")
        self.activity_filter.addItem("Faculty Uploads", "faculty_uploads")
        self.activity_filter.addItem("Student Submissions", "student_submissions")
        self.activity_filter.currentIndexChanged.connect(self.refresh)
        refresh_activity_btn = QPushButton("Refresh Timeline")
        refresh_activity_btn.clicked.connect(self.refresh)
        activity_header.addWidget(QLabel("Administrative Audit Timeline"))
        activity_header.addStretch(1)
        activity_header.addWidget(self.activity_filter)
        activity_header.addWidget(refresh_activity_btn)
        activity_layout.addLayout(activity_header)

        self.activity_table = QTableWidget(0, 5)
        self.activity_table.setHorizontalHeaderLabels(["Timestamp", "Actor", "Role", "Action", "Details"])
        self.activity_table.verticalHeader().setVisible(False)
        self.activity_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.activity_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.activity_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.activity_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.activity_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        activity_layout.addWidget(self.activity_table)
        root.addWidget(activity_card)

        recovery_card = CardFrame()
        recovery_layout = QVBoxLayout(recovery_card)
        recovery_header = QHBoxLayout()
        recovery_header.addWidget(QLabel("Backup & Recovery Manager"))
        recovery_header.addStretch(1)
        create_backup_btn = QPushButton("Create Restore Point")
        create_backup_btn.clicked.connect(self._create_backup)
        restore_backup_btn = QPushButton("Restore Selected Point")
        restore_backup_btn.clicked.connect(self._restore_selected_backup)
        refresh_backups_btn = QPushButton("Refresh Recovery List")
        refresh_backups_btn.clicked.connect(self._refresh_backups)
        recovery_header.addWidget(create_backup_btn)
        recovery_header.addWidget(restore_backup_btn)
        recovery_header.addWidget(refresh_backups_btn)
        recovery_layout.addLayout(recovery_header)
        self.backup_list = QListWidget()
        recovery_layout.addWidget(self.backup_list)
        root.addWidget(recovery_card)

        actions = QHBoxLayout()
        report_btn = QPushButton("Generate Performance Report")
        report_btn.clicked.connect(self._generate_report)
        actions.addWidget(report_btn)
        root.addLayout(actions)

        certificate_card = CardFrame()
        form = QFormLayout(certificate_card)
        self.certificate_title = QLineEdit("Top Performer")
        self.certificate_reason = QLineEdit("Outstanding performance in Mining Exam Prep")
        cert_btn = QPushButton("Generate Certificate")
        cert_btn.clicked.connect(self._generate_certificate)
        form.addRow("Certificate Title", self.certificate_title)
        form.addRow("Reason", self.certificate_reason)
        form.addRow("", cert_btn)
        root.addWidget(certificate_card)

        self.output_list = QListWidget()
        root.addWidget(QLabel("Recent Certificate Exports"))
        root.addWidget(self.output_list)

    def refresh(self) -> None:
        self.loading_strip.set_loading(True, "Preparing report intelligence...")
        try:
            summary = self.report_service.activity_summary()
            self.approvals_card.set_value(str(summary["approvals"]))
            self.rejections_card.set_value(str(summary["rejections"]))
            self.deletions_card.set_value(str(summary["deletions"]))
            self.faculty_uploads_card.set_value(str(summary["faculty_uploads"]))
            self.student_submissions_card.set_value(str(summary["student_submissions"]))

            entries = self.report_service.activity_entries(limit=120, category=self.activity_filter.currentData())
            self.activity_table.setRowCount(len(entries))
            for row_index, entry in enumerate(entries):
                values = [
                    entry["created_at"],
                    f"{entry['actor_name']} ({entry['actor_user_id']})",
                    entry["actor_role"].title(),
                    entry["action"].replace("_", " ").title(),
                    entry["summary"],
                ]
                for column_index, value in enumerate(values):
                    self.activity_table.setItem(row_index, column_index, QTableWidgetItem(value))

            self.output_list.clear()
            for certificate in self.report_service.recent_certificates():
                self.output_list.addItem(QListWidgetItem(f"{certificate['created_at']} | {certificate['title']} | {certificate['file_path']}"))
            self._refresh_backups()
        except Exception as exc:
            self.loading_strip.set_loading(False)
            log_major_error(__name__, "refresh", "Unable to refresh reports view.", exc, "REPORTS-REFRESH")
            show_critical_error(self, f"Unable to refresh the reports section.\n\n{exc}", error_code="REPORTS-REFRESH", retry_callback=self.refresh)
            return
        self.loading_strip.set_loading(False)

    def _refresh_backups(self) -> None:
        self.backup_list.clear()
        for backup_path in self.backup_service.list_backups(limit=30):
            self.backup_list.addItem(QListWidgetItem(str(backup_path)))

    def _generate_report(self) -> None:
        try:
            path = self.report_service.generate_user_report(self.user.id)
        except Exception as exc:
            log_major_error(__name__, "_generate_report", "Unable to generate user report.", exc, "REPORT-PDF")
            show_critical_error(self, f"Unable to generate the PDF report.\n\n{exc}", error_code="REPORT-PDF", retry_callback=self._generate_report)
            return
        show_toast(self, "Report generated", "success")
        QMessageBox.information(self, "Report generated", f"Saved to:\n{path}")

    def _generate_certificate(self) -> None:
        try:
            path = self.report_service.generate_certificate(
                self.user.id,
                self.certificate_title.text(),
                self.certificate_reason.text(),
            )
        except Exception as exc:
            log_major_error(__name__, "_generate_certificate", "Unable to generate certificate.", exc, "REPORT-CERT")
            show_critical_error(self, f"Unable to generate the certificate.\n\n{exc}", error_code="REPORT-CERT", retry_callback=self._generate_certificate)
            return
        show_toast(self, "Certificate generated", "success")
        QMessageBox.information(self, "Certificate generated", f"Saved to:\n{path}")
        self.refresh()

    def _create_backup(self) -> None:
        try:
            path = self.backup_service.create_backup("manual")
        except Exception as exc:
            log_major_error(__name__, "_create_backup", "Unable to create backup.", exc, "BACKUP-CREATE")
            show_critical_error(self, f"Unable to create a database backup.\n\n{exc}", error_code="BACKUP-CREATE", retry_callback=self._create_backup)
            return
        self._refresh_backups()
        show_toast(self, "Backup created", "success")
        QMessageBox.information(self, "Backup created", f"Backup saved to:\n{path}")

    def _restore_selected_backup(self) -> None:
        current = self.backup_list.currentItem()
        if not current:
            log_minor_error(__name__, "_restore_selected_backup", "No backup selected for restore.")
            show_toast(self, "Select a backup first", "warning")
            return
        backup_path = Path(current.text())
        if QMessageBox.question(
            self,
            "Restore Backup",
            "Restore the selected backup?\n\nThe current database will be replaced after a restore point is created.",
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            restore_point = self.backup_service.restore_backup(backup_path, create_restore_point=True)
        except Exception as exc:
            log_major_error(__name__, "_restore_selected_backup", "Backup restore failed.", exc, "BACKUP-RESTORE")
            show_critical_error(self, f"Unable to restore the selected backup.\n\n{exc}", error_code="BACKUP-RESTORE", retry_callback=self._restore_selected_backup)
            return
        show_toast(self, "Backup restored", "success")
        message = f"Database restored from:\n{backup_path}"
        if restore_point is not None:
            message += f"\n\nA restore point was created at:\n{restore_point}"
        QMessageBox.information(self, "Backup restored", message)
        self._refresh_backups()
