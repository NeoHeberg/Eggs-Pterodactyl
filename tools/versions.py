#!/usr/bin/env python3
"""Numéros de version des eggs, tenus dans versions.json.

  python3 tools/versions.py --check               empreintes, numéros et fichiers suivis
  python3 tools/versions.py --check --base <ref>  exige aussi un numéro plus haut que dans <ref> pour tout egg changé
  python3 tools/versions.py --bump <egg> <x.y.z>  note le nouveau numéro et les nouvelles empreintes

Un egg comprend son JSON et les fichiers de docker/ qu'il utilise. Pour un nouvel
egg, ajouter son entrée dans versions.json (empreintes à "") puis lancer --bump.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "versions.json"
VERSION = re.compile(r"(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})")
KEY = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
TARGETS = ("neodactyl", "pterodactyl")


def digest(path):
    """Empreinte du fichier, avec les fins de ligne du dépôt (LF)."""
    file = ROOT / path
    return hashlib.sha256(file.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if file.is_file() else None


def parts(version):
    match = VERSION.fullmatch(str(version))
    return tuple(int(n) for n in match.groups()) if match else None


def base_eggs(ref):
    """Eggs de la référence Git ; vide si versions.json n'y existait pas encore."""
    if subprocess.run(["git", "cat-file", "-e", f"{ref}^{{commit}}"], cwd=ROOT, capture_output=True).returncode != 0:
        sys.exit(f"Référence Git introuvable : {ref}")
    shown = subprocess.run(["git", "show", f"{ref}:versions.json"], cwd=ROOT, capture_output=True, text=True)
    return json.loads(shown.stdout)["eggs"] if shown.returncode == 0 else {}


def check(eggs, base):
    errors = []
    tracked = set()
    for key, egg in eggs.items():
        files = egg.get("files") or {}
        tracked |= set(files)
        if not KEY.fullmatch(key) or not egg.get("name") or egg.get("target") not in TARGETS or not files:
            errors.append(f"{key} : identifiant, name, target ou files invalide")
        version = parts(egg.get("version"))
        if version is None:
            errors.append(f"{key} : version {egg.get('version')!r}, attendu x.y.z")
            continue
        for path, known in files.items():
            now = digest(path)
            if now is None:
                errors.append(f"{key} : {path} n'existe pas")
            elif now != known:
                errors.append(f"{key} : {path} a changé, lancer --bump {key} <nouvelle version>")
        old = base.get(key)
        if old is None:
            continue
        before = parts(old["version"])
        if version < before:
            errors.append(f"{key} : la version baisse ({old['version']} vers {egg['version']})")
        elif version == before and files != old["files"]:
            errors.append(f"{key} : contenu changé sans nouveau numéro ({egg['version']})")
    for folder in ("eggs", "docker"):
        for file in sorted((ROOT / folder).rglob("*")):
            path = file.relative_to(ROOT).as_posix()
            if file.is_file() and "__pycache__" not in path and not file.name.startswith(".") and path not in tracked:
                errors.append(f"{path} : dans aucun egg de versions.json")
    return errors


def main():
    parser = argparse.ArgumentParser(description="Versions des eggs")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--bump", nargs=2, metavar=("EGG", "VERSION"))
    parser.add_argument("--base", help="référence Git à comparer, avec --check")
    args = parser.parse_args()
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    eggs = index["eggs"]

    if args.check:
        errors = check(eggs, base_eggs(args.base) if args.base else {})
        for error in errors:
            print(f"ERREUR {error}", file=sys.stderr)
        if not errors:
            print(f"{len(eggs)} eggs à jour dans versions.json")
        return 1 if errors else 0

    key, version = args.bump
    if key not in eggs:
        sys.exit(f"Egg inconnu : {key}. Connus : {', '.join(eggs)}")
    if parts(version) is None:
        sys.exit("Version attendue : x.y.z")
    egg = eggs[key]
    fresh = not any(egg["files"].values())
    if not fresh and parts(version) <= parts(egg["version"]):
        sys.exit(f"La version doit dépasser {egg['version']}")
    missing = [path for path in egg["files"] if digest(path) is None]
    if missing:
        sys.exit(f"Fichiers absents : {', '.join(missing)}")
    egg["version"] = version
    egg["files"] = {path: digest(path) for path in egg["files"]}
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{key} : version {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
