#!/usr/bin/env python3
"""
README :
  Stack & Tools  -> badges shields.io <!-- STACK:START/END -->

Le stack est constitué à partir des repos publics de @maxin-dac :
  - requirements.txt / pyproject.toml (noms de packages Python)
  - package.json (dépendances npm)
  - langages GitHub, topics et noms de repos (signaux secondaires)
Aucune catégorisation : une seule ligne de badges, dans l'ordre DISPLAY_ORDER.

Authentification : définir GITHUB_TOKEN (en GitHub Actions, fourni via
secrets.GITHUB_TOKEN par le workflow). Sans token, l'API GitHub limite à
60 requêtes/heure par IP ; les IPs des runners Actions étant partagées,
l'usage non authentifié aboutit fréquemment à un 403. En cas d'échec de
l'API (403/429), le script abandonne la mise à jour sans toucher au README
et se termine sans erreur, afin de ne pas casser le workflow pour un
rate-limit transitoire.
"""

import json
import os
import re

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ─── CONFIG ───────────────────────────────────────────────────────────────────
GITHUB_USER = "maxin-dac"
README_PATH = "README.md"
TIMEOUT = 15
TOKEN = os.environ.get("GITHUB_TOKEN", "")

session = requests.Session()
retries = Retry(
    total=5,
    backoff_factor=1.5,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"],
    raise_on_status=False,
)
session.mount("https://", HTTPAdapter(max_retries=retries))
session.mount("http://", HTTPAdapter(max_retries=retries))

HEADERS = {
    "Accept": "application/vnd.github.v3+json",
    "User-Agent": "maxin-dac-stack-generator",
}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"

# ─── BADGES STACK ─────────────────────────────────────────────────────────────
BADGE_MAP = {
    "python":        ("Python",         "3776AB", "python"),
    "sql":           ("SQL",            "4479A1", ""),
    "pandas":        ("Pandas",         "150458", "pandas"),
    "numpy":         ("NumPy",          "013243", ""),
    "plotly":        ("Plotly",         "3F4F75", "plotly"),
    "streamlit":     ("Streamlit",      "FF4B4B", "streamlit"),
    "powerbi":       ("Power BI",       "F2C811", "powerbi"),
    "excel":         ("Excel",          "217346", "microsoftexcel"),
    "git":           ("Git",            "F05032", "git"),
    "github":        ("GitHub",         "181717", "github"),
    "vscode":        ("VS Code",        "007ACC", "visualstudiocode"),
    "azure":         ("Azure",          "0078D4", "microsoftazure"),
    "copilot":       ("Copilot",        "000000", "githubcopilot"),
    "docker":        ("Docker",         "2496ED", "docker"),
    "fastapi":       ("FastAPI",        "009688", "fastapi"),
    "flask":         ("Flask",          "000000", "flask"),
    "django":        ("Django",         "092E20", "django"),
    "jupyter":       ("Jupyter",        "F37626", "jupyter"),
    "postgresql":    ("PostgreSQL",     "4169E1", "postgresql"),
    "mysql":         ("MySQL",          "4479A1", "mysql"),
    "mongodb":       ("MongoDB",        "47A248", "mongodb"),
    "scikit-learn":  ("scikit-learn",   "F7931E", "scikit-learn"),
    "pytorch":       ("PyTorch",        "EE4C2C", "pytorch"),
    "tensorflow":    ("TensorFlow",     "FF6F00", "tensorflow"),
    "javascript":    ("JavaScript",     "F7DF1E", "javascript"),
    "react":         ("React",          "61DAFB", "react"),
    "typescript":    ("TypeScript",     "3178C6", "typescript"),
    "nodejs":        ("Node.js",        "339933", "node.js"),
}

# Ordre d'affichage dans le README (liste plate, sans catégorisation)
DISPLAY_ORDER = [
    "python", "sql", "pandas", "numpy", "plotly", "streamlit",
    "powerbi", "excel", "azure", "jupyter", "docker", "fastapi",
    "flask", "django", "postgresql", "mysql", "mongodb",
    "scikit-learn", "pytorch", "tensorflow", "javascript",
    "react", "typescript", "nodejs", "git", "github", "vscode",
    "copilot"
]

