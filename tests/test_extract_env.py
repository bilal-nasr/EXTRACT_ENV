from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import extract_env


class ExportEnvTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base_path = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_exports_direct_children_and_nested_groups(self) -> None:
        root = self.base_path / "root-folder"
        backend = root / "project-group" / "service-api"
        frontend = root / "project-group" / "web-client"
        cms = root / "project-group" / "content-admin"
        backend.mkdir(parents=True)
        frontend.mkdir(parents=True)
        cms.mkdir(parents=True)

        (backend / ".env").write_text("DB_URL=postgres\n", encoding="utf-8")
        (frontend / ".env.local").write_text("API_URL=http://localhost\n", encoding="utf-8")
        (cms / ".env").write_text("CMS_ENV=dev\n", encoding="utf-8")

        output_base = self.base_path / "exports"
        summary = extract_env.export_env_files(root, output_base=output_base)

        self.assertEqual(summary.project_count, 3)
        self.assertEqual(summary.file_count, 3)
        self.assertEqual(summary.destination_root, output_base / "root-folder")
        self.assertEqual(
            (output_base / "root-folder" / "project-group" / "service-api.env").read_text(
                encoding="utf-8"
            ),
            "DB_URL=postgres\n",
        )
        self.assertEqual(
            (output_base / "root-folder" / "project-group" / "web-client.env.local").read_text(
                encoding="utf-8"
            ),
            "API_URL=http://localhost\n",
        )
        self.assertEqual(
            (output_base / "root-folder" / "project-group" / "content-admin.env").read_text(
                encoding="utf-8"
            ),
            "CMS_ENV=dev\n",
        )

    def test_exports_both_env_and_env_local_from_one_project(self) -> None:
        root = self.base_path / "source-root"
        project = root / "single-project"
        project.mkdir(parents=True)

        (project / ".env").write_text("A=1\n", encoding="utf-8")
        (project / ".env.local").write_text("B=2\n", encoding="utf-8")

        output_base = self.base_path / "out"
        summary = extract_env.export_env_files(root, output_base=output_base)

        self.assertEqual(summary.project_count, 1)
        self.assertEqual(summary.file_count, 2)
        self.assertTrue((output_base / "source-root" / "single-project.env").exists())
        self.assertTrue((output_base / "source-root" / "single-project.env.local").exists())

    def test_replaces_existing_export_folder(self) -> None:
        root = self.base_path / "source-root"
        project = root / "single-project"
        project.mkdir(parents=True)
        (project / ".env").write_text("A=1\n", encoding="utf-8")

        output_base = self.base_path / "out"
        existing_root = output_base / "source-root"
        existing_root.mkdir(parents=True)
        stale_file = existing_root / "stale.txt"
        stale_file.write_text("old\n", encoding="utf-8")

        extract_env.export_env_files(root, output_base=output_base)

        self.assertFalse(stale_file.exists())
        self.assertTrue((existing_root / "single-project.env").exists())

    def test_skips_ignored_directories(self) -> None:
        root = self.base_path / "source-root"
        ignored_project = root / "node_modules" / "ignored-project"
        real_project = root / "apps" / "active-project"
        ignored_project.mkdir(parents=True)
        real_project.mkdir(parents=True)

        (ignored_project / ".env").write_text("IGNORED=1\n", encoding="utf-8")
        (real_project / ".env").write_text("REAL=1\n", encoding="utf-8")

        output_base = self.base_path / "out"
        summary = extract_env.export_env_files(root, output_base=output_base)

        self.assertEqual(summary.project_count, 1)
        self.assertFalse((output_base / "source-root" / "node_modules").exists())
        self.assertTrue((output_base / "source-root" / "apps" / "active-project.env").exists())

    def test_invalid_root_path_raises_clean_error(self) -> None:
        missing_root = self.base_path / "missing"

        with self.assertRaisesRegex(ValueError, "Root path does not exist"):
            extract_env.export_env_files(missing_root, output_base=self.base_path / "out")

    def test_copy_failure_raises_hard_error(self) -> None:
        root = self.base_path / "source-root"
        project = root / "single-project"
        project.mkdir(parents=True)
        env_file = project / ".env"
        env_file.write_text("A=1\n", encoding="utf-8")

        with patch("extract_env.shutil.copy2", side_effect=OSError("permission denied")):
            with self.assertRaisesRegex(RuntimeError, "Failed to copy"):
                extract_env.export_env_files(root, output_base=self.base_path / "out")

    def test_main_uses_current_working_directory_by_default(self) -> None:
        root = self.base_path / "source-root"
        project = root / "single-project"
        project.mkdir(parents=True)
        (project / ".env.local").write_text("A=1\n", encoding="utf-8")
        working_dir = self.base_path / "workspace"
        working_dir.mkdir()

        stdout = io.StringIO()
        stderr = io.StringIO()

        original_cwd = Path.cwd()
        try:
            import os

            os.chdir(working_dir)
            with redirect_stdout(stdout), redirect_stderr(stderr):
                exit_code = extract_env.main([str(root)])
        finally:
            os.chdir(original_cwd)

        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn("Project folders matched: 1", stdout.getvalue())
        self.assertTrue((working_dir / "source-root" / "single-project.env.local").exists())

    def test_main_chooses_safe_dynamic_output_when_cwd_overlaps_source(self) -> None:
        root = self.base_path / "Work"
        project = root / "workspace-group" / "app-project"
        script_workspace = root / "workspace-group" / "tools" / "extract-env"
        project.mkdir(parents=True)
        script_workspace.mkdir(parents=True)
        (project / ".env").write_text("A=1\n", encoding="utf-8")

        stdout = io.StringIO()
        stderr = io.StringIO()

        original_cwd = Path.cwd()
        try:
            import os

            os.chdir(script_workspace)
            with redirect_stdout(stdout), redirect_stderr(stderr):
                exit_code = extract_env.main([str(root)])
        finally:
            os.chdir(original_cwd)

        fallback_export = self.base_path / "extract_env_exports" / "Work"
        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn(f"Destination root: {fallback_export}", stdout.getvalue())
        self.assertTrue((fallback_export / "workspace-group" / "app-project.env").exists())

    def test_rejects_output_location_that_overlaps_source_tree(self) -> None:
        root = self.base_path / "source-root"
        project = root / "single-project"
        project.mkdir(parents=True)
        (project / ".env").write_text("A=1\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "Destination root overlaps"):
            extract_env.export_env_files(root, output_base=self.base_path)

    def test_main_reports_errors_to_stderr(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = extract_env.main([str(self.base_path / "missing")])

        self.assertEqual(exit_code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("Error:", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
