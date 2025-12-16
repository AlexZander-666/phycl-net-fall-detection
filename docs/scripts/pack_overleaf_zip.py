#!/usr/bin/env python3
import os
import shutil
import json
import subprocess
import zipfile
import sys
from pathlib import Path

REPO_DIR = Path(os.environ.get("REPO_DIR", "/workspace/repo"))
ARTIFACTS_DIR = Path(os.environ.get("ARTIFACTS_DIR", "/workspace/artifacts"))
STAGE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/workspace/overleaf_staging")
OUT_ZIP = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/workspace/artifacts/overleaf_upload.zip")


def clean_stage(stage: Path):
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True, exist_ok=True)


def copy_tree(src: Path, dst: Path):
    if not src.exists():
        return
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.rglob("*"):
        rel = item.relative_to(src)
        if any(part in {".git", ".github", "node_modules", "venv", "__pycache__", "outputs"} for part in rel.parts):
            continue
        target = dst / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)


def git_commit(repo: Path) -> str:
    if (repo / ".git").exists():
        try:
            return subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
                stderr=subprocess.DEVNULL,
            ).decode().strip()
        except Exception:
            return "unknown"
    return "unknown"


def remove_large(stage: Path):
    for p in stage.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".pth", ".ckpt", ".pt", ".tar.gz", ".zip"}:
            p.unlink()


def zip_dir(stage: Path, out_zip: Path):
    if out_zip.exists():
        out_zip.unlink()
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(stage):
            # skip git/venv/node_modules/cache dirs
            dirs[:] = [d for d in dirs if d not in {".git", ".github", "venv", "node_modules", "__pycache__"}]
            for file in files:
                if file.endswith(".log"):
                    continue
                fp = Path(root) / file
                arc = fp.relative_to(stage)
                zf.write(fp, arc.as_posix())


def main():
    clean_stage(STAGE)

    paper_src = REPO_DIR / "paper"
    docs_src = REPO_DIR / "docs"
    if paper_src.exists():
        copy_tree(paper_src, STAGE)
    elif docs_src.exists():
        copy_tree(docs_src, STAGE)

    for sub in ("figures", "tables"):
        copy_tree(ARTIFACTS_DIR / sub, STAGE / sub)

    for fname in ("references.bib", "stat_results.json", "amsnetv2_report.md", "TRAINING_RESULTS_SUMMARY.md"):
        src = ARTIFACTS_DIR / fname
        if src.exists():
            shutil.copy2(src, STAGE / fname)

    if not (STAGE / "references.bib").exists() and (paper_src / "references.bib").exists():
        shutil.copy2(paper_src / "references.bib", STAGE / "references.bib")

    manifest = {
        "project": "AMSNetV2",
        "manuscript": "main.tex",
        "figures_dir": "figures",
        "tables_dir": "tables",
        "code_version": git_commit(REPO_DIR),
        "created_by": "Codex Agent",
    }
    with open(STAGE / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    remove_large(STAGE)
    zip_dir(STAGE, OUT_ZIP)
    size_mb = OUT_ZIP.stat().st_size / (1024 * 1024)
    print(f"Wrote {OUT_ZIP} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
