# MITRUN — Creative Sport Ecosystem

Plateforme web du sport au Cameroun : réseau social sportif (publications, stories, communautés,
messagerie), coachs et espaces sportifs avec réservation en ligne, cotisation d'équipe, boutique
multi-vendeurs, événements, paiements simulés (MTN Mobile Money, Orange Money, carte) avec reçus
vérifiables par QR code, espace pro en direct et back-office de l'équipe.

Python / Django 6.1, MySQL 8.4 (SQLite en option), CSS et JavaScript sans framework.

## En chiffres

| | |
|---|--:|
| Applications Django | 19 |
| Modèles de données | 60 |
| Routes | 196 |
| Sections du back-office | 32 |
| Tests automatiques | 587, tous au vert |

## Démarrer

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py check
python manage.py test
python manage.py runserver
```

La configuration de MySQL, les données de démonstration (`python manage.py mitrun_demo`) et les
comptes de test sont décrits dans [MITRUN_V3_LISEZMOI.md](MITRUN_V3_LISEZMOI.md).

## Dernières évolutions (décembre 2026)

- **Cotisation d'équipe** : chaque joueur paie sa part d'un terrain par un lien d'invitation ; sans la
  somme à la date limite, tout le monde est remboursé.
- **Éditeur de stories** plein écran (galerie, appareil photo, texte, emojis, recadrage).
- **Coachs multi-disciplines** (jusqu'à 5) et **accueil retravaillé** (événements en cartes empilées).
- **Médiathèque** du back-office : toutes les images du site, remplacer, annuler, restaurer l'original,
  historique ; affichage **couleur ou noir et blanc** de chaque image, sans modifier le fichier.
- **Auteurs de la page « Découvrir Mitrun »** gérés dans *Gestion des médias › Auteurs*.
- **Statistiques par rubrique** (jour, semaine, mois, année, export CSV) et back-office plus ergonomique
  (menu en 9 catégories avec recherche, confirmations, chargements visibles, aperçus d'images).

## Documentation

| Document | Emplacement |
|---|---|
| Installation et recette | [MITRUN_V3_LISEZMOI.md](MITRUN_V3_LISEZMOI.md) |
| Rapport de projet | [docs/soutenance/01_Rapport_de_projet_MITRUN.md](docs/soutenance/01_Rapport_de_projet_MITRUN.md) |
| Guide utilisateur | [docs/soutenance/02_Guide_utilisateur_MITRUN.md](docs/soutenance/02_Guide_utilisateur_MITRUN.md) |
| Dossier technique | [docs/soutenance/03_Dossier_technique_MITRUN.md](docs/soutenance/03_Dossier_technique_MITRUN.md) |
| Cahier des charges et diagrammes | [docs/soutenance/04_Cahier_des_charges_et_diagrammes_MITRUN.md](docs/soutenance/04_Cahier_des_charges_et_diagrammes_MITRUN.md) |
| Présentation et discours de soutenance | [docs/soutenance/](docs/soutenance/) |

Chaque document existe aussi en PDF dans `docs/soutenance/`.

## Sécurité

Le fichier `.env` (secrets, mot de passe MySQL), la base `db.sqlite3` et le dossier `media/` ne sont
jamais versionnés.
