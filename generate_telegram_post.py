import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path


GITHUB_RELEASES_URL = "https://github.com/lim0n4ikz/flashcards/releases/latest"


def choose_version(manifest):
    latest_version = manifest.get("version")
    releases = manifest.get("releases")
    if not isinstance(latest_version, str) or not isinstance(releases, list):
        raise ValueError("version.json must contain version and releases")

    versions = [
        release["version"]
        for release in releases
        if isinstance(release, dict) and isinstance(release.get("version"), str)
    ]
    if latest_version not in versions:
        raise ValueError(f"Latest release {latest_version} was not found")

    menu_versions = list(reversed(versions))
    sys.stdout.write("Available versions:\n")
    for index, version in enumerate(menu_versions, start=1):
        suffix = " (latest)" if version == latest_version else ""
        sys.stdout.write(f"{index}. {version}{suffix}\n")

    selection = input("Choose a number or enter a version (Enter = latest): ").strip()
    if not selection:
        return latest_version
    if selection in versions:
        return selection
    if selection.isdecimal():
        index = int(selection) - 1
        if 0 <= index < len(menu_versions):
            return menu_versions[index]
    raise ValueError(f"Unknown version selection: {selection}")


def build_post(manifest, requested_version=None):
    if not isinstance(manifest, dict):
        raise ValueError("version.json must contain a JSON object")

    latest_version = manifest.get("version")
    releases = manifest.get("releases")
    if not isinstance(latest_version, str) or not isinstance(releases, list):
        raise ValueError("version.json must contain version and releases")

    version = requested_version or latest_version
    release = next(
        (
            item
            for item in releases
            if isinstance(item, dict) and item.get("version") == version
        ),
        None,
    )
    if release is None:
        raise ValueError(f"Release {version} was not found")

    changes = release.get("changes")
    if not isinstance(changes, list) or not all(
        isinstance(item, str) and item.strip() for item in changes
    ):
        changes = manifest.get("changes") if version == latest_version else []
    if not isinstance(changes, list) or not all(
        isinstance(item, str) and item.strip() for item in changes
    ):
        raise ValueError(f"Release {version} needs a non-empty changes list")

    telegram_post = release.get("telegram_post")
    if telegram_post is None:
        features = []
        fixes = list(changes)
    else:
        if not isinstance(telegram_post, dict):
            raise ValueError(f"Release {version} has invalid telegram_post")
        features = telegram_post.get("features")
        fixes = telegram_post.get("fixes")
        if not all(
            isinstance(items, list)
            and all(isinstance(item, str) and item.strip() for item in items)
            for items in (features, fixes)
        ):
            raise ValueError(
                f"Release {version} has invalid telegram_post categories"
            )
        if Counter(features + fixes) != Counter(changes):
            raise ValueError(
                f"telegram_post categories for {version} must include "
                "each change exactly once"
            )

    sections = []
    seen_items = set()
    for heading, items in (
        ("✨ **Новые функции и улучшения:**", features),
        ("⚙️ **Исправления и доработки:**", fixes),
    ):
        unique_items = [item for item in items if item not in seen_items]
        seen_items.update(unique_items)
        if unique_items:
            sections.append((heading, unique_items))

    lines = [f"📚 **FlashCards — версия {version}**"]
    for heading, items in sections:
        lines.extend(["", heading, ""])
        lines.extend(f"> - {item}" for item in items)
    lines.append("")
    download_url = (
        release.get("url")
        if isinstance(release.get("url"), str) and release["url"].strip()
        else manifest.get("url")
    )
    download_url = (
        download_url
        if isinstance(download_url, str) and download_url.strip()
        else GITHUB_RELEASES_URL
    )
    lines.extend(
        [
            "🔗 [Ссылка на приложение.](https://lim0n4ikz.github.io/flashcards/)",
            "",
            "#**FlashCards**",
        ]
    )
    return "\n".join(lines)


def build_github_release_info(version):
    return "\n".join(
        [
            f"Название апдейта: FlashCards v{version}",
            f"Тег: FlashCards-v{version}",
            "Описание приложения: That is a new version of my app for learning something.",
            f"Название файла: FlashCards-v-{version}.apk",
        ]
    )