# Package PyPI (nom normalisé : minuscules, « _ » → « - ») -> clé de badge.
# Tout préfixe « azure- » est en outre rattaché à la clé « azure ».
PACKAGE_MAP = {
    "pandas": "pandas",
    "numpy": "numpy",
    "plotly": "plotly",
    "streamlit": "streamlit",
    "scikit-learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "xgboost": "scikit-learn",
    "lightgbm": "scikit-learn",
    "catboost": "scikit-learn",
    "openpyxl": "excel",
    "xlsxwriter": "excel",
    "xlrd": "excel",
    "sqlalchemy": "sql",
    "alembic": "sql",
    "duckdb": "sql",
    "pyodbc": "sql",
    "pymssql": "sql",
    "psycopg": "postgresql",
    "psycopg2": "postgresql",
    "psycopg2-binary": "postgresql",
    "pymysql": "mysql",
    "mysqlclient": "mysql",
    "mysql-connector-python": "mysql",
    "pymongo": "mongodb",
    "motor": "mongodb",
    "fastapi": "fastapi",
    "uvicorn": "fastapi",
    "flask": "flask",
    "django": "django",
    "jupyter": "jupyter",
    "notebook": "jupyter",
    "ipython": "jupyter",
    "torch": "pytorch",
    "tensorflow": "tensorflow",
    "keras": "tensorflow",
}

LANG_ALIASES = {"shell": "bash", "javascript": "javascript", "typescript": "typescript", "python": "python", "jupyter notebook": "jupyter", "html": "javascript", "css": "javascript", "dockerfile": "docker"}

KNOWN_TECHS = set(BADGE_MAP)
KNOWN_COMPACT = {k.replace("-", ""): k for k in KNOWN_TECHS}

# ─── API GITHUB ───────────────────────────────────────────────────────────────

def safe_get(url, params=None, raw=False):
    headers = dict(HEADERS)
    if raw:
        headers["Accept"] = "application/vnd.github.v3.raw"
    try:
        return session.get(url, headers=headers, params=params, timeout=TIMEOUT)
    except requests.exceptions.ConnectionError as e:
        print(f"  ⚠️  Erreur réseau : {url}\n      {e}")
        return None
    except requests.exceptions.Timeout:
        print(f"  ⚠️  Timeout : {url}")
        return None


def get_repos(username):
    url = f"https://api.github.com/users/{username}/repos"
    params = {"per_page": 100, "sort": "updated"}
    resp = safe_get(url, params=params)
    if resp is None or resp.status_code != 200:
        status = resp.status_code if resp is not None else "aucune réponse"
        remaining = resp.headers.get("X-RateLimit-Remaining", "?") if resp is not None else "?"
        reset = resp.headers.get("X-RateLimit-Reset", "?") if resp is not None else "?"
        raise RuntimeError(
            f"Repos introuvables (status: {status}, "
            f"rate-limit restant: {remaining}, reset: {reset})."
        )
    repos = resp.json()
    return [r for r in repos if not r["fork"] and not r["archived"]]


def get_repo_languages(owner, repo):
    url = f"https://api.github.com/repos/{owner}/{repo}/languages"
    resp = safe_get(url)
    return resp.json() if (resp is not None and resp.status_code == 200) else {}


def get_file_content(owner, repo, path):
    """Contenu brut d'un fichier à la racine du repo, ou None s'il n'existe pas."""
    url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
    resp = safe_get(url, raw=True)
    return resp.text if (resp is not None and resp.status_code == 200) else None


# ─── DETECTION STACK ──────────────────────────────────────────────────────────

