# Fusion du suivi Delves Wowhead — Plan d'implémentation

> **Pour les agents :** sous-skill requis : superpowers:subagent-driven-development (recommandé) ou superpowers:executing-plans. Les étapes utilisent des cases `- [ ]`.

**Objectif :** intégrer le scraper `webhook_discord_wowhead` dans ce dépôt, stocker les builds Delves dans un seul `data/builds_delves.json` et afficher un bouton « Delves » par spé sur la page Builds du dashboard.

**Architecture :** le scraper part dans `scripts/wowhead/` (pour ne pas entrer en conflit avec `scripts/config.py`). Il lit et écrit `data/builds_delves.json` (`{"mage/fire": "<lien talent-calc>", ...}`) au lieu de 40 fichiers `.txt`. Le dashboard charge déjà ses données depuis `raw.githubusercontent.com` (`src/lib/dataUrls.ts`), donc un commit de données n'a pas besoin de redéployer : le commit auto porte `[skip ci]`. La page Builds retrouve le build Delves d'une spé à partir de l'URL `build` qu'elle a déjà (`/guide/classes/<classe>/<spé>/talent-builds-...`), sans table de correspondance.

**Stack :** Python 3.11 + Playwright (scraper), React/Vite/TypeScript (dashboard), GitHub Actions.

**Source :** vérification de faisabilité du 09/12/2026 (conversation), dépôt source `~/ProjetsWSL/webhook_discord_wowhead` (commit `ccc2cb8`).

## Contraintes globales

