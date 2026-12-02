"""Load runbooks and past incidents into chunks with metadata, and validate them.

Every chunk keeps its source, title, section, version, status and access label.
Text is masked before it is indexed, and the checks are written to a report.
"""
import csv
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from app.features import normalize
from app.masking import mask_with_report

ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = ROOT / "knowledge"

# Only chunks with this status can be searched. Anything else is excluded by default.
SEARCHABLE = "active"


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    source_id: str
    source_type: str  # "runbook" or "incident"
    title: str
    section: str
    category: str
    version: str
    status: str
    access: str
    text: str
    site: str = ""
    related: str = ""  # for incidents: the runbook section that solved it

    @property
    def search_text(self) -> str:
        return f"{self.title} {self.section} {self.text}"


def _runbook_chunks(folder: Path, manifest: dict, chunk_size: int | None, overlap: int,
                    missing: list[str]) -> tuple[list[Chunk], int]:
    headers = MarkdownHeaderTextSplitter([("#", "title"), ("##", "section")])
    inner = (
        RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=overlap)
        if chunk_size else None
    )
    chunks, files = [], 0
    for path in sorted(folder.glob("*.md")):
        files += 1
        meta = manifest.get(path.name)
        if meta is None:
            missing.append(path.name)
            meta = {"version": "0", "status": "unreviewed", "access": "internal"}
        for part in headers.split_text(path.read_text(encoding="utf-8")):
            if "section" not in part.metadata:
                continue
            source_id = f"{path.stem}#{slugify(part.metadata['section'])}"
            pieces = inner.split_text(part.page_content) if inner else [part.page_content]
            for number, piece in enumerate(pieces):
                chunks.append(
                    Chunk(
                        chunk_id=f"{source_id}:{number}", source_id=source_id,
                        source_type="runbook", title=part.metadata["title"],
                        section=part.metadata["section"], category=path.stem.split("_")[0],
                        version=str(meta["version"]), status=meta["status"],
                        access=meta.get("access", "internal"), text=piece.strip(),
                    )
                )
    return chunks, files


def _incident_chunks(path: Path) -> list[Chunk]:
    if not path.exists():
        return []
    chunks = []
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            chunks.append(
                Chunk(
                    chunk_id=f"{row['incident_id']}:0", source_id=row["incident_id"],
                    source_type="incident", title="Past incident", section=row["text"],
                    category=row["category"], version="1", status="active", access="internal",
                    text=f"{row['text']}. Resolution: {row['resolution']}",
                    site=row["site"], related=row["runbook_source"],
                )
            )
    return chunks


def load_corpus(root: Path = KNOWLEDGE_DIR, chunk_size: int | None = None,
                overlap: int = 0) -> tuple[list[Chunk], dict]:
    """Return clean chunks and an ingestion-validation report."""
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    missing: list[str] = []
    runbooks, files = _runbook_chunks(root / "runbooks", manifest, chunk_size, overlap, missing)
    raw = runbooks + _incident_chunks(root / "incidents.csv")

    clean, seen, empty, duplicates, pii_chunks = [], set(), 0, 0, 0
    entities: dict[str, int] = {}
    for chunk in raw:
        if not chunk.text.strip():
            empty += 1
            continue
        key = normalize(chunk.text)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        masked, found = mask_with_report(chunk.text)
        if found:
            pii_chunks += 1
            for label, count in found.items():
                entities[label] = entities.get(label, 0) + count
            chunk = Chunk(**{**chunk.__dict__, "text": masked})
        clean.append(chunk)

    fingerprint = json.dumps(
        [(c.chunk_id, c.text, c.version, c.status) for c in clean], sort_keys=True
    )
    report = {
        "corpus_version": hashlib.sha256(fingerprint.encode()).hexdigest()[:12],
        "ingested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runbook_files": files,
        "chunks": len(clean),
        "chunk_size": chunk_size,
        "chunk_overlap": overlap if chunk_size else 0,
        "by_type": {t: sum(c.source_type == t for c in clean) for t in ("runbook", "incident")},
        "by_status": {s: sum(c.status == s for c in clean) for s in {c.status for c in clean}},
        "empty_chunks": empty,
        "duplicate_chunks": duplicates,
        "files_missing_metadata": missing,
        "chunks_with_pii": pii_chunks,
        "pii_entities_masked": entities,
    }
    return clean, report
