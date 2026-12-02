import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import tempfile
import time
import urllib.request
import zipfile

USER_AGENT = "BLAZARSetup/1.0"
CHUNK = 65536

DEFAULT_OWNER = "ALLAHOVICH"
DEFAULT_REPO = "BLAZAR"
DEFAULT_BRANCH = "main"


class InstallError(Exception):
    pass


def install_dir():
    override = os.environ.get("BLAZAR_INSTALL_DIR")
    if override:
        return override
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "BLAZAR")


def manifest_url(explicit=None):
    if explicit:
        return explicit
    override = os.environ.get("BLAZAR_MANIFEST_URL")
    if override:
        return override
    owner = os.environ.get("BLAZAR_OWNER", DEFAULT_OWNER)
    repo = os.environ.get("BLAZAR_REPO", DEFAULT_REPO)
    branch = os.environ.get("BLAZAR_BRANCH", DEFAULT_BRANCH)
    return "https://raw.githubusercontent.com/%s/%s/%s/latest.json" % (owner, repo, branch)


def parse_version(text):
    parts = [int(x) for x in re.findall(r"\d+", str(text))[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def installed_version(target=None):
    return str(read_json(os.path.join(target or install_dir(), "version.json")).get("version") or "")


def open_url(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context())


def fetch_manifest(url=None, timeout=8):
    url = manifest_url(url)
    sep = "&" if "?" in url else "?"
    with open_url(url + sep + "t=%d" % int(time.time() * 1000), timeout) as resp:
        raw = resp.read()
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise InstallError("РњР°РЅРёС„РµСЃС‚ РїРѕРІСЂРµР¶РґС‘РЅ: %s" % exc)
    if not data.get("version") or not data.get("url"):
        raise InstallError("Р’ РјР°РЅРёС„РµСЃС‚Рµ РЅРµС‚ РІРµСЂСЃРёРё РёР»Рё СЃСЃС‹Р»РєРё")
    return data


def download(url, dest, sha=None, size=None, progress=None):
    part = dest + ".part"
    hasher = hashlib.sha256()
    got = 0
    with open_url(url, timeout=60) as resp, open(part, "wb") as f:
        total = int(resp.headers.get("Content-Length") or size or 0)
        while True:
            chunk = resp.read(CHUNK)
            if not chunk:
                break
            f.write(chunk)
            hasher.update(chunk)
            got += len(chunk)
            if progress:
                progress(got, total)
    if size and got != int(size):
        os.remove(part)
        raise InstallError("Р Р°Р·РјРµСЂ Р°СЂС…РёРІР° РЅРµ СЃРѕРІРїР°Р»")
    if sha and hasher.hexdigest().lower() != str(sha).lower():
        os.remove(part)
        raise InstallError("РќРµ СЃРѕРІРїР°Р» SHA-256 Р°СЂС…РёРІР°")
    os.replace(part, dest)
    return dest


def safe_extract(zip_path, dest_dir):
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or ".." in name.split("/"):
                raise InstallError("РќРµР±РµР·РѕРїР°СЃРЅС‹Р№ РїСѓС‚СЊ РІ Р°СЂС…РёРІРµ")
        archive.extractall(dest_dir)


def find_root(extracted):
    entries = [e for e in os.listdir(extracted) if not e.startswith(".")]
    if len(entries) == 1:
        only = os.path.join(extracted, entries[0])
        if os.path.isdir(only):
            return only
    return extracted


def create_shortcuts(exe, folder):
    script = (
        "$ws = New-Object -ComObject WScript.Shell\n"
        "$desktop = [Environment]::GetFolderPath('Desktop')\n"
        "$s = $ws.CreateShortcut((Join-Path $desktop 'BLAZAR.lnk'))\n"
        "$s.TargetPath = '%s'\n"
        "$s.WorkingDirectory = '%s'\n"
        "$s.IconLocation = '%s'\n"
        "$s.Save()\n"
        "$programs = [Environment]::GetFolderPath('Programs')\n"
        "$s2 = $ws.CreateShortcut((Join-Path $programs 'BLAZAR.lnk'))\n"
        "$s2.TargetPath = '%s'\n"
        "$s2.WorkingDirectory = '%s'\n"
        "$s2.IconLocation = '%s'\n"
        "$s2.Save()\n"
    ) % ((str(exe).replace("'", "''"), str(folder).replace("'", "''"), str(exe).replace("'", "''")) * 2)
    fd, path = tempfile.mkstemp(suffix=".ps1")
    os.close(fd)
    with open(path, "w", encoding="ascii", errors="ignore") as f:
        f.write(script)
    try:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", path], check=False, capture_output=True)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def install(target=None, manifest=None, progress=None, shortcuts=True):
    target = os.path.abspath(target or install_dir())
    url = manifest_url(manifest)
    data = fetch_manifest(url)
    version = str(data["version"])
    parent = os.path.dirname(target)
    os.makedirs(parent, exist_ok=True)
    zip_path = os.path.join(tempfile.gettempdir(), "blazar-setup.zip")
    download(data["url"], zip_path, data.get("sha256"), data.get("size"), progress)
    staging = os.path.join(parent, os.path.basename(target) + ".setup")
    backup = os.path.join(parent, os.path.basename(target) + ".old")
    for path in (staging, backup):
        if os.path.exists(path):
            shutil.rmtree(path, ignore_errors=True)
    os.makedirs(staging)
    safe_extract(zip_path, staging)
    root = find_root(staging)
    exe = os.path.join(root, "BLAZAR.exe")
    if not os.path.isfile(exe):
        shutil.rmtree(staging, ignore_errors=True)
        raise InstallError("Р’ Р°СЂС…РёРІРµ РЅРµС‚ BLAZAR.exe")
    with open(os.path.join(root, "version.json"), "w", encoding="utf-8") as f:
        json.dump({"version": version}, f)
    with open(os.path.join(root, "update.json"), "w", encoding="utf-8") as f:
        json.dump({"manifest_url": url}, f)
    moved_old = False
    try:
        if os.path.exists(target):
            try:
                os.rename(target, backup)
                moved_old = True
            except OSError as exc:
                raise InstallError("РќРµ СѓРґР°Р»РѕСЃСЊ Р·Р°РјРµРЅРёС‚СЊ РїР°РїРєСѓ РёРіСЂС‹, Р·Р°РєСЂРѕР№С‚Рµ BLAZAR: %s" % exc)
        os.rename(root, target)
    except Exception:
        if moved_old and not os.path.exists(target) and os.path.exists(backup):
            os.rename(backup, target)
        shutil.rmtree(staging, ignore_errors=True)
        raise
    if os.path.exists(backup):
        shutil.rmtree(backup, ignore_errors=True)
    if os.path.exists(staging):
        shutil.rmtree(staging, ignore_errors=True)
    try:
        os.remove(zip_path)
    except OSError:
        pass
    if shortcuts:
        create_shortcuts(os.path.join(target, "BLAZAR.exe"), target)
    return version, target


def launch(target=None):
    folder = target or install_dir()
    exe = os.path.join(folder, "BLAZAR.exe")
    if os.path.isfile(exe):
        subprocess.Popen([exe], cwd=folder)
        return True
    return False