def launch_gui(manifest, initial_version=None):
    from PySide6.QtGui import QKeySequence, QShortcut
    from PySide6.QtWidgets import (
        QApplication,
        QComboBox,
        QFrame,
        QHBoxLayout,
        QLabel,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QTabWidget,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )

    latest_version = manifest.get("version")
    releases = manifest.get("releases")
    if not isinstance(latest_version, str) or not isinstance(releases, list):
        raise ValueError("version.json must contain version and releases")

    versions = [
        release["version"]
        for release in reversed(releases)
        if isinstance(release, dict) and isinstance(release.get("version"), str)
    ]
    if latest_version not in versions:
        raise ValueError(f"Latest release {latest_version} was not found")
    if initial_version is not None and initial_version not in versions:
        raise ValueError(f"Release {initial_version} was not found")

    application = QApplication.instance() or QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle("FlashCards — генератор публикаций")
    window.setMinimumSize(680, 560)
    window.resize(820, 700)
    window.setStyleSheet(
        """
        QMainWindow, QWidget#container {
            background: #10161f;
            color: #e8edf5;
            font-size: 10pt;
        }
        QLabel#title {
            color: #f5f8fc;
            font-size: 23pt;
            font-weight: 700;
        }
        QLabel#subtitle, QLabel#hint, QLabel#counter {
            color: #9eacbd;
        }
        QLabel#eyebrow {
            color: #72dfa0;
            font-size: 9pt;
            font-weight: 700;
        }
        QFrame#card {
            background: #18212d;
            border: 1px solid #293647;
            border-radius: 12px;
        }
        QComboBox, QTextEdit {
            background: #0e141d;
            color: #e8edf5;
            border: 1px solid #344255;
            border-radius: 8px;
            padding: 9px;
            selection-background-color: #267c52;
        }
        QComboBox:focus, QTextEdit:focus {
            border: 1px solid #55d68a;
        }
        QComboBox QAbstractItemView {
            background: #18212d;
            color: #e8edf5;
            selection-background-color: #267c52;
            border: 1px solid #344255;
        }
        QTabWidget::pane {
            border: 1px solid #344255;
            border-radius: 8px;
            top: -1px;
        }
        QTabBar::tab {
            background: #0e141d;
            color: #9eacbd;
            border: 1px solid #344255;
            padding: 8px 18px;
        }
        QTabBar::tab:selected {
            background: #18212d;
            color: #72dfa0;
        }
        QPushButton#copyButton {
            background: #45d483;
            color: #07140c;
            border: none;
            border-radius: 9px;
            padding: 12px 18px;
            font-size: 11pt;
            font-weight: 700;
        }
        QPushButton#copyButton:hover {
            background: #63e499;
        }
        QPushButton#copyButton:pressed {
            background: #34b96c;
        }
        QPushButton#copyButton:disabled {
            background: #35433d;
            color: #87948b;
        }
        QLabel#status {
            color: #72dfa0;
            font-weight: 600;
        }
        """
    )

    container = QWidget()
    container.setObjectName("container")
    layout = QVBoxLayout(container)
    layout.setContentsMargins(26, 24, 26, 24)
    layout.setSpacing(16)

    heading = QVBoxLayout()
    heading.setSpacing(5)
    eyebrow = QLabel("FLASHCARDS  ·  RELEASES")
    eyebrow.setObjectName("eyebrow")
    title = QLabel("Материалы релиза")
    title.setObjectName("title")
    subtitle = QLabel(
        "Выберите версию и вкладку, проверьте текст и скопируйте его."
    )
    subtitle.setObjectName("subtitle")
    heading.addWidget(eyebrow)
    heading.addWidget(title)
    heading.addWidget(subtitle)
    layout.addLayout(heading)

    version_card = QFrame()
    version_card.setObjectName("card")
    version_layout = QVBoxLayout(version_card)
    version_layout.setContentsMargins(18, 14, 18, 14)
    version_layout.setSpacing(8)
    version_row = QHBoxLayout()
    version_label = QLabel("ВЕРСИЯ РЕЛИЗА")
    version_label.setObjectName("eyebrow")
    version_row.addWidget(version_label)
    version_row.addStretch()
    latest_badge = QLabel("ПОСЛЕДНЯЯ")
    latest_badge.setObjectName("eyebrow")
    version_row.addWidget(latest_badge)
    version_layout.addLayout(version_row)

    version_picker = QComboBox()
    version_picker.addItems(versions)
    selected_version = initial_version if initial_version in versions else latest_version
    version_picker.setCurrentText(selected_version)
    version_picker.setMinimumHeight(42)
    version_layout.addWidget(version_picker)
    layout.addWidget(version_card)

    preview_card = QFrame()
    preview_card.setObjectName("card")
    preview_layout = QVBoxLayout(preview_card)
    preview_layout.setContentsMargins(18, 16, 18, 16)
    preview_layout.setSpacing(10)
    preview_header = QHBoxLayout()
    preview_label = QLabel("ПРЕДПРОСМОТР")
    preview_label.setObjectName("eyebrow")
    counter_label = QLabel()
    counter_label.setObjectName("counter")
    preview_header.addWidget(preview_label)
    preview_header.addStretch()
    preview_header.addWidget(counter_label)
    preview_layout.addLayout(preview_header)

    preview_tabs = QTabWidget()
    telegram_preview = QTextEdit()
    telegram_preview.setPlaceholderText("Текст поста для Telegram")
    github_preview = QTextEdit()
    github_preview.setPlaceholderText("Данные для публикации на GitHub")
    preview_tabs.addTab(telegram_preview, "Telegram")
    preview_tabs.addTab(github_preview, "GitHub")
    preview_layout.addWidget(preview_tabs, 1)
    layout.addWidget(preview_card, 1)

    footer = QHBoxLayout()
    status_label = QLabel()
    status_label.setObjectName("status")
    footer.addWidget(status_label, 1)
    copy_button = QPushButton("📋  Копировать пост Telegram")
    copy_button.setObjectName("copyButton")
    footer.addWidget(copy_button)
    layout.addLayout(footer)

    def active_preview():
        return (
            github_preview
            if preview_tabs.currentWidget() is github_preview
            else telegram_preview
        )

    def update_tab_controls(_index=None):
        preview = active_preview()
        counter_label.setText(f"{len(preview.toPlainText())} символов")
        copy_button.setText(
            "📋  Копировать данные GitHub"
            if preview is github_preview
            else "📋  Копировать пост Telegram"
        )

    def update_preview(version):
        try:
            telegram_preview.setPlainText(build_post(manifest, version))
            github_preview.setPlainText(build_github_release_info(version))
            copy_button.setEnabled(True)
            update_tab_controls()
            latest_badge.setVisible(version == latest_version)
            status_label.setText("Можно скопировать или отредактировать выбранный текст.")
        except ValueError as error:
            telegram_preview.clear()
            github_preview.clear()
            counter_label.clear()
            copy_button.setEnabled(False)
            status_label.clear()
            QMessageBox.critical(window, "Не удалось создать пост", str(error))

    def copy_post():
        try:
            application.clipboard().setText(active_preview().toPlainText())
            status_label.setText("✓  Содержимое вкладки скопировано в буфер обмена.")
        except RuntimeError as error:
            QMessageBox.critical(window, "Не удалось скопировать текст", str(error))

    version_picker.currentTextChanged.connect(update_preview)
    preview_tabs.currentChanged.connect(update_tab_controls)
    telegram_preview.textChanged.connect(update_tab_controls)
    github_preview.textChanged.connect(update_tab_controls)
    copy_button.clicked.connect(copy_post)
    copy_shortcut = QShortcut(QKeySequence("Ctrl+Shift+C"), window)
    copy_shortcut.activated.connect(copy_post)
    update_preview(selected_version)
    window.setCentralWidget(container)
    window.show()
    return application.exec()