def detect_packages(text):
    """Extrait les noms de packages d'un texte (requirements.txt, pyproject.toml,
    liste de dépendances npm...) et les rattache aux clés de badges."""
    detected = set()
    for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9._\-]*", text or ""):
        name = token.lower().rstrip("._-").replace("_", "-")
        if name in PACKAGE_MAP:
            detected.add(PACKAGE_MAP[name])
        elif name.startswith("azure-"):
            detected.add("azure")
    return detected


def parse_package_json(content):
    try:
        payload = json.loads(content)
    except (TypeError, ValueError):
        return set()
    deps = set()
    for section in ("dependencies", "devDependencies", "peerDependencies"):
        deps.update((payload.get(section) or {}).keys())
    return {d.lower() for d in deps}


def detect_from_repo(repo):
    detected = set()
    owner = repo["owner"]["login"]
    name = repo["name"]

    # Langages GitHub du repo
    for lang in get_repo_languages(owner, name):
        key = LANG_ALIASES.get(lang.lower(), lang.lower())
        if key in KNOWN_TECHS:
            detected.add(key)

    # Source principale : les fichiers de dépendances Python
    for path in ("requirements.txt", "pyproject.toml"):
        content = get_file_content(owner, name, path)
        if content:
            detected |= detect_packages(content)

    # Dépendances npm éventuelles
    content = get_file_content(owner, name, "package.json")
    if content:
        detected |= detect_packages("\n".join(parse_package_json(content)))

    # Topics GitHub (comparaison insensible aux tirets)
    for topic in repo.get("topics", []):
        key = KNOWN_COMPACT.get(topic.lower().replace("-", ""))
        if key:
            detected.add(key)

    # Indices dans le nom du repo
    repo_name = name.lower()
    for token in ["streamlit", "plotly", "powerbi", "sql", "azure", "docker", "fastapi", "django", "flask", "jupyter"]:
        if token in repo_name:
            detected.add(token)

    return detected


def make_badge(label, color, logo):
    label_enc = label.replace(" ", "%20").replace("-", "--")
    if logo == "powerbi":
        logo_qs = "&logo=powerbi&logoColor=black"
    elif logo:
        logo_qs = f"&logo={logo}&logoColor=white"
    else:
        logo_qs = ""
    return f"![{label}](https://img.shields.io/badge/{label_enc}-{color}?style=flat-square{logo_qs})"


def generate_stack_markdown(all_techs):
    badges = [make_badge(*BADGE_MAP[t]) for t in DISPLAY_ORDER if t in all_techs]
    if not badges:
        return "_Stack auto-détecté : aucun repo public pour l'instant._"
    return " ".join(badges)


# ─── INJECTION README ─────────────────────────────────────────────────────────

START_MARKER = "<!-- STACK:START -->"
END_MARKER = "<!-- STACK:END -->"


def inject_into_readme(readme_path, stack_md):
    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()

    if START_MARKER not in content or END_MARKER not in content:
        print(f"ERREUR : marqueurs absents dans {readme_path}.")
        return False

    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    replacement = f"{START_MARKER}\n\n{stack_md}\n\n{END_MARKER}"
    new_content = pattern.sub(replacement, content)

    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(new_content)

    print("OK : README.md mis à jour.")
    return True


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    print(f"Scan des repos de @{GITHUB_USER}...")
    try:
        repos = get_repos(GITHUB_USER)
    except RuntimeError as e:
        # Rate-limit (403/429) ou panne réseau : ne pas écraser le stack
        # existant avec un résultat tronqué, et ne pas faire échouer le job.
        print(f"⚠️  {e}")
        print("Mise à jour ignorée : le README reste inchangé.")
        return
    print(f"  {len(repos)} repos publics trouvés.")

    all_techs = set()
    for repo in repos:
        techs = detect_from_repo(repo)
        if techs:
            print(f"  - {repo['name']}: {', '.join(sorted(techs))}")
        all_techs |= techs

    all_techs |= {"git", "github", "powerbi", "excel", "vscode", "sql"}

    print(f"\nTotal : {len(all_techs)} technologies détectées")
    inject_into_readme(README_PATH, generate_stack_markdown(all_techs))


if __name__ == "__main__":
    main()
