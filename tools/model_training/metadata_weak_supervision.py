#!/usr/bin/env python3
"""Build auditable silver labels and separate semantic targets from music metadata.

Input metadata is JSONL with track_id, title, artist, description, tags,
genre_tags, attribution, original_page. Feature checkpoint and human
annotation checkpoint use the Psychic pilot JSON schemas. This exporter does
not silently convert metadata into ground truth or alter either checkpoint.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

LABELS = {
    "deep_sub_dominant", "upper_bass_dominant",
    "transient_weighted", "broad_or_balanced",
}
# Only explicit bass-character language is allowed to create a bass silver label.
BASS_RULES = {
    "deep_sub_dominant": (
        r"\bdeep[ -]sub(?:-bass)?\b", r"\bsub[ -]bass\b",
        r"\binfra[ -]bass\b", r"\bsubsonic bass\b",
        r"\bdeep bass drone\b", r"\bvery low[- ]frequency bass\b",
    ),
    "upper_bass_dominant": (
        r"\bupper[ -]bass\b", r"\bupper bass register\b",
        r"\bmid[ -]bass(?: emphasis| dominant| heavy)?\b",
    ),
    "transient_weighted": (
        r"\bbass (?:transients?|attacks?) (?:are )?(?:prominent|dominant|strong)\b",
        r"\btransient[- ]heavy bass\b", r"\bpercussive bass (?:line|pattern|sound)\b",
        r"\bprominent kick and bass attacks\b",
    ),
    "broad_or_balanced": (
        r"\bbass (?:is )?(?:broad|balanced|even) across (?:the )?(?:spectrum|range)\b",
        r"\bbalanced low[- ]end\b", r"\bfull[- ]range balanced bass\b",
    ),
}
MOOD_TERMS = {
    "tense", "ominous", "suspenseful", "mysterious", "dramatic", "unsettling",
    "dark", "calm", "peaceful", "relaxed", "uplifting", "hopeful", "joyful",
    "sad", "melancholic", "aggressive", "energetic", "romantic", "playful",
    "dreamy", "nostalgic", " triumphant",
}
INSTRUMENT_TERMS = {
    "bass", "sub-bass", "bass guitar", "synth bass", "drums", "percussion",
    "kick", "snare", "piano", "guitar", "acoustic guitar", "electric guitar",
    "strings", "violin", "cello", "brass", "woodwinds", "synthesizer",
    "synth", "vocals", "voice", "choir", "organ", "saxophone", "flute",
    "metallic textures", "drones",
}
GENRE_ALIASES = {
    "electronic": "Electronic", "rock": "Rock", "hip-hop": "Hip-Hop",
    "hip hop": "Hip-Hop", "ambient": "Ambient", "soundtrack": "Soundtrack",
    "instrumental": "Instrumental", "classical": "Classical", "jazz": "Jazz",
    "blues": "Blues", "folk": "Folk", "pop": "Pop", "country": "Country",
    "acoustic": "Acoustic", "experimental": "Experimental", "dance": "Dance",
    "metal": "Metal", "reggae": "Reggae", "soul": "Soul", "funk": "Funk",
    "world": "World",
}
LICENSE_RE = re.compile(r"https?://creativecommons\.org/licenses/([^/]+)/([0-9.]+)/?", re.I)


def stable_split(group: str) -> str:
    value = int.from_bytes(hashlib.sha256(group.encode()).digest()[:8], "big") % 100
    return "train" if value < 70 else "validation" if value < 85 else "test"
CC0_RE = re.compile(r"https?://creativecommons\.org/publicdomain/zero/1\.0/?", re.I)


def approved_license(attribution: str, declared_license: str | None = None) -> str | None:
    # Archive-derived records carry the exact per-track licence from the
    # audited FMA catalogue. Accept only the two project-approved identifiers.
    if declared_license in {"CC0-1.0", "CC-BY-4.0"}:
        return declared_license
    if CC0_RE.search(attribution or ""):
        return "CC0-1.0"
    for license_id, version in LICENSE_RE.findall(attribution or ""):
        key = f"{license_id.lower()}-{version}"
        if key in {"cc0-1.0", "by-4.0"}:
            return "CC0-1.0" if key == "cc0-1.0" else "CC-BY-4.0"
    return None


def text_fields(row: dict) -> tuple[str, str, list[str], list[str]]:
    tags = row.get("tags") if isinstance(row.get("tags"), list) else []
    genres = row.get("genre_tags") if isinstance(row.get("genre_tags"), list) else []
    description = row.get("description") if isinstance(row.get("description"), str) else ""
    text = " ".join([description, *(str(x) for x in tags), *(str(x) for x in genres)]).lower()
    return text, description, [str(x).strip() for x in tags], [str(x).strip() for x in genres]


def infer_bass(text: str) -> tuple[str | None, float, list[str]]:
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    hits = []
    for label, patterns in BASS_RULES.items():
        matched = [pattern for pattern in patterns if re.search(pattern, text, re.I)]
        if matched:
            hits.append((label, matched))
    if len(hits) != 1:
        return None, 0.0, [f"ambiguous_explicit_rules:{len(hits)}"] if hits else []
    label, matched = hits[0]
    # Silver confidence is deliberately capped below a human annotation.
    confidence = min(0.70, 0.52 + 0.08 * (len(matched) - 1))
    return label, confidence, matched


def semantic_targets(tags: list[str], genres: list[str], description: str) -> dict:
    normalized = {x.lower().strip() for x in tags}
    genre_values = sorted({GENRE_ALIASES[x.lower().strip()] for x in genres
                           if x.lower().strip() in GENRE_ALIASES})
    mood_values = sorted({term for term in MOOD_TERMS
                          if term.strip() in normalized or re.search(
                              rf"\b{re.escape(term.strip())}\b", description.lower())})
    instrument_values = sorted({term for term in INSTRUMENT_TERMS
                                if term in normalized or re.search(
                                    rf"\b{re.escape(term)}\b", description.lower())})
    return {
        "genre": {"labels": genre_values, "source": "dataset_genre_tags",
                  "confidence": 0.65 if genre_values else 0.0},
        "mood": {"labels": mood_values, "source": "metadata_tags_and_description",
                 "confidence": 0.60 if mood_values else 0.0},
        "instrumentation": {"labels": instrument_values,
                            "source": "metadata_tags_and_description",
                            "confidence": 0.60 if instrument_values else 0.0},
    }


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build(metadata_path: Path, features_path: Path, annotations_path: Path,
          output: Path, report_path: Path) -> dict:
    feature_doc = read_json(features_path)
    annotation_doc = read_json(annotations_path)
    feature_rows = {str(r["track_id"]): r for r in feature_doc.get("records", [])}
    human_rows = {str(r["track_id"]): r for r in annotation_doc.get("annotations", [])}
    seen = set()
    output_rows = []
    rejected = Counter()
    bass_counts = Counter()
    semantic_counts = {k: Counter() for k in ("genre", "mood", "instrumentation")}

    for line_no, raw in enumerate(metadata_path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        track_id = str(row.get("track_id", "")).strip()
        if not track_id or track_id in seen:
            rejected["missing_or_duplicate_track_id"] += 1
            continue
        seen.add(track_id)
        feature = feature_rows.get(track_id)
        if not feature:
            rejected["no_matching_psychic_features"] += 1
            continue
        license_id = approved_license(str(row.get("attribution", "")), row.get("license"))
        if not license_id:
            rejected["license_not_allowlisted_or_missing"] += 1
            continue
        text, description, tags, genres = text_fields(row)
        bass_label, weak_confidence, evidence = infer_bass(text)
        human = human_rows.get(track_id)
        if human and human.get("bass_character") in {
            "indeterminate", *LABELS
        }:
            effective_label = human["bass_character"]
            label_tier = "gold"
            confidence = float(human.get("label_confidence", 0.0))
            label_source = "human_annotation"
        elif bass_label:
            effective_label = bass_label
            label_tier = "silver"
            confidence = weak_confidence
            label_source = "explicit_metadata_rule"
        else:
            effective_label = None
            label_tier = None
            confidence = 0.0
            label_source = None
        semantic = semantic_targets(tags, genres, description)
        for task, value in semantic.items():
            for label in value["labels"]:
                semantic_counts[task][label] += 1
        if effective_label:
            bass_counts[f"{label_tier}:{effective_label}"] += 1
        artist = str(row.get("artist", "")).strip()
        # Artist grouping is conservative to reduce artist leakage between splits.
        group_id = "artist:" + artist.casefold() if artist else "track:" + track_id
        metadata_bass_evidence = ({
            "label": bass_label, "confidence": weak_confidence,
            "source": "explicit_metadata_rule", "evidence": evidence,
        } if bass_label else None)
        output_rows.append({
            "record_id": "fma:" + track_id,
            "track_group_id": track_id,
            "split_group_id": group_id,
            "split": stable_split(group_id),
            "feature_schema_version": 1,
            "features": feature["features"],
            "heuristic": feature.get("heuristic"),
            "weak_sources": {"bass_character_metadata": metadata_bass_evidence},
            "targets": {
                "bass_character": ({
                    "label": effective_label, "tier": label_tier,
                    "confidence": confidence, "source": label_source,
                    "evidence": evidence if label_tier == "silver" else [],
                } if effective_label else None),
                **semantic,
            },
            "provenance": {
                "source": "atoof/fma-music-descriptions",
                "track_id": track_id,
                "artist": artist,
                "title": str(row.get("title", "")),
                "original_page": str(row.get("original_page", "")),
                "license": license_id,
                "attribution": str(row.get("attribution", "")),
                "audio_sha256": feature.get("audio_sha256"),
            },
        })

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as stream:
        for item in output_rows:
            stream.write(json.dumps(item, sort_keys=True, allow_nan=False) + "\n")
    report = {
        "schema_version": 1,
        "records_written": len(output_rows),
        "metadata_rows_seen": len(seen),
        "rejected": dict(sorted(rejected.items())),
        "bass_character": dict(sorted(bass_counts.items())),
        "semantic_targets": {k: dict(sorted(v.items())) for k, v in semantic_counts.items()},
        "split_counts": dict(sorted(Counter(r["split"] for r in output_rows).items())),
        "silver_labels_are_not_ground_truth": True,
        "human_annotations_preserved_as_gold": True,
        "training_status": "export_only; confidence-weighted and multi-task trainer required",
        "output": str(output),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata_jsonl", type=Path)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = build(args.metadata_jsonl, args.features, args.annotations,
                       args.output, args.report)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
