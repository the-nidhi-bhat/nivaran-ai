from scripts import package_backend


def test_prune_keeps_environment_template_and_removes_secrets(tmp_path):
    template = tmp_path / ".env.example"
    secret_file = tmp_path / ".env.local"
    database = tmp_path / "runtime.sqlite3"
    template.write_text("NIVARAN_AUTH_BOOTSTRAP_TOKEN=\n", encoding="utf-8")
    secret_file.write_text("LANGFUSE_SECRET_KEY=private\n", encoding="utf-8")
    database.write_bytes(b"synthetic runtime data")

    package_backend.prune(tmp_path)

    assert template.is_file()
    assert not secret_file.exists()
    assert not database.exists()


def test_main_refuses_to_overwrite_an_existing_package(tmp_path, monkeypatch):
    destination = tmp_path / "existing-package"
    destination.mkdir()
    sentinel = destination / "keep.txt"
    sentinel.write_text("preserve", encoding="utf-8")
    monkeypatch.setattr(package_backend, "DEFAULT_DEST", destination)

    try:
        package_backend.main([])
    except SystemExit as exc:
        assert "Refusing to overwrite existing package" in str(exc)
    else:
        raise AssertionError("existing package destination was accepted")

    assert sentinel.read_text(encoding="utf-8") == "preserve"


def test_documentation_copy_excludes_evaluator_artifacts(tmp_path):
    source = tmp_path / "source-docs"
    destination = tmp_path / "package" / "docs"
    source.mkdir()
    (source / "API_CONTRACT.md").write_text("public API", encoding="utf-8")
    (source / "INDEPENDENT_EVALUATION_MANIFEST.md").write_text(
        "evaluator-only", encoding="utf-8"
    )
    (source / "FINAL_AI_QWEN_DEVELOPMENT.json").write_text(
        '{"benchmark": "internal"}', encoding="utf-8"
    )

    package_backend.copy_documentation(source, destination)

    assert (destination / "API_CONTRACT.md").read_text(encoding="utf-8") == "public API"
    assert not (destination / "INDEPENDENT_EVALUATION_MANIFEST.md").exists()
    assert not (destination / "FINAL_AI_QWEN_DEVELOPMENT.json").exists()