def main():
    parser = argparse.ArgumentParser(
        description="Choose a release and copy its Telegram post."
    )
    parser.add_argument(
        "--no-clipboard",
        action="store_true",
        help="Print the post without copying it to the clipboard.",
    )
    parser.add_argument(
        "--version",
        help="Generate this release's post in command-line mode.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Open the post generator window.",
    )
    args = parser.parse_args()

    manifest_path = Path(__file__).with_name("version.json")
    try:
        with manifest_path.open(encoding="utf-8") as manifest_file:
            manifest = json.load(manifest_file)
        if args.gui or (args.version is None and not args.no_clipboard):
            return launch_gui(manifest, args.version)

        version = args.version
        if version is None:
            version = choose_version(manifest)
        post = build_post(manifest, version)
        if not args.no_clipboard:
            if sys.platform != "win32":
                raise OSError("Clipboard copying is supported only on Windows")
            subprocess.run(
                ["clip"],
                input=post,
                text=True,
                encoding="utf-8",
                check=True,
            )
    except (
        OSError,
        subprocess.SubprocessError,
        json.JSONDecodeError,
        ImportError,
        ValueError,
    ) as error:
        sys.stderr.buffer.write(
            f"Не удалось подготовить пост: {error}\n".encode("utf-8")
        )
        return 1

    sys.stdout.buffer.write((post + "\n").encode("utf-8"))
    if not args.no_clipboard:
        sys.stderr.write("Copied post to clipboard.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
