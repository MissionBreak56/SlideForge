import json
import tempfile
from pathlib import Path
import main
import generation
import storage

with tempfile.TemporaryDirectory() as temp_dir:
    root = Path(temp_dir)
    storage.PROJECTS_DIR = root
    plan = {
        "title": "Projeto de teste",
        "theme": "Midnight",
        "depth": "Detalhado",
        "slides": [{
            "title": "Slide 1",
            "section": "Introdução",
            "bullets": ["Texto de exemplo"],
            "notes": "Notas",
            "layout": "standard",
        }],
    }
    target = root / "project.json"
    saved = main.save_project(plan, target)
    assert saved == target and target.exists()
    assert not target.with_name(target.name + ".tmp").exists()
    loaded = main.load_project(target)
    assert loaded["slides"][0]["title"] == "Slide 1"

    draft = root / "draft.json"
    main.save_project(plan, draft)
    editable = dict(plan)
    editable["_draft_path"] = str(draft)
    saved_final = main.save_edited_project(editable)
    assert saved_final.exists() and saved_final != draft
    assert not draft.exists()
    assert "_draft_path" not in editable

    corrupt = root / "corrupt.json"
    corrupt.write_text(json.dumps({"slides": [None]}), encoding="utf-8")
    try:
        main.load_project(corrupt)
    except ValueError as exc:
        assert "slide 1" in str(exc).lower()
    else:
        raise AssertionError("Projeto com slide corrompido foi aceito.")

print("PROJECT_ATOMIC_IO_AND_VALIDATION_OK")
