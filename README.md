<div align="center">
  <img src="docs/assets/logo_white.png" alt="NaturSQL Logo" width="140" />
  <h1>NaturSQL</h1>
  <p><strong>Assistant IA souverain (100% local) de traduction du langage naturel vers SQL sécurisé sur MariaDB</strong></p>
  <p>
    <a href="https://github.com/NewGamer62/natursql-ai-database/actions/workflows/ci.yml">
      <img src="https://github.com/NewGamer62/natursql-ai-database/actions/workflows/ci.yml/badge.svg" alt="CI Pytest" />
    </a>
    <a href="https://github.com/NewGamer62/natursql-ai-database/actions/workflows/deploy-docs.yml">
      <img src="https://github.com/NewGamer62/natursql-ai-database/actions/workflows/deploy-docs.yml/badge.svg" alt="Docs MkDocs" />
    </a>
    <img src="https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white" alt="Python 3.12+" />
    <img src="https://img.shields.io/badge/UI-Gradio-FF7C00" alt="Gradio" />
    <img src="https://img.shields.io/badge/BDD-MariaDB%2011-003545?logo=mariadb&logoColor=white" alt="MariaDB 11" />
    <img src="https://img.shields.io/badge/LLM-Ollama%20Local-111111" alt="Ollama Local" />
    <img src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white" alt="Docker Compose" />
  </p>
</div>

---

## Aperçu

<p align="center">
  <img src="docs/assets/screen/Chat_AvecSQL.png" alt="Interface de chat NaturSQL avec SQL généré et tableau" width="820" />
</p>

**NaturSQL** permet à des utilisateurs non-techniciens (enseignants, secrétariat, administration) d'interroger une base de données relationnelle pédagogique en français naturel, sans écrire une seule ligne de SQL et **sans envoyer aucune donnée vers une API cloud externe**.

---

## Architecture & Pipeline

```mermaid
flowchart LR
    USER["Utilisateur"] <--> UI["Interface Gradio (SPA)"]
    UI <--> AUTH["AuthService, RBAC & RGPD"]
    UI <--> PIPE["Pipeline Text-to-SQL"]
    PIPE <--> LLM["Ollama (Local)"]
    PIPE --> GUARD["Validation Read-Only & Allowlist"]
    GUARD <--> DB[("MariaDB (natursql_readonly)")]
```

### Points clés

- **Double génération SQL et arbitrage** : génération d'une requête sur schéma seul + d'une requête guidée par les valeurs réelles correspondantes (`value_hints`), comparaison des résultats et arbitrage automatique en cas de divergence, avec `temperature: 0` et `seed` fixe pour la reproductibilité.
- **Sécurité SQL en profondeur** : compte MariaDB dédié `natursql_readonly` (`GRANT SELECT` strictement limité aux tables pédagogiques), validation syntaxique et liste blanche de tables (`ALLOWED_TABLES`), blocage des tables système/sensibles, `LIMIT 50` forcé, timeout strict de 3s et masquage des erreurs internes MariaDB.
- **Synthèse vérifiée & apprentissage** : reformulation en français vérifiée contre les données brutes, gestion explicite du hors-sujet et des résultats vides, boucle de feedback Like/Dislike avec règles apprises (`learned_rules`) et export CSV sécurisé.
- **Gestion de comptes & conformité RGPD** : rôles métier (`PROF`, `SECRETAIRE`, `ADMIN`), persistance de session signée (HMAC), hachage Werkzeug, consentement RGPD tracé, export JSON de portabilité (Art. 20) et suppression de compte (Art. 17).

---

## Stack Technique

| Couche | Technologies |
| --- | --- |
| Backend & Services | Python 3.12+, `asyncio`, `PyMySQL`, `Werkzeug`, `PyYAML` |
| Interface Web | Gradio (architecture SPA, mode Avec SQL / Sans SQL, historique persistant) |
| Moteur IA local | Ollama (`gemma`, `llama3`, `qwen` selon configuration `.env`) |
| Base de données | MariaDB 11.1 conteneurisée + Adminer |
| Qualité & CI/CD | Pytest (440+ tests unitaires & adversariaux), GitHub Actions |
| Documentation | MkDocs Material déployé automatiquement sur GitHub Pages |

---

## Démarrage rapide

```bash
# 1. Cloner le dépôt et préparer la configuration
git clone https://github.com/NewGamer62/natursql-ai-database.git
cd natursql-ai-database
cp .env.example .env

# 2. Lancer la stack complète (MariaDB + App Gradio + Adminer)
docker compose up -d --build
```

Ouvrir ensuite [http://localhost:7860](http://localhost:7860) (Adminer sur [http://localhost:8080](http://localhost:8080)).

### Lancer les tests en local

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -v
```

---

## Documentation & Liens

- **Documentation utilisateur & technique (MkDocs)** : https://newgamer62.github.io/natursql-ai-database/
- **Suivi des évolutions & roadmap (Issues)** : https://github.com/NewGamer62/natursql-ai-database/issues

---

## Équipe initiale (SAE BUT Informatique)

Projet conçu à l'IUT de Calais (ULCO) par **Noa Gaillard**, **Axel Nave**, **Raphaël Deroo** et **Rémy Rampelberghe**, puis maintenu et enrichi sur ce dépôt.
