"""Проверить файлы и опубликовать выпуск только для стабильного тега."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
VERSION = r"v(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
TITLE = "PoB2 Data"
FALLBACK = "Скачайте pob2-data-catalog.tar.gz и утилиту для своей системы. Для проверки файлов используйте приложенные суммы SHA-256."


def require(ok, message):
    if not ok:
        raise ValueError(message)


def notes(tag, path=ROOT / "CHANGELOG.md"):
    require(re.fullmatch(VERSION, tag), "Нужен тег vX.Y.Z")
    if not path.is_file():
        return FALLBACK
    text = path.read_text(encoding="utf-8-sig")
    number = re.escape(tag[1:])
    for section in re.split(r"^##[ \t]+", text, flags=re.MULTILINE)[1:]:
        title, _, body = section.partition("\n")
        if re.fullmatch(rf"(?:\[v?{number}\]|v?{number})(?:\s+[-—]\s+\d{{4}}-\d\d-\d\d)?", title.strip()):
            return body.strip() or FALLBACK
    return FALLBACK


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(folder):
    expected = {}
    for filename, checksum in FILES.items():
        path = folder / filename
        sidecar = folder / checksum
        require(path.is_file() and path.stat().st_size and not path.is_symlink(), f"Нет файла {filename}")
        require(sidecar.is_file() and not sidecar.is_symlink(), f"Нет суммы для {filename}")
        actual = digest(path)
        require(sidecar.read_text().split() == [actual, filename], f"Неверная сумма для {filename}")
        expected[filename] = "sha256:" + actual
        expected[checksum] = "sha256:" + digest(sidecar)
    require(set(expected) == {p.name for p in folder.iterdir()}, "Лишние файлы выпуска")
    return expected


def api(path, *flags, method="GET", body=None):
    cmd = ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}", "--method", method, *flags]
    if body is None:
        return json.loads(subprocess.check_output(cmd))
    return json.loads(subprocess.check_output(cmd + ["--input", "-"], input=json.dumps(body).encode()))


def check_tag(tag, commit):
    require(api(f"commits/{tag}")["sha"] == commit, "Тег перемещён")
    require(api(f"compare/{commit}...main?per_page=1")["status"] in {"identical", "ahead"},
            "Коммит не принадлежит main")


def assets(release):
    files = {f["name"]: f.get("digest") for f in release["assets"] if f["state"] == "uploaded" and f["size"] > 0}
    require(len(files) == len(release["assets"]), "Не все файлы загружены")
    return files


def publish(tag, commit, folder):
    metadata = {"name": f"{TITLE} {tag}", "body": notes(tag)}
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == commit,
            "Исходники не соответствуют тегу")
    expected = manifest(folder)
    check_tag(tag, commit)
    pages = api("releases?per_page=100", "--paginate", "--slurp")
    matches = [r for page in pages for r in page if r["tag_name"] == tag]
    require(len(matches) <= 1, "Несколько выпусков с одним тегом")
    if matches and not matches[0]["draft"]:
        require(not matches[0]["prerelease"] and assets(matches[0]).keys() == expected.keys(),
                "Состав опубликованного выпуска отличается")
        print(matches[0]["html_url"])
        return
    draft = matches[0] if matches else api("releases", method="POST",
        body={**metadata, "tag_name": tag, "target_commitish": commit, "draft": True})
    require(draft["draft"] and not draft["prerelease"] and draft["tag_name"] == tag,
            "Ожидается черновик стабильного выпуска")
    path = f"releases/{draft['id']}"
    files = {f["name"]: f.get("digest") for f in draft["assets"]}
    require(files.keys() <= expected.keys(), "В черновике есть посторонние файлы")
    missing = [folder / name for name, value in expected.items() if files.get(name) != value]
    if missing:
        subprocess.run(["gh", "release", "upload", tag, "--repo", os.environ["GITHUB_REPOSITORY"],
                        "--clobber", *missing], check=True)
    ready = api(path)
    require(ready["draft"] and ready["tag_name"] == tag and assets(ready) == expected, "Не совпали файлы в черновике")
    check_tag(tag, commit)
    public = api(path, method="PATCH", body={**metadata, "draft": False, "make_latest": "true"})
    require(not public["draft"] and public["tag_name"] == tag and assets(public) == expected,
            "Не совпали файлы опубликованного выпуска")
    print(public["html_url"])


FILES = {name: name+".sha256" for name in ("pob2-data.zip", "pob2-data-catalog.tar.gz", "review.json", "comparison.json",
        "pob2-data-linux-x64", "pob2-data-windows-x64.exe", "pob2-data-macos-arm64")}


if __name__ == "__main__":
    publish(os.environ["GITHUB_REF_NAME"], os.environ["GITHUB_SHA"], ROOT / "release-files")