- Dépôt source inchangé tant que la tâche 4 n'est pas validée (il continue de tourner en parallèle).
- Clés JSON = slug Wowhead tel que dans `CLASSES_SPECS` (`"death-knight/blood"`), valeur = lien `talent-calc` complet.
- Message Discord identique à l'actuel : `MàJ Delves détectée : {spec} -> {url}`.
- Commit auto du workflow : message `Mise à jour automatique des builds Delves [skip ci]`.
- Cron du scraper : `'12 9 * * *'` (celui de l'ancien dépôt).
- Bouton dashboard : même classe CSS que les boutons « Build / Rotation / Stats » de `src/pages/Builds.tsx`, libellé `Delves`, absent si aucune donnée pour la spé.
- Aucun secret en dur : `DISCORD_WEBHOOK` lu par `os.getenv`.

## Points de vigilance (Review Focus)

1. `builds_delves.json` absent ou vide au premier lancement → le scraper repart de `{}` sans planter ; le dashboard affiche la page sans bouton Delves (test tâche 1, vérif tâche 3).
2. Lien `talent-calc` introuvable pour une spé (`get_attribute` renvoie `None`) → la spé est ignorée, l'ancienne valeur reste, pas de notification « None » (test tâche 1).
3. Wowhead bloque (HTTP 403) → la valeur existante est conservée, pas d'écrasement (même chemin que 2).
4. Deux workflows qui poussent sur `main` → `git pull --rebase` avant `git push` dans le nouveau workflow (tâche 2).
5. URL `build` d'une entrée de `builds_wowhead.json` qui ne suit pas le motif `/classes/x/y/` → `specSlug` renvoie `null`, pas de bouton, pas de crash (tâche 3).

---

### Task 1: scraper dans `scripts/wowhead/` avec stockage JSON

**Fichiers :**
- Créer : `scripts/wowhead/scrapwowhead.py` (copie de la source, adaptée)
- Créer : `scripts/wowhead/config.py` (copie telle quelle de la source)
- Créer : `scripts/wowhead/requirements.txt` (copie telle quelle)
- Créer : `scripts/wowhead/test_store.py`
- Créer : `data/builds_delves.json` (migration des 40 `.txt`)

**Interfaces :**
- Produit : `load_store(path: Path) -> dict[str, str]` (fichier absent → `{}`), `save_store(path: Path, store: dict[str, str]) -> None` (JSON trié, indent 2, UTF-8, `ensure_ascii=False`), `apply_build(store: dict[str, str], spec: str, href: str | None) -> bool` (renvoie `True` et met à jour si `href` non vide et différent ; sinon `False` sans toucher au store).
- Produit : constante `STORE_PATH = Path(__file__).resolve().parents[2] / "data" / "builds_delves.json"`.

- [ ] **Étape 1 : écrire le test qui échoue** — `scripts/wowhead/test_store.py`, exécutable avec `python test_store.py` (pas de pytest dans le dépôt) :

```python
from pathlib import Path
import tempfile
from scrapwowhead import load_store, save_store, apply_build

s = {}
assert apply_build(s, "mage/fire", "https://x/a") is True and s == {"mage/fire": "https://x/a"}
assert apply_build(s, "mage/fire", "https://x/a") is False
assert apply_build(s, "mage/fire", None) is False and s["mage/fire"] == "https://x/a"
assert apply_build(s, "mage/fire", "") is False
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "b.json"
    assert load_store(p) == {}
    save_store(p, s)
    assert load_store(p) == s
print("OK")
```

- [ ] **Étape 2 : vérifier l'échec** — `cd scripts/wowhead && python test_store.py` → `ImportError` (fichier ou fonctions absents).

- [ ] **Étape 3 : copier les 3 fichiers source et adapter `scrapwowhead.py`** — ajouter les trois fonctions ci-dessus ; dans la boucle, remplacer la lecture/écriture de `last_content_*.txt` par `apply_build(store, spec, content)` ; notifier Discord seulement si `True` ; `save_store(STORE_PATH, store)` une fois après la boucle. Le reste (Playwright, user-agent, timeouts) ne change pas.

- [ ] **Étape 4 : vérifier le succès** — `python test_store.py` → `OK`.

- [ ] **Étape 5 : migrer les données existantes** (commande ponctuelle, non commitée) :

```bash
cd ~/ProjetsWSL/data_classification_API_blizzard
python3 - <<'EOF'
import json, pathlib, sys
sys.path.insert(0, "scripts/wowhead")
from config import CLASSES_SPECS
src = pathlib.Path("../webhook_discord_wowhead")
out = {}
for it in CLASSES_SPECS:
    f = src / f"last_content_{it['spec'].replace('/', '_')}.txt"
    if f.exists() and f.read_text().strip():
        out[it["spec"]] = f.read_text().strip()
pathlib.Path("data/builds_delves.json").write_text(json.dumps(out, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
print(len(out))
EOF
```

Attendu : `40`.

- [ ] **Étape 6 : commit**

```bash
git add scripts/wowhead data/builds_delves.json
git commit -m "feat: intègre le scraper Delves Wowhead (stockage JSON)"
```

### Task 2: workflow GitHub Actions

**Fichiers :**
- Créer : `.github/workflows/delves.yml`

**Interfaces :**
- Consomme : `scripts/wowhead/scrapwowhead.py` et `requirements.txt` (tâche 1), secret `DISCORD_WEBHOOK`.

- [ ] **Étape 1 : écrire le workflow** — repartir de `webhook_discord_wowhead/.github/workflows/main.yml` avec ces différences : `name: WoW Delves Monitor`, `working-directory: scripts/wowhead` pour l'installation et le lancement, `pip install -r requirements.txt`, `git add data/builds_delves.json` (depuis la racine), message de commit avec `[skip ci]`, `git pull --rebase` avant `git push`. Garder `permissions: contents: write` et `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24`.

- [ ] **Étape 2 : Alex ajoute le secret** — https://github.com/halekss/data_classification_API_blizzard/settings/secrets/actions → New secret `DISCORD_WEBHOOK` (même URL que dans l'ancien dépôt ; GitHub ne permet pas de la relire, il faut la reprendre dans Discord : Paramètres du salon → Intégrations → Webhooks → Copier l'URL).

- [ ] **Étape 3 : commit + push, puis lancement manuel** — Actions → WoW Delves Monitor → Run workflow. Attendu : run vert, log « Vérification de : … » pour 40 spés ; si des builds ont changé depuis l'ancien dépôt, un commit `[skip ci]` et un message Discord ; le workflow `Deploy Dashboard` **ne** se déclenche **pas**.

### Task 3: bouton Delves sur la page Builds

**Fichiers :**
- Modifier : `src/pages/Builds.tsx`
- Modifier : `src/types/metiers.ts` (ajout du type)

**Interfaces :**
- Consomme : `data/builds_delves.json` (tâche 1), `dataUrl()` existant.
- Produit : `type BuildsDelves = Record<string, string>` dans `src/types/metiers.ts` ; `specSlug(buildUrl: string): string | null` dans `Builds.tsx` (regex `/\/classes\/([^/]+\/[^/]+)\//`, premier groupe, sinon `null`).

- [ ] **Étape 1 : charger `builds_delves.json`** en parallèle de `builds_wowhead.json`. Un échec de ce second fetch **n'est pas** une erreur de page : on garde `{}`.

- [ ] **Étape 2 : ajouter le lien `Delves`** après « Stats », affiché seulement si `delves[specSlug(entry.build)]` existe, même classe CSS que les trois autres boutons.

- [ ] **Étape 3 : vérifier** — `npm run build` sans erreur ; `npm run dev` puis capture de `/builds` : chaque spé affiche 4 boutons ; le lien Delves de Mage Feu ouvre `wowhead.com/talent-calc/mage/fire/...`. Renommer temporairement `data/builds_delves.json` → la page s'affiche avec 3 boutons, sans message d'erreur.

- [ ] **Étape 4 : commit** — `git commit -m "feat(dashboard): lien vers le build Delves du jour"` ; README : ajouter le scraper Delves dans « Ce que le pipeline fait » et « Structure du projet », dans le même commit.

### Task 4: retrait de l'ancien dépôt (après validation d'Alex)

- [ ] **Étape 1 :** laisser tourner le nouveau workflow 1 jour, vérifier un run planifié vert.
- [ ] **Étape 2 :** archiver `halekss/webhook_discord_wowhead` sur GitHub (Settings → Archive), ce qui arrête aussi son workflow et évite les doubles messages Discord. Ne pas supprimer.
- [ ] **Étape 3 :** mettre à jour les notes `Suivi-builds-talents-WoW` (statut archivé, renvoi vers ce dépôt) et `Front-visualisation-donnees-WoW` dans le second cerveau.
