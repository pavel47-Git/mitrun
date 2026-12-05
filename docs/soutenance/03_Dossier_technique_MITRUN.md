---
titre: MITRUN
document: Dossier technique d'architecture
sous_titre: Environnement, arborescence commentée, rôle de chaque module, dictionnaire de données, commandes, sécurité et performances
auteur: GOUDJO Arsène Pavel
etablissement: LocalHost Academy
formation: Formation en développement web Fullstack Python
promotion: Promotion de juillet 2026
encadreur: Ngamaleu Donard
date: Décembre 2026
pied: MITRUN · Dossier technique
photo: espace.jpg
mention: Dossier technique destiné au jury et aux développeurs qui reprendront le projet
---

<!-- cover:start -->

# MITRUN — CREATIVE SPORT ECOSYSTEM

**Dossier technique d'architecture**

*Environnement, arborescence commentée, rôle de chaque module, dictionnaire de données, commandes, sécurité et performances*

| | |
|---|---|
| **Auteur** | GOUDJO Arsène Pavel |
| **Établissement** | LocalHost Academy |
| **Formation** | Formation en développement web Fullstack Python |
| **Promotion** | Promotion de juillet 2026 |
| **Encadreur** | Ngamaleu Donard |
| **Date** | Décembre 2026 |

<!-- cover:end -->

<div style="page-break-after: always;"></div>

## Sommaire {.unnumbered}

<!-- toc -->

<div style="page-break-after: always;"></div>

## Objet du document {.unnumbered}

Ce dossier décrit **l'intérieur** de MITRUN : avec quoi la plateforme est construite, comment le code est rangé, ce que fait chaque fichier, comment les données sont structurées, quelles commandes permettent de l'exploiter, et comment la sécurité et les performances sont assurées. Il s'adresse au jury et à tout développeur qui reprendrait le projet.

> [!NOTE]
> Les chiffres de ce dossier sont **mesurés sur le code source** de la version livrée. L'inventaire des modules (chapitre 3) et le dictionnaire de données (annexe A) sont **générés automatiquement** à partir du code par l'outil `docs/soutenance/_outils/inventaire.py` : ils sont exacts et peuvent être régénérés après chaque évolution.

### MITRUN en chiffres

<div class="kpis">
<div class="kpi"><strong>19</strong><span>applications Django</span></div>
<div class="kpi"><strong>60</strong><span>modèles de données (tables)</span></div>
<div class="kpi"><strong>196</strong><span>routes</span></div>
<div class="kpi"><strong>587</strong><span>tests automatiques</span></div>
</div>

| Élément | Quantité |
|---|--:|
| Lignes de Python (hors tests et migrations) | ≈ 22 100 |
| Lignes de tests | ≈ 7 100 |
| Migrations | 43 |
| Gabarits HTML | 158 (≈ 9 250 lignes) |
| Feuilles de style CSS | 22 (≈ 19 600 lignes) |
| Modules JavaScript | 37 (≈ 7 100 lignes) |
| Dépendances Python externes | 3 (Django, Pillow, mysqlclient) |

<div style="page-break-after: always;"></div>

# Environnement et stack technique

## Vue d'ensemble de la stack

| Couche | Technologie | Version | Rôle dans MITRUN |
|---|---|---|---|
| Langage | **Python** | 3.12 ou plus récent (développé et testé en 3.15) | Langage du serveur |
| Framework web | **Django** | 6.1.3 | Routage, ORM, gabarits, formulaires, authentification, sessions, sécurité, administration, tests |
| Traitement d'images | **Pillow** | 13.0.0 | Normalisation des photos envoyées (orientation, recadrage, réencodage JPEG) |
| Base de données | **MySQL** (moteur InnoDB) | 8.4 | Base de l'application, en local (WAMP) comme en production |
| Pilote MySQL | **mysqlclient** | 2.3.2 | Connexion de Django à MySQL (pilote recommandé par Django) |
| Base de démonstration | **SQLite** | intégrée à Python | En option (`MITRUN_DB_ENGINE=sqlite`), pour une démonstration sans serveur |
| Cache | Cache mémoire de Django (`LocMemCache`) | intégré | Limitation des requêtes, visuels du site et modes d'affichage des images |
| Interface | **HTML** rendu par le serveur | — | 158 gabarits Django, héritage depuis `base.html` |
| Styles | **CSS natif** avec jetons de design | — | 22 feuilles ; couleurs, espacements et rayons définis en variables dans `tokens.css` et `theme-light.css` |
| Interactivité | **JavaScript natif** (modules ES) | — | 37 modules chargés depuis `app.js`, sans framework ni bibliothèque |
| Police | Archivo (Google Fonts) | variable | Police à largeur variable de l'identité MITRUN |
| Gestion de versions | Git, dépôt privé GitLab | — | Historique et sauvegarde du code |

> [!IMPORTANT]
> **Aucun framework CSS (Tailwind, Bootstrap) ni JavaScript (React, Vue) n'est utilisé.** Le design system repose sur des **jetons CSS** (variables) et des composants écrits à la main ; l'interactivité repose sur des modules JavaScript natifs. Ce choix réduit le poids des pages, supprime les dépendances à maintenir et rend compatible la politique de sécurité CSP stricte.

## Dépendances logicielles

Le fichier `requirements.txt` ne contient que **trois dépendances** :

```
Django==6.1.3
Pillow==13.0.0
mysqlclient==2.3.2
```

Tout le reste est écrit dans le projet, sans bibliothèque externe : générateur de **QR codes** (norme ISO/IEC 18004, `apps/core/qrcode.py`), lecture de la **durée des vidéos** dans le conteneur MP4/WebM (`apps/core/media.py`), **graphiques SVG** (`static/js/modules/charts.js`), **recadrage d'images** (`cropper.js`), fenêtres, carrousels et lecteur de stories.

### Briques natives de Django utilisées

| Brique | Utilisation |
|---|---|
| `django.contrib.auth` | Modèle `User` personnalisé, mots de passe, réinitialisation par e-mail |
| `django.contrib.sessions` | Sessions de connexion (14 jours) |
| `django.contrib.contenttypes` | Liens génériques : un paiement ou un signalement peut viser n'importe quel objet |
| `django.contrib.messages` | Messages de confirmation affichés en « toasts » |
| `django.contrib.staticfiles` | Fichiers statiques (versionnés en développement) |
| `django.contrib.humanize` | Mise en forme des nombres et des dates |
| `django.contrib.admin` | Administration Django, en complément du back-office |
| `ContentSecurityPolicyMiddleware` | Politique CSP native de Django 6, avec jeton unique (nonce) par page |

## Configuration et variables d'environnement

Aucun secret n'est écrit dans le code : `config/settings.py` lit le fichier **`.env`** grâce au petit module `config/env.py`. Le modèle `.env.example` est livré ; le fichier `.env` ne l'est jamais.

| Variable | Rôle | Valeur en développement |
|---|---|---|
| `MITRUN_SECRET_KEY` | Clé secrète de Django (obligatoire) | Clé aléatoire générée localement |
| `MITRUN_DEBUG` | 1 = développement (débogage, paiements simulés) ; 0 = production | 1 |
| `MITRUN_ALLOWED_HOSTS` | Noms de domaine autorisés | `localhost,127.0.0.1,[::1]` |
| `MITRUN_CSRF_TRUSTED_ORIGINS` | Origines de confiance pour le CSRF en production | vide |
| `MITRUN_HTTPS` | 1 = cookies sécurisés, redirection HTTPS et HSTS | 0 |
| `MITRUN_BEHIND_PROXY` | 1 si le site est derrière un proxy (Nginx) qui transmet l'adresse IP | 0 |
| `MITRUN_DB_ENGINE` | `mysql` (par défaut) ou `sqlite` | `mysql` |
| `MITRUN_DB_NAME`, `MITRUN_DB_USER`, `MITRUN_DB_PASSWORD` | Base MySQL et son utilisateur dédié | `mitrun`, `mitrun`, mot de passe aléatoire |
| `MITRUN_DB_HOST`, `MITRUN_DB_PORT` | Adresse du serveur MySQL | `127.0.0.1`, `3306` |
| `MITRUN_EMAIL_*` | Serveur SMTP pour le contact et la réinitialisation du mot de passe | vide = e-mails affichés dans la console |
| `MITRUN_DEFAULT_FROM_EMAIL`, `MITRUN_CONTACT_EMAIL` | Expéditeur et destinataire des e-mails | adresses de l'équipe |

### Réglages notables de `config/settings.py`

| Réglage | Valeur | Pourquoi |
|---|---|---|
| `LANGUAGE_CODE`, `TIME_ZONE` | `fr`, `Africa/Douala` | Interface en français, heures du Cameroun |
| `DATABASES` | MySQL : `utf8mb4`, moteur InnoDB, mode strict, dates à l'heure du Cameroun | Caractères accentués et emojis, transactions et verrous ; aucune table de fuseaux horaires à charger dans MySQL |
| `AUTH_USER_MODEL` | `accounts.User` | Modèle membre personnalisé (mode actif, parrainage) |
| `DEFAULT_AUTO_FIELD` | `BigAutoField` | Identifiants 64 bits |
| `AUTH_PASSWORD_VALIDATORS` | 4 validateurs, 8 caractères minimum | Refus des mots de passe courts, courants, numériques ou proches du pseudo |
| `PASSWORD_RESET_TIMEOUT` | 2 heures | Durée de validité du lien « mot de passe oublié » |
| `SESSION_COOKIE_AGE` | 14 jours | Durée d'une connexion |
| `FILE_UPLOAD_MAX_MEMORY_SIZE` / `DATA_UPLOAD_MAX_MEMORY_SIZE` | 5 Mo / 10 Mo | Limite des données gardées en mémoire par requête |
| `STORAGES` | Stockage versionné en développement | Chaque fichier statique reçoit `?v=date` : le navigateur ne garde jamais une ancienne version |
| `MITRUN_PAYMENT_SIMULATION` | Actif seulement si `DEBUG` | La passerelle simulée n'existe pas en production |
| `MITRUN_RATE_LIMITS` | 14 limites | Voir le chapitre 5 |
| `PASSWORD_HASHERS` (tests) | MD5 uniquement pendant `manage.py test` | Accélère les tests ; jamais utilisé en production |

<div style="page-break-after: always;"></div>

# Arborescence logique commentée

## Racine du projet

```
mitrun_v3_1/
├── manage.py                 point d'entrée des commandes Django
├── requirements.txt          dépendances (Django, Pillow, mysqlclient)
├── .env.example              modèle de configuration (le vrai .env n'est jamais livré)
├── MITRUN_V3_LISEZMOI.md     guide d'installation et de recette
├── config/                   configuration du projet
│   ├── settings.py           réglages (lus dans .env)
│   ├── env.py                lecture du fichier .env
│   ├── urls.py               routes racines : inclut les routes de chaque application
│   ├── wsgi.py / asgi.py     points d'entrée pour un serveur de production
├── apps/                     les 19 applications métier (détail ci-dessous)
├── templates/                158 gabarits HTML, un dossier par application
│   ├── base.html             squelette commun (en-tête, pied de page, CSP, carte d'import JS)
│   ├── partials/             morceaux réutilisés : en-tête, pied, champ, logo, aperçu de lien…
│   └── 403 / 404 / 429 / 500.html   pages d'erreur aux couleurs de MITRUN
├── static/
│   ├── css/                  22 feuilles de style (tokens.css = jetons de design)
│   ├── js/app.js             point d'entrée JavaScript
│   ├── js/modules/           37 modules (fenêtres, chat, graphiques, recadrage, éditeur de stories…)
│   └── img/                  logo, icônes, photos par défaut (licence Unsplash)
├── media/                    fichiers envoyés par les membres (jamais versionné)
├── db.sqlite3                base SQLite de démonstration, en option (jamais versionnée)
└── docs/soutenance/          pack de soutenance et outils de génération
```

## Les applications et leurs dépendances

Le code métier est découpé en **19 applications Django**, chacune responsable d'un domaine. Une application ne dépend que de celles qui la précèdent dans le tableau : les fondations (`core`, `accounts`) ne connaissent pas les applications métier.

| Application | Domaine | S'appuie sur |
|---|---|---|
| `core` | Socle : sécurité, journal d'audit, accueil, recherche, rappels, médiathèque (catalogue des images, historique, modes couleur / noir et blanc), auteurs de « Découvrir Mitrun », QR codes, validation des fichiers, données de démonstration | — |
| `accounts` | Modèle `User`, connexion, inscription, verrouillage, mot de passe oublié, espace personnel | core |
| `profiles` | Profils publics, abonnements entre membres, annuaire des membres et des coachs | accounts |
| `professional_profiles` | Demandes d'activité pro, profils coach / espace / vendeur / organisateur, mode actif | accounts, notifications |
| `notifications` | Notifications internes | accounts |
| `payments` | Paiement générique simulé (MTN, Orange, carte), registre des effets, signaux | accounts |
| `finance` | Paramètres économiques, commission, grand livre, reçus, Booster, Vérifié, parrainage, visites | payments |
| `facilities` | Espaces sportifs | professional_profiles |
| `bookings` | Réservations d'espaces, cotisation d'équipe | facilities, payments |
| `reviews` | Avis et notes | facilities, profiles |
| `offers` | Offres pro et souscriptions | payments, facilities |
| `marketplace` | Boutiques, produits, panier, commandes | payments |
| `posts` | Publications, médias, j'aime, commentaires, stories, fil « Pour toi » | profiles, offers |
| `reports` | Signalements et historique de modération | posts |
| `communities` | Communautés et adhésions | profiles |
| `messaging` | Messagerie privée et de groupe | communities |
| `events` | Événements, inscriptions, mise en avant sur l'accueil | payments |
| `pro_space` | Espace pro en direct : statistiques, santé, revenus, exports | toutes les applications pro (lecture seule) |
| `backoffice` | Back-office de l'équipe : 32 sections, pilotage, statistiques par rubrique, modération, paramètres, médiathèque | toutes (via leurs services) |

## Structure type d'une application

Chaque application suit la même organisation, ce qui permet de s'y retrouver immédiatement :

```
apps/bookings/
├── models.py      tables de l'application
├── services.py    logique métier (règles de gestion), seul endroit qui modifie les données
├── views.py       vues : droits, appel des services, rendu
├── forms.py       formulaires et validation
├── urls.py        routes
├── admin.py       déclaration dans l'administration Django
├── apps.py        configuration ; branche les effets de paiement au démarrage
├── migrations/    évolution du schéma de la base
└── tests/         tests automatiques de l'application
```

<div style="page-break-after: always;"></div>

# Rôle précis de chaque fichier et module

## Architecture en couches

MITRUN suit l'architecture **Modèle – Vue – Gabarit** de Django, complétée par une **couche de services** :

| Couche | Fichiers | Responsabilité | Ce qu'elle ne fait jamais |
|---|---|---|---|
| **Modèles** | `models.py` | Structure des données, contraintes d'intégrité, petites méthodes de lecture | Appliquer une règle métier complexe |
| **Services** | `services.py` et modules métier (`commission.py`, `ranking.py`…) | Toutes les règles de gestion : paiements, remboursements, stocks, créneaux, commissions | Lire la requête HTTP ou produire du HTML |
| **Formulaires** | `forms.py` | Validation des saisies, messages d'erreur, contrôle des fichiers | Enregistrer des effets métier |
| **Vues** | `views.py` | Contrôle d'accès, lecture de la requête, appel d'un service, choix de la réponse | Contenir une règle métier |
| **Gabarits** | `templates/` | Affichage | Calculer des données métier |

> [!TIP]
> **Pourquoi des services ?** Une même règle — par exemple « annuler une commande rembourse l'acheteur et remet le stock » — est utilisée par le site, par le back-office et par les données de démonstration. En la codant une seule fois dans `services.py`, MITRUN garantit qu'elle s'applique partout de la même façon, et qu'un test suffit à la vérifier.

### Le parcours d'une requête

1. Le navigateur envoie la requête (par exemple « réserver un créneau »).
2. Les **intergiciels** s'exécutent dans l'ordre : sécurité HTTPS, CSP, session, CSRF, authentification, messages, protection contre l'intégration en cadre, en-têtes complémentaires, mode actif, rappels.
3. `config/urls.py` trouve la **route** et appelle la **vue**.
4. Les **décorateurs** de la vue vérifient les droits (`@member_required`), la méthode (`@require_POST`) et la cadence (`@rate_limit`).
5. Le **formulaire** valide la saisie.
6. Le **service** applique la règle métier dans une **transaction**, en verrouillant les lignes concernées.
7. La vue répond : page complète, fragment pour une fenêtre, ou JSON pour le JavaScript.

## Inventaire des modules par application

Le tableau ci-dessous est **généré à partir du code** : pour chaque fichier, sa taille et son rôle (tiré de sa documentation interne, ou de son rôle Django standard).

<!-- auto:modules:start -->

### `apps/accounts`

*12 modules · 4 fichiers de tests · 47 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 44 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `athlete.py` | 96 | Données de l'espace athlète : suivi des commandes boutique, communautés et forfaits en cours. |
| `backends.py` | 26 | Authentification par pseudo ou par e-mail |
| `decorators.py` | 57 | Décorateurs de contrôle d'accès des vues |
| `forms.py` | 172 | Formulaires : champs, validation et messages d'erreur |
| `lockout.py` | 59 | Verrouillage de connexion après plusieurs échecs (RG02). |
| `models.py` | 121 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `password_reset.py` | 94 | « Mot de passe oublié » : le membre saisit son adresse e-mail, reçoit un lien valable 2 heures, choisit un nouveau mot de passe, puis se connecte. |
| `referral.py` | 14 | Génération des codes de parrainage (8 caractères, sans caractères ambigus). |
| `urls.py` | 16 | Routes de l'application (adresse → vue) |
| `views.py` | 224 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/backoffice`

*14 modules · 5 fichiers de tests · 99 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `actions.py` | 175 | Actions métier du back-office. |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `changes.py` | 44 | Différences avant / après une modification, pour le journal d'audit. |
| `deletion.py` | 87 | Suppression depuis le back-office. |
| `display.py` | 155 | Mise en forme des valeurs dans les listes et les fiches du back-office. |
| `forms.py` | 445 | Formulaires du back-office, construits à partir du registre des sections. |
| `insights.py` | 382 | Statistiques 360° du back-office : finances, membres, coachs, terrains, boutique, communautés et événements, qualité et contenus du site. |
| `overview.py` | 277 | Chiffres du back-office : vue d'ensemble, liste « À traiter », pilotage de la plateforme (séries quotidiennes) et file de modération. |
| `registry.py` | 236 | Registre des sections du back-office (cahier des charges 11.3). |
| `sections.py` | 735 | Les 32 sections du back-office : les 29 du cahier des charges (11.3), plus « Événements à l'accueil », « Cotisations d'équipe » et « Auteurs (Découvrir Mitrun) », dans l'ordre du menu. |
| `stats.py` | 834 | Statistiques du back-office, rubrique par rubrique : utilisateurs et comptes, communauté, événements, coachs et réservations, espaces sportifs, boutique et finances. |
| `templatetags/backoffice_tags.py` | 86 | Menu latéral du back-office (sections groupées et compteurs « À traiter »). |
| `urls.py` | 38 | Routes de l'application (adresse → vue) |
| `views.py` | 882 | Back-office de l'équipe ( /back-office/ ), réservé aux membres is_staff. |

### `apps/bookings`

*7 modules · 2 fichiers de tests · 35 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 12 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 17 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `models.py` | 144 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 383 | Réservations d'espaces (cahier des charges 6.3, RG07) : - pas de chevauchement sur un même espace ; - prix = prix à l'heure × durée ; - paiement simulé, puis confirmation ou refus motivé du gestionnaire ; -… |
| `team.py` | 303 | Cotisation d'équipe (paiement collectif d'une réservation). |
| `urls.py` | 16 | Routes de l'application (adresse → vue) |
| `views.py` | 209 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/communities`

*7 modules · 1 fichiers de tests · 8 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 18 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `forms.py` | 81 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 99 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 159 | Communautés (cahier des charges 8.1) : - publique : on rejoint en un clic ; privée : demande validée par le créateur ou un modérateur ; - rôles : créateur (un seul, ne peut pas quitter), modérateurs, membres ; - le… |
| `urls.py` | 18 | Routes de l'application (adresse → vue) |
| `views.py` | 205 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/core`

*33 modules · 12 fichiers de tests · 89 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 53 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 11 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `assets.py` | 159 | Visuels du site, bannières de page et modes d'affichage des images, modifiables sans code. |
| `audit.py` | 31 | Écriture dans le journal d'audit. |
| `constants.py` | 38 | Listes de référence partagées par toutes les applications. |
| `context_processors.py` | 39 | Variables ajoutées à tous les gabarits |
| `demo.py` | 445 | Données de démonstration de MITRUN (cahier des charges 17.2). |
| `forms.py` | 70 | Formulaires : champs, validation et messages d'erreur |
| `home.py` | 134 | Contenu des sections de l'accueil (cahier des charges 4.2) et de la page À propos (4.3). |
| `http.py` | 18 | Petits utilitaires HTTP partagés par toutes les applications. |
| `icons.py` | 74 | Jeu d'icônes SVG de MITRUN (grille 24 × 24, trait de 1,8 px, couleur courante). |
| `image_history.py` | 153 | Historique des images des contenus (couverture d'un événement, photo d'un produit, bannière de page…), sur le modèle de la médiathèque des visuels du site : - remplacer une image ne supprime jamais l'ancienne : elle… |
| `images.py` | 58 | Normalisation des photos envoyées : orientation corrigée, recadrage au bon format (au cas où le recadrage du navigateur aurait été contourné), redimensionnement et réencodage en JPEG. |
| `management/commands/mitrun_demo.py` | 46 | python manage.py mitrun_demo [--mot-de-passe MOTDEPASSE] [--force] Charge les données de démonstration (comptes, pros validés, offres, boutique, événements, paiements simulés, réseau social, communautés, modération). |
| `management/commands/mitrun_rappels.py` | 48 | Commande planifiable (cron, planificateur de tâches Windows) : python manage.py mitrun_rappels 1. |
| `media.py` | 114 | Durée d'une vidéo envoyée, lue directement dans le conteneur, sans outil externe : - MP4 / MOV : boîte « mvhd » de la boîte « moov » (échelle de temps et durée) ; - WebM : élément « Info » (TimecodeScale et Duration). |
| `media_catalog.py` | 127 | Catalogue de toutes les images du site, classées par page et par section. |
| `middleware.py` | 49 | Intergiciel exécuté à chaque requête |
| `modal.py` | 34 | Réponse d'une vue « fenêtre » : fragment pour la fenêtre commune, page complète sinon. |
| `models.py` | 404 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `money.py` | 17 | Montants en francs CFA (XAF) : décimaux arrondis à l'unité. |
| `navigation.py` | 54 | Navigation du site. |
| `phone.py` | 31 | Numéros Mobile Money camerounais : 9 chiffres commençant par 6 (indicatif +237 facultatif). |
| `qrcode.py` | 371 | Générateur de QR codes intégré (norme ISO/IEC 18004), sans dépendance. |
| `ratelimit.py` | 77 | Limitation du nombre de requêtes (connexion, inscription, contact, recherche, chat, stories, paiements). |
| `reminders.py` | 179 | Rappels automatiques (cahier des charges 9.3, RG18). |
| `search.py` | 161 | Recherche globale (cahier des charges 9.4) : une seule saisie cherche dans les coachs, espaces, produits, forfaits, communautés, événements, membres et publications. |
| `security.py` | 45 | Fonctions de sécurité : adresse IP du client et redirections sûres. |
| `storage.py` | 24 | Fichiers statiques en développement : chaque adresse produite par {% static %} reçoit la date de modification du fichier (?v=1764470967). |
| `templatetags/mitrun_tags.py` | 262 | Balises et filtres de gabarit |
| `urls.py` | 15 | Routes de l'application (adresse → vue) |
| `validators.py` | 173 | Contrôle du vrai contenu des fichiers envoyés. |
| `views.py` | 223 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/events`

*7 modules · 2 fichiers de tests · 28 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 26 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 21 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `forms.py` | 103 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 214 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 346 | Événements (cahier des charges 9.1) : - seuls les événements publiés et à venir acceptent des inscriptions, dans la limite des places ; - inscription gratuite : confirmée tout de suite ; payante : confirmée au… |
| `urls.py` | 20 | Routes de l'application (adresse → vue) |
| `views.py` | 240 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/facilities`

*6 modules · 1 fichiers de tests · 9 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 11 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `forms.py` | 117 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 79 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `urls.py` | 15 | Routes de l'application (adresse → vue) |
| `views.py` | 159 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/finance`

*12 modules · 1 fichiers de tests · 38 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 66 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 21 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `commission.py` | 57 | Commission de MITRUN (RG11) : 5 % du brut, arrondi à l'unité, prélevé sur chaque transaction d'un pro après sa période de démarrage offert : - boutique : 10 premières ventes ; - coach : tant que son profil n'a pas… |
| `forms.py` | 59 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 261 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `options.py` | 211 | Options payantes des pros : - Booster (RG13) : 2 500 XAF / 30 jours, activé au paiement, ajouté à la suite du Booster en cours ; - badge Vérifié (RG14) : 1 250 XAF / 30 jours, contrôlé à la main par l'équipe, une… |
| `receipts.py` | 66 | Grand livre et reçus numérotés MIT-AAAA-000123. |
| `receivers.py` | 66 | Suites d'un paiement réussi, déclenchées une seule fois par le signal payment_succeeded (cahier des charges, 10.1) : écriture au grand livre, reçu, activation de ce qui a été payé, récompense de parrainage,… |
| `referral.py` | 126 | Parrainage (RG15) : à la première transaction réussie du filleul, le parrain reçoit 2 % de son montant, plafonné à 50 000 XAF, une seule fois par filleul. |
| `urls.py` | 19 | Routes de l'application (adresse → vue) |
| `views.py` | 231 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |
| `visits.py` | 36 | Visites uniques des profils de coach et des espaces (franchise de démarrage, RG12). |

### `apps/marketplace`

*9 modules · 1 fichiers de tests · 34 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 55 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 21 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `categories.py` | 52 | Les 46 catégories de la boutique (cahier des charges, section 7). |
| `context_processors.py` | 9 | Variables ajoutées à tous les gabarits |
| `forms.py` | 192 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 258 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 455 | Boutique, panier et commandes (cahier des charges 7, RG08, RG09, RG11) : - un produit n'est achetable que s'il est visible, en stock, et vendu par une boutique ouverte dont le vendeur est actif ; on n'achète pas chez… |
| `urls.py` | 34 | Routes de l'application (adresse → vue) |
| `views.py` | 480 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/messaging`

*9 modules · 1 fichiers de tests · 14 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 25 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `context_processors.py` | 9 | Variables ajoutées à tous les gabarits |
| `forms.py` | 60 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 127 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 263 | Messagerie privée et de groupe (cahier des charges 8.2, RG06) : - discussion privée unique par paire de membres ; chat de groupe par communauté ; - texte, photo (5 Mo), vidéo (30 Mo), PDF (10 Mo), message vocal (2… |
| `templatetags/messaging_tags.py` | 54 | Balises et filtres de gabarit |
| `urls.py` | 18 | Routes de l'application (adresse → vue) |
| `views.py` | 239 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/notifications`

*7 modules · 1 fichiers de tests · 8 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 11 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `context_processors.py` | 8 | Variables ajoutées à tous les gabarits |
| `models.py` | 71 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 50 | Envoi et lecture des notifications internes. |
| `urls.py` | 12 | Routes de l'application (adresse → vue) |
| `views.py` | 46 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/offers`

*7 modules · 1 fichiers de tests · 22 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 19 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 21 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `forms.py` | 109 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 121 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 185 | Offres et souscriptions (cahier des charges 6.4, RG10) : - prix minimum 100 XAF, offre proposée ou retirée en un clic ; - un pro ne souscrit pas à sa propre offre ; - au paiement, la souscription s'active… |
| `urls.py` | 17 | Routes de l'application (adresse → vue) |
| `views.py` | 170 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/payments`

*9 modules · 1 fichiers de tests · 15 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 22 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `forms.py` | 54 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 107 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `registry.py` | 27 | Ce qui est activé par un paiement selon son objet. |
| `services.py` | 174 | Parcours de paiement (simulé) : 1. |
| `signals.py` | 12 | Signaux émis par les paiements. |
| `urls.py` | 11 | Routes de l'application (adresse → vue) |
| `views.py` | 100 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/posts`

*9 modules · 2 fichiers de tests · 48 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 33 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `forms.py` | 221 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 232 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `ranking.py` | 109 | Algorithme du fil « Pour toi » (cahier des charges 5.4) : score = affinité × engagement × fraîcheur × qualité × mise en avant - affinité : abonnement à l'auteur, j'aime et commentaires passés sur ses publications (90… |
| `services.py` | 582 | Publications, fil, commentaires et stories (cahier des charges 5.3 et 5.4, RG04, RG05). |
| `templatetags/posts_tags.py` | 43 | Balises et filtres de gabarit |
| `urls.py` | 27 | Routes de l'application (adresse → vue) |
| `views.py` | 417 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/pro_space`

*6 modules · 2 fichiers de tests · 17 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `health.py` | 115 | Santé de l'activité (cahier des charges 11.2) : score sur 100 et conseils, en comparant les 30 derniers jours aux 30 précédents (abonnés, publications, et selon le métier : commandes, réservations, souscriptions ou… |
| `panels.py` | 196 | Panneau « métier » de l'espace pro, selon le rôle actif (coach, gestionnaire d'espace, vendeur, organisateur). |
| `stats.py` | 258 | Statistiques de l'espace pro (cahier des charges 11.2) : indicateurs des 30 derniers jours comparés aux 30 précédents, séries quotidiennes pour les graphiques, calendrier d'activité sur 12 semaines, revenus et… |
| `urls.py` | 13 | Routes de l'application (adresse → vue) |
| `views.py` | 171 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/professional_profiles`

*10 modules · 2 fichiers de tests · 42 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 49 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `context_processors.py` | 9 | Variables ajoutées à tous les gabarits |
| `decorators.py` | 26 | Décorateurs de contrôle d'accès des vues |
| `forms.py` | 304 | Formulaires : champs, validation et messages d'erreur |
| `middleware.py` | 19 | Intergiciel exécuté à chaque requête |
| `models.py` | 278 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 234 | Logique métier des activités professionnelles : demandes, validation par l'équipe, activités validées et changement de compte (mode actif). |
| `urls.py` | 13 | Routes de l'application (adresse → vue) |
| `views.py` | 127 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/profiles`

*8 modules · 3 fichiers de tests · 21 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 18 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 11 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `forms.py` | 109 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 83 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 79 | Logique métier des profils : abonnements et compteurs. |
| `signals.py` | 20 | Signaux (réactions automatiques à un événement) |
| `urls.py` | 15 | Routes de l'application (adresse → vue) |
| `views.py` | 240 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/reports`

*7 modules · 0 fichiers de tests · 0 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 33 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `forms.py` | 18 | Formulaires : champs, validation et messages d'erreur |
| `models.py` | 74 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 95 | Signalements (cahier des charges 5.4 et 12) : un membre signale une publication, un commentaire, une story ou un membre ; l'équipe est prévenue, puis masque le contenu ou classe le signalement sans suite. |
| `urls.py` | 9 | Routes de l'application (adresse → vue) |
| `views.py` | 51 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |

### `apps/reviews`

*6 modules · 1 fichiers de tests · 13 tests*

| Fichier | Lignes | Rôle |
|---|--:|---|
| `admin.py` | 12 | Déclaration des modèles dans l'administration Django |
| `apps.py` | 8 | Configuration de l'application (nom, branchement des signaux et des paiements au démarrage) |
| `models.py` | 39 | Modèles de données (tables, champs, contraintes, méthodes utiles) |
| `services.py` | 82 | Avis et notes : moyenne, répartition, dépôt d'un avis (un par membre et par objet). |
| `urls.py` | 11 | Routes de l'application (adresse → vue) |
| `views.py` | 95 | Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON |


<!-- auto:modules:end -->

## Description fonctionnelle des modèles

Le **dictionnaire de données complet** (chaque champ de chaque table, son type, sa description et ses contraintes) figure en **annexe A**. Le tableau suivant résume le rôle de chacun des 60 modèles.

| Application | Modèle | Rôle |
|---|---|---|
| `accounts` | `User` | Membre MITRUN : pseudo, e-mail unique, téléphone, **mode actif**, code de parrainage, parrain, acceptation des conditions |
| | `LoginThrottle` | Compteur d'échecs de connexion par identifiant, pour le verrouillage temporaire |
| `profiles` | `Profile` | Profil public : nom affiché, photo, bannière, bio, ville, pays, site web |
| | `Follow` | Abonnement d'un membre à un autre (paire unique) |
| `professional_profiles` | `ProfessionalApplication` | Demande d'activité pro, avec statut et décision de l'équipe ; un coach choisit de 1 à 5 disciplines (la première est la principale) |
| | `CoachProfile`, `FacilityManagerProfile`, `SellerProfile`, `OrganizerProfile` | Profils pro validés ; ils partagent les champs du modèle abstrait `ProProfileBase` |
| `notifications` | `Notification` | Notification interne : type, texte, lien, lue ou non |
| `payments` | `Payment` | Paiement générique : payeur, bénéficiaire, objet (lien générique), montant, moyen, statut, dates, remboursement |
| `finance` | `PlatformSettings` | Paramètres économiques (une seule ligne) : commission, franchises, prix, parrainage |
| | `LedgerEntry` | Grand livre : une écriture par paiement réussi (brut, commission, net) |
| | `Receipt` | Reçu numéroté MIT-AAAA-NNNNNN avec code de vérification |
| | `ProClick` | Visite unique d'un profil de coach ou d'un espace (franchise de démarrage) |
| | `BoostSubscription` | Période de Booster achetée |
| | `VerificationRequest` | Demande de badge Vérifié, paiement et décision |
| | `ReferralReward` | Récompense de parrainage (une par filleul) |
| `facilities` | `Facility` | Espace sportif : type, adresse, capacité, prix à l'heure, horaires, statut |
| `bookings` | `Booking` | Réservation d'un créneau : espace, client, début, fin, durée, prix, statut, paiement |
| | `TeamCollection` | Cotisation d'équipe : capitaine, nombre de participants (2 à 30), jeton d'invitation, date limite, statut (en cours, complète, expirée, annulée) ; chaque part est un `Payment` ordinaire |
| `reviews` | `Review` | Avis noté sur un coach ou un espace |
| `offers` | `Offer` | Offre pro : forfait de séances, abonnement mensuel ou package |
| | `OfferPurchase` | Souscription : séances restantes, validité, statut, paiement |
| `marketplace` | `Category`, `Shop`, `Product`, `ProductImage` | Catalogue : 46 catégories, boutiques, produits avec stock et photos |
| | `CartItem` | Ligne de panier |
| | `Order`, `OrderItem` | Commande par boutique et ses lignes, avec le cycle de livraison |
| `posts` | `Post`, `PostMedia` | Publication et ses photos ou vidéos |
| | `PostLike`, `Comment`, `CommentLike` | J'aime, commentaires (avec réponses) et j'aime de commentaires |
| | `Story`, `StoryView`, `StoryReaction` | Stories de 24 heures (avec textes et emojis posés, champ JSON `overlays`), vues et réactions |
| `reports` | `Report`, `ReportModerationHistory` | Signalement d'un contenu et historique des décisions |
| `communities` | `Community`, `CommunityMembership` | Communauté et adhésion d'un membre (rôle, statut) |
| `messaging` | `Conversation`, `ConversationMember`, `Message` | Discussion privée ou de groupe, participants, messages (texte, photo, vocal, fichier) |
| `events` | `SportEvent`, `EventRegistration` | Événement et inscription d'un membre |
| | `FeaturedEvent` | Événement placé par l'équipe dans la section « Événements » de l'accueil pour une période donnée (4 emplacements) |
| `core` | `AuditLog` | Journal d'audit : qui, quoi, quand, anciennes et nouvelles valeurs |
| | `ReminderLog` | Trace des rappels envoyés (un seul envoi par rappel) |
| | `SiteAsset`, `SiteBanner`, `FeaturedItem` | Visuels du site (fichier vide = image d'origine, mode d'affichage, dernier changement annulable), bannières de pages, éléments « À la une » |
| | `SiteAssetVersion` | Historique des fichiers envoyés pour un visuel du site ; jamais supprimé automatiquement (seule une ancienne version peut être effacée à la main, jamais celle en ligne ni celle d'« Annuler ») |
| | `ImageDisplay` | Mode d'affichage « Couleur » ou « Noir et blanc » d'une image de n'importe quel élément (modèle, numéro, champ) |
| | `ImageSlot`, `ImageVersion` | Historique des images des contenus (couverture, photo de produit, bannière…) : image d'origine notée, versions envoyées |
| | `AboutAuthor` | Auteur présenté sur la page « Découvrir Mitrun » : prénom, nom, rôle, description, photo, ordre, affiché |
| | `ContactMessage` | Message reçu par le formulaire de contact |

## Logique métier isolée : les services

| Module | Fonctions et règles principales |
|---|---|
| `payments/services.py` | `create_payment()` crée un paiement en attente ; `choose_method()` enregistre le moyen choisi ; `complete_payment()` applique le résultat de la passerelle. Le signal `payment_succeeded` n'est émis **qu'une fois**, dans la même transaction que le changement de statut (RG16) |
| `payments/registry.py` | Chaque application déclare au démarrage ce que débloque un paiement de son type (commande, réservation, inscription, souscription, Booster, Vérifié, part de cotisation d'équipe) : le module de paiement reste générique |
| `finance/receivers.py` | Suites d'un paiement réussi : écriture au grand livre, reçu, commission, récompense de parrainage, notifications |
| `finance/commission.py` | Commission de 5 %, arrondie à l'unité, appliquée après la période de démarrage offert (RG11) |
| `finance/visits.py` | Compte les visites uniques des profils de coach et des espaces (franchise, RG12) |
| `finance/options.py` | Booster (cumulable, RG13) et badge Vérifié (remboursé en cas de refus, RG14) |
| `finance/referral.py` | Parrainage : 2 % de la première transaction du filleul, plafonné à 50 000 XAF, une fois par filleul (RG15) |
| `finance/receipts.py` | Numérotation des reçus MIT-AAAA-NNNNNN et code de vérification |
| `bookings/services.py` | Créneaux libres, pas de chevauchement, prix = tarif × durée, confirmation ou refus motivé, annulation gratuite jusqu'à 24 h avec remboursement (RG07) |
| `bookings/team.py` | Cotisation d'équipe : créneau bloqué jusqu'à la date limite, part réservée 15 minutes pendant le paiement (le total ne peut jamais être dépassé), paiement tardif ou en trop remboursé automatiquement, réservation réglée quand la somme est atteinte, remboursement de tous et créneau libéré à l'échéance |
| `offers/services.py` | Prix minimum 100 XAF, offre proposée ou retirée, souscription ajoutée à la suite d'une souscription active, décompte des séances (RG10) |
| `marketplace/services.py` | Achetable seulement si visible, en stock et vendu par un vendeur actif ; stock réservé à la commande et rendu à l'annulation ; expédition, livraison, remboursement (RG08, RG09) |
| `events/services.py` | Inscriptions dans la limite des places, événements publiés et à venir uniquement ; annulation avec remboursement de tous les inscrits ; sélection de l'accueil (mises en avant de l'équipe, puis Boostés, puis les plus proches) |
| `posts/services.py` | Publications, fil, commentaires, j'aime, partages, stories (RG04, RG05) |
| `posts/ranking.py` | Fil « Pour toi » : score = affinité × engagement × fraîcheur × qualité × mise en avant, avec diversité des auteurs |
| `messaging/services.py` | Discussion privée unique par paire de membres, chat de groupe par communauté, modification d'un message pendant 60 s (RG06) |
| `communities/services.py` | Communauté publique (adhésion en un clic) ou privée (demande validée), rôles créateur, modérateur, membre |
| `reports/services.py` | Signalement d'un contenu, notification de l'équipe, décision (classer ou masquer) et historique |
| `reviews/services.py` | Un avis par membre et par objet, moyenne et répartition des notes |
| `professional_profiles/services.py` | Demandes pro, validation par l'équipe, activités validées, changement de mode actif |
| `profiles/services.py` | Abonnements et compteurs |
| `notifications/services.py` | Envoi et lecture des notifications |
| `pro_space/stats.py`, `health.py`, `panels.py` | Indicateurs des 30 derniers jours comparés aux 30 précédents, note de santé sur 100, panneau par métier (lecture seule) |
| `backoffice/actions.py`, `insights.py`, `overview.py` | Décisions de l'équipe via les mêmes services que le site ; statistiques 360° et séries du pilotage |
| `backoffice/stats.py` | Statistiques par rubrique (jour, semaine, mois, année), données réelles uniquement, export CSV ; lecture seule |
| `core/assets.py`, `media_catalog.py`, `image_history.py` | Visuels du site et modes d'affichage (en cache) ; catalogue de toutes les images par page et par section ; historique des images des contenus (remplacer, annuler, restaurer l'original ; un remplacement ne supprime jamais l'ancien fichier) |
| `core/reminders.py`, `search.py` | Rappels automatiques (envoyés une seule fois, RG18) ; recherche globale dans 8 types de contenus |

## Contrôleurs, vues et formulaires

### Conventions des vues

| Mécanisme | Où | Effet |
|---|---|---|
| `@member_required` | `accounts/decorators.py` (76 vues) | Réservé aux membres connectés ; un visiteur est envoyé vers la fenêtre de connexion puis ramené sur sa page (réponse JSON 401 pour un appel AJAX) |
| `@staff_required` | `accounts/decorators.py` (18 vues) | Réservé à l'équipe ; un membre ordinaire reçoit une erreur 403 |
| Décorateurs pro | `professional_profiles/decorators.py` | Réservé à un membre ayant l'activité pro concernée |
| `@require_POST` | 45 vues | Toute action qui modifie des données n'accepte que POST (avec jeton CSRF) |
| `@rate_limit("…")` | `core/ratelimit.py` (19 vues) | Limite le nombre d'actions par période (voir chapitre 5) |
| Réponse « fenêtre » | `core/modal.py` | Une même vue renvoie un fragment pour la fenêtre commune, ou une page complète si on l'ouvre directement |
| Réponse JSON | vues AJAX | `{redirect, message, level, reload}` : le JavaScript affiche un toast ou recharge la page |

### Conventions des formulaires

- **Champ piège** (`HoneypotFormMixin` et `{% honeypot form %}`) : un champ invisible qu'un humain ne remplit jamais ; s'il est rempli, l'envoi est rejeté (robots).
- **Fichiers** : chaque champ de fichier passe par `inspect_upload()` ou un validateur (`validate_image`, `validate_video`, `validate_audio`, `validate_pdf`).
- **Messages d'erreur** en français, affichés sous chaque champ par la balise `{% field %}`.
- **Montants** en XAF : entiers, arrondis à l'unité (`core/money.py`).
- **Téléphones** Mobile Money : 9 chiffres commençant par 6, indicatif +237 facultatif (`core/phone.py`).

## Mécanismes globaux

### Intergiciels (middleware), dans l'ordre d'exécution

| Ordre | Intergiciel | Rôle |
|:-:|---|---|
| 1 | `SecurityMiddleware` | Redirection HTTPS, HSTS, en-têtes `nosniff`, `Referrer-Policy`, `Cross-Origin-Opener-Policy` |
| 2 | `ContentSecurityPolicyMiddleware` | En-tête CSP avec un jeton (nonce) unique par page |
| 3 | `SessionMiddleware` | Session du membre |
| 4 | `CommonMiddleware` | Normalisation des adresses |
| 5 | `CsrfViewMiddleware` | Vérification du jeton CSRF sur toute requête qui modifie des données |
| 6 | `AuthenticationMiddleware` | Membre connecté disponible dans `request.user` |
| 7 | `MessageMiddleware` | Messages de confirmation |
| 8 | `XFrameOptionsMiddleware` | Interdiction d'afficher MITRUN dans un cadre (`DENY`) |
| 9 | `core.SecurityHeadersMiddleware` | `Permissions-Policy` (micro autorisé pour le site seulement ; caméra, géolocalisation, paiement navigateur interdits), `Cross-Origin-Resource-Policy` |
| 10 | `professional_profiles.ActiveModeMiddleware` | Si l'activité pro du mode actif a été suspendue, le membre revient à son compte personnel |
| 11 | `core.ReminderMiddleware` | Envoie les rappels dus, au plus une fois toutes les 10 minutes par membre ; un échec n'empêche jamais l'affichage |

### Processeurs de contexte (variables de tous les gabarits)

| Processeur | Variables fournies |
|---|---|
| `core.context_processors.site` | Thème (sombre ou clair, lu dans un cookie), navigation, formulaire de contact du pied de page |
| `professional_profiles.context_processors.account_modes` | Modes disponibles pour le sélecteur de compte |
| `notifications.context_processors.notifications` | Nombre de notifications non lues (pastille de la cloche) |
| `marketplace.context_processors.cart` | Nombre d'articles dans le panier |
| `messaging.context_processors.messages_badge` | Nombre de discussions non lues |

### Balises et filtres de gabarit personnalisés

| Balise / filtre | Fichier | Rôle |
|---|---|---|
| `{% icon "nom" 20 %}` | `core/templatetags/mitrun_tags.py` | Icône SVG du jeu MITRUN (grille 24 × 24) |
| `{{ montant\|xaf }}`, `{{ montant\|amount }}` | idem | « 12 500 XAF » avec espace insécable |
| `{% field form.champ %}` | idem | Champ complet : libellé, saisie, aide, erreurs |
| `{% honeypot form %}` | idem | Champ piège anti-robots |
| `{% stars note %}` | idem | Cinq étoiles accessibles |
| `{% optional_url "app:route" %}` | idem | Lien qui disparaît si la route n'existe pas |
| `{% site_asset %}`, `{% site_banner %}` | idem | Visuels et bannières modifiables depuis le back-office ; sans fichier envoyé, l'image d'origine du catalogue |
| `{{ image\|mono }}`, `{% site_asset_mono "clé" %}` | idem | Ajoute la classe `photo-mono` si l'équipe affiche cette image en noir et blanc (filtre CSS ; le fichier n'est jamais modifié) |
| `{% logo_data_uri %}` | idem | Logo intégré au reçu téléchargé (affiché hors connexion) |
| `{% og_tags %}` | idem | Balises Open Graph : aperçu soigné d'un lien partagé |
| `{% js_importmap %}` | idem | Carte d'import : modules JavaScript versionnés en développement |
| `{% backoffice_nav %}` | `backoffice/templatetags/` | Menu latéral du back-office (9 catégories, liens Statistiques) et compteurs « à traiter » |
| `display_for`, `is_display_field` | idem | Choix « Couleur / Noir et blanc » placé sous chaque champ image des formulaires du back-office |
| `rich_text`, `since` | `posts/templatetags/` | Liens et mentions @ dans les publications ; « il y a 5 min » |
| `day_label`, `short_time`, `clock`, `is_read`, `filesize_fr` | `messaging/templatetags/` | Séparateurs de jours, heures et accusés de lecture du chat |

### Autres mécanismes transverses

| Mécanisme | Fichier | Fonctionnement |
|---|---|---|
| Signaux de paiement | `payments/signals.py` | `payment_succeeded` et `payment_refunded` déclenchent les suites dans la même transaction : si un effet échoue, rien n'est enregistré |
| Journal d'audit | `core/audit.py`, `backoffice/changes.py` | `audit(action, request=…, target=…)` enregistre l'auteur, l'action et les valeurs avant / après |
| Visuels en cache | `core/assets.py` | Lus une fois puis gardés en cache ; le cache est vidé à chaque modification |
| Modes d'affichage des images | `core/assets.py`, `ImageDisplay` | Table générique (modèle, numéro, champ → mode), lue en une requête puis gardée en cache ; un modèle peut fixer son rendu par défaut (`DISPLAY_DEFAULTS`, par exemple la photo d'un auteur en noir et blanc) ; les modes d'un élément supprimé sont effacés |
| Formulaires avec mode d'affichage | `backoffice/forms.py` | Chaque champ image d'une section reçoit automatiquement son choix « Couleur / Noir et blanc » (`<champ>__display`), enregistré et inscrit au journal d'audit avec le reste |
| Navigation | `core/navigation.py` | Liens déclarés par nom de route |
| Recherche globale | `core/search.py` | Une saisie cherche dans les coachs, espaces, produits, forfaits, communautés, événements, membres et publications |
| QR codes | `core/qrcode.py` | Générateur intégré, sans dépendance |
| Images | `core/images.py` | Orientation corrigée, recadrage, redimensionnement, réencodage JPEG ; les métadonnées (EXIF, position GPS) disparaissent ; nom de fichier aléatoire |
| Vidéos | `core/media.py` | Durée lue dans le conteneur MP4, MOV ou WebM (stories de 30 s maximum) |
| Données de démonstration | `core/demo.py` | Jeu complet créé **en passant par les vrais services** (paiements, reçus, commissions) |

## Le front-end

### Feuilles de style

| Fichier | Contenu |
|---|---|
| `tokens.css` | **Jetons de design** : couleurs, espacements, rayons, ombres, durées d'animation (thème sombre par défaut) |
| `theme-light.css` | Redéfinition des jetons pour le thème clair |
| `base.css` | Remise à zéro, typographie, utilitaires |
| `layout.css` | En-tête flottant, pied de page, grilles de mise en page |
| `components.css` | Composants : boutons en pilule, cartes, badges, champs, fenêtres, toasts |
| `dashboards.css` | Tableaux de bord : cartes de chiffres, graphiques, listes |
| `home.css`, `about.css` | Accueil et page « Découvrir Mitrun » |
| `members.css`, `community.css`, `social.css`, `stories.css`, `chat.css` | Comptes, communautés, fil, stories et éditeur de stories, messagerie |
| `places.css`, `offers.css`, `events.css`, `marketplace.css`, `finance.css` | Coachs et espaces, offres, événements, boutique, paiements et reçus |
| `pro_space.css`, `backoffice.css`, `search.css`, `design.css` | Espace pro, back-office (menu à recherche, médiathèque, choix du mode d'affichage, animations), recherche, vitrine du design system |

### Modules JavaScript

| Module | Rôle |
|---|---|
| `app.js` | Point d'entrée : importe et initialise les modules, chargé avec le jeton CSP de la page |
| `http.js` | Requêtes au serveur avec le jeton CSRF (lu dans une balise meta, le cookie étant HttpOnly) |
| `modal.js`, `toast.js`, `nav.js`, `select.js`, `theme.js`, `back.js`, `motion.js` | Fenêtres, messages, menus, listes stylisées accessibles, thème clair / sombre, bouton retour, animations (désactivées si le système demande moins d'animations) |
| `members.js`, `password.js`, `cropper.js`, `contact.js` | Actions réservées aux membres, jauge de mot de passe, recadrage des photos, formulaire de contact |
| `feed.js`, `composer.js`, `stories.js` | Fil infini, j'aime et commentaires, fenêtre de publication, lecteur de stories |
| `story-editor.js`, `story-overlays.js` | Éditeur de stories plein écran (galerie, appareil photo, texte, emojis, recadrage, envoi compressé avec progression) et affichage des textes posés |
| `chat.js`, `notifications.js` | Messagerie (rafraîchie toutes les 2,5 s) et cloche (toutes les 30 s), en pause quand l'onglet est caché |
| `booking.js`, `cart.js`, `checkout.js`, `products.js`, `offer-form.js`, `pro-apply.js`, `disciplines.js` | Réservation de créneaux (et choix « Je paie tout » / « Cotisation d'équipe »), panier, paiement, galerie produit, formulaires adaptatifs, choix ordonné de 5 disciplines au plus |
| `charts.js`, `pro-stats.js`, `backoffice.js` | Graphiques SVG faits maison (dont les barres des statistiques par rubrique), statistiques pro en direct (10 s), back-office (30 s, confirmation des actions sensibles, boutons « en cours », aperçu des images, recherche dans le menu) |
| `carousels.js`, `search.js`, `confetti.js` | Carrousels de l'accueil, recherche pendant la saisie, animation de confettis |
| `event-stack.js`, `pay-ring.js`, `banner-shade.js`, `quick-dock.js` | Cartes d'événements empilées au défilement, anneau de texte 3D de la carte « Paiement », ombre des bannières adaptée à la luminosité de l'image, bouton « + » de l'en-tête |

<div style="page-break-after: always;"></div>

# Catalogue des commandes CLI

Toutes les commandes se lancent depuis la racine du projet, dans PowerShell, après activation de l'environnement virtuel.

## Installation et démarrage

| Commande | Rôle |
|---|---|
| `python -m venv .venv` | Créer l'environnement virtuel |
| `.\.venv\Scripts\Activate.ps1` | Activer l'environnement (Windows) |
| `pip install -r requirements.txt` | Installer Django et Pillow |
| `Copy-Item .env.example .env` | Créer le fichier de configuration |
| `python -c "import secrets; print(secrets.token_urlsafe(50))"` | Générer une clé secrète à copier dans `.env` |
| `python manage.py runserver` | Lancer le serveur de développement sur http://127.0.0.1:8000/ |

## Base de données et migrations

| Commande | Rôle |
|---|---|
| `mysql -u root` puis `CREATE DATABASE mitrun CHARACTER SET utf8mb4 …` | Créer la base MySQL et son utilisateur dédié (voir le guide d'installation) |
| `mysqldump --single-transaction -u mitrun -p mitrun > sauvegarde.sql` | Sauvegarder la base MySQL sans bloquer le site |
| `mysql -u mitrun -p mitrun < sauvegarde.sql` | Restaurer une sauvegarde |
| `python manage.py migrate` | Créer ou mettre à jour toutes les tables |
| `python manage.py makemigrations` | Générer une migration après une modification d'un modèle |
| `python manage.py showmigrations` | Lister les migrations et leur état |
| `python manage.py sqlmigrate bookings 0001` | Afficher le SQL d'une migration |
| `python manage.py dbshell` | Ouvrir la console SQL de la base |
| `python manage.py shell` | Console Python avec le projet chargé |

## Comptes et données

| Commande | Rôle |
|---|---|
| `python manage.py createsuperuser` | Créer un compte d'équipe (super-administrateur) |
| `python manage.py changepassword PSEUDO` | Changer le mot de passe d'un compte |
| `python manage.py mitrun_demo` | Charger les données de démonstration en passant par les vrais services ; refusée hors mode développement |
| `python manage.py mitrun_demo --mot-de-passe MOTDEPASSE` | Choisir un autre mot de passe commun (10 caractères minimum) |
| `python manage.py mitrun_demo --force` | Forcer le chargement hors mode développement (déconseillé) |
| `python manage.py mitrun_rappels` | Rappels et entretien : libère les créneaux, commandes et inscriptions non payées, envoie les rappels dus |
| `python manage.py mitrun_rappels --sans-entretien` | Rappels seulement |

> [!TIP]
> En production, `mitrun_rappels` se planifie **toutes les 10 minutes** (planificateur de tâches Windows, ou `cron` sous Linux). Sans planification, les rappels sont quand même envoyés à la navigation, grâce à `ReminderMiddleware`.

## Contrôles et tests

| Commande | Rôle |
|---|---|
| `python manage.py check` | Vérifier la configuration (résultat attendu : aucun problème) |
| `python manage.py check --deploy` | Vérifier la configuration de production (HTTPS, cookies, HSTS) |
| `python manage.py test` | Lancer les 587 tests automatiques (environ 1 minute sous MySQL) |
| `python manage.py test apps.bookings` | Lancer les tests d'une seule application |
| `python manage.py test apps.finance.tests.test_commission` | Lancer un seul fichier de tests |
| `python manage.py test --parallel 1 -v 2` | Tests en série avec le détail de chaque test |
| `python manage.py test --keepdb` | Réutiliser la base de test pour gagner du temps |

## Fichiers statiques et production

| Commande | Rôle |
|---|---|
| `python manage.py collectstatic` | Rassembler les fichiers statiques dans `staticfiles/` pour le serveur de production |
| `python manage.py findstatic css/tokens.css` | Trouver d'où vient un fichier statique |
| `python manage.py clearsessions` | Supprimer les sessions expirées |

## Outils du pack de soutenance

| Commande | Rôle |
|---|---|
| `python docs/soutenance/_outils/build_pdf.py <livrable.md>` | Mettre en page un livrable en PDF (sommaire numéroté automatiquement) |
| `python docs/soutenance/_outils/captures.py` | Refaire les captures d'écran du guide (serveur lancé) |
| `python docs/soutenance/_outils/inventaire.py <dossier.md>` | Régénérer l'inventaire des modules et le dictionnaire de données |

## Gestion de versions (Git)

| Commande | Rôle |
|---|---|
| `git status` | Voir les fichiers modifiés |
| `git add -A` puis `git commit -m "message"` | Enregistrer une version |
| `git push` | Envoyer les versions sur le dépôt GitLab |
| `git log --oneline` | Historique des versions |

> [!WARNING]
> Le fichier `.gitignore` exclut `.env`, `db.sqlite3`, `media/`, `.venv/` et les archives : **aucun secret ni donnée de membre n'est envoyé sur GitLab**.

<div style="page-break-after: always;"></div>

# Sécurité et performances

## Protection CSRF

- Le **`CsrfViewMiddleware`** vérifie un jeton secret sur **toute requête qui modifie des données** (POST). Les 45 vues d'action sont protégées par `@require_POST`.
- Chaque formulaire contient `{% csrf_token %}`. Les appels **AJAX** envoient le jeton dans l'en-tête `X-CSRFToken` : `http.js` le lit dans une balise `<meta>`, car le cookie CSRF est **HttpOnly** (illisible par un script).
- Cookies : `CSRF_COOKIE_HTTPONLY`, `SameSite=Lax`, et `Secure` en production. `CSRF_TRUSTED_ORIGINS` est renseigné depuis `.env`.

## Politique de sécurité du contenu (CSP) et en-têtes

| En-tête | Valeur dans MITRUN | Protection |
|---|---|---|
| `Content-Security-Policy` | Scripts et styles du site uniquement, avec **jeton unique par page** ; `object-src 'none'`, `frame-ancestors 'none'`, `form-action 'self'` | Empêche l'exécution d'un script injecté (XSS) |
| `X-Frame-Options` | `DENY` | Empêche d'afficher MITRUN dans un cadre piégé (clickjacking) |
| `X-Content-Type-Options` | `nosniff` | Le navigateur ne devine pas le type d'un fichier |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Ne transmet pas les adresses complètes aux autres sites |
| `Cross-Origin-Opener-Policy` / `Resource-Policy` | `same-origin` | Isole la page des autres sites |
| `Permissions-Policy` | Micro autorisé pour le site seul ; caméra, géolocalisation, capteurs, paiement navigateur et USB interdits | Limite l'accès aux fonctions sensibles |
| `Strict-Transport-Security` | 1 an, sous-domaines inclus (en production) | Impose HTTPS |

Conséquence de la CSP : **aucun attribut `style="…"` ni `onclick="…"`** dans les gabarits. Les largeurs dynamiques passent par des attributs `data-*`, et le JavaScript est chargé avec le jeton de la page.

## Authentification et autorisations

| Mesure | Détail |
|---|---|
| Mots de passe | Hachage par Django (PBKDF2) ; 8 caractères minimum ; refus des mots de passe courants, numériques ou proches du pseudo |
| Verrouillage | 5 échecs → compte bloqué 15 minutes (`accounts/lockout.py`, RG02) |
| Mot de passe oublié | Lien à usage unique valable 2 heures ; même réponse que l'adresse existe ou non (on ne révèle pas les comptes) ; verrouillages levés et action inscrite au journal d'audit |
| Sessions | Cookie HttpOnly, `SameSite=Lax`, `Secure` en production, 14 jours |
| Accès aux pages | `@member_required`, `@staff_required`, décorateurs pro ; un membre reçoit 403 sur le back-office |
| Accès aux données | Les services vérifient la **propriété** : un vendeur ne traite que ses commandes, un gestionnaire que ses réservations (« Cette commande ne te concerne pas ») |
| Redirections | `safe_next_url()` refuse toute adresse de retour vers un autre site |
| Adresse IP | `X-Forwarded-For` n'est pris en compte que derrière un proxy de confiance (`MITRUN_BEHIND_PROXY`) |

### Limitation du nombre de requêtes

`core/ratelimit.py` applique une fenêtre fixe stockée dans le cache. Au-delà de la limite, la page 429 s'affiche.

| Action | Limite | Action | Limite |
|---|---|---|---|
| Connexion | 10 / minute | Paiements | 20 / minute |
| Inscription | 10 / heure | Panier | 60 / minute |
| Mot de passe oublié | 5 / heure | Commandes | 20 / minute |
| Contact | 5 / heure | Publications | 20 / heure |
| Recherche | 60 / minute | Commentaires | 30 / 5 minutes |
| Chat | 120 / minute | J'aime | 120 / minute |
| Stories | 30 / heure | Signalements | 10 / heure |

## Validation des fichiers envoyés

Un fichier piégé (un script renommé en `.jpg`) est l'une des attaques les plus courantes. MITRUN ne se fie **ni à l'extension ni au type annoncé par le navigateur** :

1. `inspect_upload()` (`core/validators.py`) lit les **premiers octets** du fichier (la « signature » binaire) pour reconnaître son vrai format ;
2. l'**extension** doit correspondre au format détecté ;
3. la **taille** est plafonnée selon le type ;
4. une image est **réellement ouverte** par Pillow pour vérifier qu'elle est valide ;
5. les photos sont ensuite **réencodées** en JPEG (`core/images.py`) : orientation corrigée, métadonnées EXIF et position GPS supprimées, nom de fichier aléatoire et non devinable.

| Type | Formats acceptés | Taille maximale |
|---|---|---|
| Image | JPEG, PNG, WebP, GIF | 5 Mo |
| Vidéo | MP4, MOV, WebM (story : 30 s maximum) | 30 Mo |
| Audio (messages vocaux) | WebM, Ogg, MP3, WAV, M4A | 10 Mo |
| Document | PDF | 10 Mo |

## Intégrité des données et de l'argent

| Mécanisme | Utilisation | Garantie |
|---|---|---|
| `transaction.atomic` | 70 blocs | Une opération (paiement, commande, annulation) est enregistrée entièrement ou pas du tout |
| `select_for_update()` | 36 verrous | Deux requêtes simultanées ne peuvent pas acheter le dernier article ou réserver le même créneau |
| Idempotence des paiements | `complete_payment()` | Les effets d'un paiement ne s'appliquent qu'une fois (RG16) |
| `on_delete=PROTECT` | Paiements, réservations, commandes | Un élément lié à un paiement ne peut pas être supprimé |
| Lecture seule | Paiements, grand livre, reçus, journal d'audit | Aucune modification possible depuis le back-office |
| Contraintes d'unicité | Abonnements, avis, adhésions, parrainage… | Impossible de créer un doublon, même en cas de double clic |
| Colonnes calculées (`GeneratedField`) | 4 règles « un seul … ouvert / en attente » (inscription, badge, demande pro, signalement) | MySQL n'accepte pas les index uniques conditionnels : la base calcule une colonne qui vaut le membre tant que la règle s'applique, et vide ensuite ; l'unicité porte sur cette colonne |
| Moteur InnoDB imposé | Toutes les tables MySQL | Transactions, clés étrangères et verrous de ligne, même si le serveur propose MyISAM par défaut |

## Performances

### Requêtes optimisées

| Technique | Occurrences | Effet |
|---|--:|---|
| `select_related()` | 121 | Charge les objets liés (auteur, profil, espace) **dans la même requête SQL** au lieu d'une requête par ligne |
| `prefetch_related()` | 7 | Charge en une seule requête les listes liées (photos d'une publication, lignes d'une commande) |
| `annotate()` avec `Count`, `Sum` | 35 | Calcule les compteurs (abonnés, publications, ventes) **dans la base** plutôt qu'en Python |
| `Exists()` | 15 | Teste une condition (« déjà abonné ? », « badge actif ? ») sans charger les objets |
| `F()` | 18 | Met à jour un stock ou un compteur directement dans la base, sans conflit |
| Index (`db_index`, `Meta.indexes`) | 28 champs indexés, plus des index composés | Accélère les filtres fréquents : statut, dates, publication |
| Pagination (`Paginator`) | 19 listes | Les listes sont découpées en pages ; le fil se charge au fil du défilement |

> [!TIP]
> **Exemple :** sans `select_related`, afficher 20 publications avec leur auteur et sa photo demanderait 41 requêtes SQL (1 pour la liste, puis 2 par publication). En demandant l'auteur et son profil dans la même requête (`select_related`), une seule requête suffit.

### Performances côté navigateur

- **Rendu côté serveur** : la page arrive déjà construite, rapide à afficher sur un smartphone modeste.
- **Aucun framework JavaScript** à télécharger ; les modules ne s'activent que si leur élément est présent dans la page.
- **Images** : chargement différé (`loading="lazy"`), photos réencodées et redimensionnées à l'envoi.
- **Temps réel économe** : chat (2,5 s), cloche (30 s), espace pro (10 s) et back-office (30 s) se mettent **en pause quand l'onglet est caché**.
- **Cache** des visuels du site et des modes d'affichage des images, vidé seulement quand l'équipe en change un.
- **Noir et blanc sans recalcul** : un simple filtre CSS ; aucun fichier n'est retraité ni dupliqué.
- **Fichiers statiques versionnés** : le navigateur peut les garder en cache sans risque d'afficher une version périmée.

## Recommandations pour la mise en production

| Sujet | Recommandation |
|---|---|
| Base de données | **MySQL 8.4** chez l'hébergeur, avec un utilisateur dédié limité à la base `mitrun` et des sauvegardes quotidiennes (`mysqldump --single-transaction`) |
| Cache | Remplacer le cache mémoire par **Redis**, partagé entre les processus (nécessaire pour une limitation des requêtes cohérente) |
| Serveur | Gunicorn ou uWSGI derrière **Nginx**, avec HTTPS ; `MITRUN_DEBUG=0`, `MITRUN_HTTPS=1`, `MITRUN_BEHIND_PROXY=1` |
| Fichiers | `collectstatic` ; médias servis par Nginx ou un stockage objet |
| Paiements | Brancher les API MTN Mobile Money et Orange Money à la place de la passerelle simulée, via `payments/services.py` |
| Tâches | Planifier `mitrun_rappels` toutes les 10 minutes |
| Qualité | Intégration continue GitLab : `check`, `check --deploy` et `test` à chaque envoi |

<div style="page-break-after: always;"></div>

# Annexes

## Annexe A — Dictionnaire de données complet

Généré à partir des modèles Django. Légende des contraintes : **PK** clé primaire ; **→ Modèle** clé étrangère (avec le comportement à la suppression de l'objet visé : *suppr. en cascade*, *protégée* ou *mise à vide*) ; **unique** valeur unique ; **vide possible** champ facultatif en base ; **N valeurs** liste de choix fermée ; **indexé** recherche accélérée.

<!-- auto:dictionnaire:start -->

### Application `accounts`

#### User — table `accounts_user`

*Membre MITRUN.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `password` | Texte court | mot de passe | 128 car. max |
| `last_login` | Date et heure | dernière connexion | vide possible |
| `is_superuser` | Booléen | statut super-utilisateur |  |
| `username` | Texte court | nom d’utilisateur | unique, 150 car. max |
| `first_name` | Texte court | prénom | 150 car. max |
| `last_name` | Texte court | nom | 150 car. max |
| `is_staff` | Booléen | statut équipe |  |
| `is_active` | Booléen | actif |  |
| `date_joined` | Date et heure | date d’inscription |  |
| `email` | Texte court | adresse e-mail | unique, 254 car. max |
| `phone` | Texte court | téléphone | 20 car. max |
| `role` | Texte court | mode actif | 20 car. max, 5 valeurs |
| `referral_code` | Texte court | code de parrainage | unique, 8 car. max |
| `referred_by` | Clé étrangère | parrain | → User (mise à vide), vide possible |
| `terms_accepted_at` | Date et heure | conditions générales acceptées le | vide possible |
| `terms_version` | Texte court | version des conditions acceptées | 20 car. max |
| `groups` | Plusieurs-à-plusieurs | groupes | → Group |
| `user_permissions` | Plusieurs-à-plusieurs | permissions de l’utilisateur | → Permission |

#### LoginThrottle — table `accounts_loginthrottle`

*Échecs de connexion par identifiant (pseudo ou e-mail saisi).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `identifier` | Texte court | identifiant saisi | unique, 254 car. max |
| `failures` | Petit entier ≥ 0 | échecs consécutifs |  |
| `last_failure_at` | Date et heure | dernier échec | vide possible |
| `locked_until` | Date et heure | bloqué jusqu'à | vide possible |

### Application `bookings`

#### Booking — table `bookings_booking`

*Réservation d'un espace sportif sur un créneau horaire.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `facility` | Clé étrangère | espace | → Facility (protégée) |
| `client` | Clé étrangère | client | → User (protégée) |
| `start_at` | Date et heure | début | indexé |
| `end_at` | Date et heure | fin |  |
| `hours` | Petit entier ≥ 0 | durée (heures) |  |
| `price` | Décimal | prix (XAF) |  |
| `status` | Texte court | statut | 10 car. max, 5 valeurs, indexé |
| `payment` | Clé unique (1-1) | paiement | → Payment (protégée), unique, vide possible |
| `paid_at` | Date et heure | payée le | vide possible |
| `note` | Texte court | message au gestionnaire | 300 car. max |
| `manager_message` | Texte court | message du gestionnaire | 300 car. max |
| `cancelled_by` | Texte court | annulée par | 10 car. max, 3 valeurs |
| `cancelled_at` | Date et heure | annulée le | vide possible |
| `confirmed_at` | Date et heure | confirmée le | vide possible |
| `created_at` | Date et heure | créée le |  |

#### TeamCollection — table `bookings_teamcollection`

*Cotisation d'équipe : le capitaine réserve un créneau et ses coéquipiers paient chacun leur part.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `booking` | Clé unique (1-1) | réservation | → Booking (protégée), unique |
| `captain` | Clé étrangère | capitaine | → User (protégée) |
| `participants` | Petit entier ≥ 0 | nombre de participants |  |
| `token` | Texte court | jeton d'invitation | unique, 40 car. max |
| `deadline` | Date et heure | date limite de la collecte | indexé |
| `status` | Texte court | statut | 10 car. max, 4 valeurs, indexé |
| `created_at` | Date et heure | créée le |  |
| `completed_at` | Date et heure | complète le | vide possible |
| `closed_at` | Date et heure | clôturée le | vide possible |

### Application `communities`

#### Community — table `communities_community`

*Communauté (cahier des charges 8.1) : groupe de sport avec son chat.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `name` | Texte court | nom | 80 car. max |
| `slug` | Slug | adresse | unique, 100 car. max |
| `description` | Texte long | description |  |
| `sport` | Texte court | sport | 30 car. max, 17 valeurs |
| `visibility` | Texte court | visibilité | 10 car. max, 2 valeurs |
| `photo` | Fichier | photo |  |
| `banner` | Fichier | bannière |  |
| `creator` | Clé étrangère | créée par | → User (protégée) |
| `is_active` | Booléen | active |  |
| `created_at` | Date et heure | créée le |  |
| `updated_at` | Date et heure | modifiée le |  |

#### CommunityMembership — table `communities_communitymembership`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `community` | Clé étrangère | communauté | → Community (suppr. en cascade) |
| `user` | Clé étrangère | membre | → User (suppr. en cascade) |
| `role` | Texte court | rôle | 10 car. max, 3 valeurs |
| `status` | Texte court | statut | 10 car. max, 2 valeurs, indexé |
| `created_at` | Date et heure | depuis le |  |

*Unicité : community, user.*

### Application `core`

#### AuditLog — table `core_auditlog`

*Journal d'audit : connexions, validations, paiements, actions du back-office.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `actor` | Clé étrangère | auteur | → User (mise à vide), vide possible |
| `action` | Texte court | action | 32 car. max, 13 valeurs, indexé |
| `target_type` | Texte court | type de cible | 100 car. max |
| `target_id` | Texte court | identifiant de la cible | 64 car. max |
| `target_repr` | Texte court | cible | 255 car. max |
| `message` | Texte court | message | 255 car. max |
| `metadata` | JSON | détails |  |
| `ip_address` | Adresse IP | adresse IP | vide possible |
| `user_agent` | Texte court | navigateur | 255 car. max |
| `created_at` | Date et heure | date | indexé |

#### ReminderLog — table `core_reminderlog`

*Trace des rappels envoyés : chaque rappel ne part qu'une fois par membre (RG18).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `user` | Clé étrangère | membre | → User (suppr. en cascade) |
| `kind` | Texte court | rappel | 20 car. max, 5 valeurs |
| `object_key` | Texte court | objet | 80 car. max |
| `sent_at` | Date et heure | envoyé le |  |

*Unicité : user, kind, object_key.*

#### SiteAsset — table `core_siteasset`

*Visuels du site modifiables sans code (logo, image de connexion, visuel de l'accueil, vidéo Booster, photo À propos, images par défaut).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `key` | Texte court | emplacement | unique, 30 car. max, 20 valeurs |
| `file` | Fichier | fichier |  |
| `alt` | Texte court | texte alternatif | 200 car. max |
| `display_mode` | Texte court | mode d'affichage | 5 car. max, 2 valeurs |
| `previous_version` | Clé étrangère | version précédente | → SiteAssetVersion (mise à vide), vide possible |
| `can_undo` | Booléen | changement annulable |  |
| `updated_at` | Date et heure | modifié le |  |

#### SiteAssetVersion — table `core_siteassetversion`

*Médiathèque : chaque fichier envoyé pour un visuel du site est gardé ici.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `asset` | Clé étrangère | visuel | → SiteAsset (suppr. en cascade) |
| `file` | Fichier | fichier |  |
| `alt` | Texte court | texte alternatif | 200 car. max |
| `created_by` | Clé étrangère | envoyé par | → User (mise à vide), vide possible |
| `created_at` | Date et heure | envoyé le |  |

#### ImageDisplay — table `core_imagedisplay`

*Mode d'affichage (couleur ou noir et blanc) choisi par l'équipe pour une image d'un élément du site : photo d'un coach, couverture d'un événement, bannière… Repéré par le modèle, le numéro de l'élément et le nom du…*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `content_type` | Clé étrangère | type d'élément | → ContentType (suppr. en cascade) |
| `object_id` | Grand entier ≥ 0 | numéro de l'élément |  |
| `field_name` | Texte court | champ image | 60 car. max |
| `mode` | Texte court | mode d'affichage | 5 car. max, 2 valeurs |
| `updated_by` | Clé étrangère | modifié par | → User (mise à vide), vide possible |
| `updated_at` | Date et heure | modifié le |  |

*Unicité : content_type, object_id, field_name.*

#### ImageSlot — table `core_imageslot`

*Historique d'une image d'un élément du site (couverture d'un événement, photo d'un produit, bannière de page…) remplacée depuis le back-office.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `content_type` | Clé étrangère | type d'élément | → ContentType (suppr. en cascade) |
| `object_id` | Grand entier ≥ 0 | numéro de l'élément |  |
| `field_name` | Texte court | champ image | 60 car. max |
| `original_name` | Texte court | image d'origine | 255 car. max |
| `previous_name` | Texte court | image précédente | 255 car. max |
| `can_undo` | Booléen | changement annulable |  |
| `updated_at` | Date et heure | modifié le |  |

*Unicité : content_type, object_id, field_name.*

#### ImageVersion — table `core_imageversion`

*Fichier envoyé pour une image d'un élément.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `slot` | Clé étrangère | image | → ImageSlot (suppr. en cascade) |
| `name` | Texte court | fichier | 255 car. max |
| `created_by` | Clé étrangère | envoyé par | → User (mise à vide), vide possible |
| `created_at` | Date et heure | envoyé le |  |

#### SiteBanner — table `core_sitebanner`

*Bannière facultative en tête d'une page de liste (coachs, espaces, boutique…).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `page` | Texte court | page | unique, 20 car. max, 6 valeurs |
| `image` | Fichier | image (3:1) |  |
| `title` | Texte court | titre | 120 car. max |
| `text` | Texte court | texte | 255 car. max |
| `is_active` | Booléen | affichée |  |
| `updated_at` | Date et heure | modifiée le |  |

#### FeaturedItem — table `core_featureditem`

*Élément « À la une » de l'accueil, choisi par l'équipe.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `label` | Texte court | étiquette | 40 car. max |
| `title` | Texte court | titre | 120 car. max |
| `text` | Texte court | texte | 255 car. max |
| `image` | Fichier | image (16:10) |  |
| `url` | Texte court | lien | 300 car. max |
| `position` | Petit entier ≥ 0 | ordre |  |
| `is_active` | Booléen | affiché |  |
| `starts_at` | Date et heure | à partir du | vide possible |
| `ends_at` | Date et heure | jusqu'au | vide possible |
| `created_at` | Date et heure | créé le |  |

#### AboutAuthor — table `core_aboutauthor`

*Carte « Les auteurs » de la page Découvrir Mitrun : photo, nom, rôle et courte présentation.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `first_name` | Texte court | prénom | 60 car. max |
| `last_name` | Texte court | nom | 60 car. max |
| `role` | Texte court | rôle | 120 car. max |
| `bio` | Texte court | présentation | 220 car. max |
| `photo` | Fichier | photo (portrait carré) |  |
| `position` | Petit entier ≥ 0 | ordre |  |
| `is_active` | Booléen | affiché |  |
| `created_at` | Date et heure | créé le |  |

#### ContactMessage — table `core_contactmessage`

*Message envoyé depuis le formulaire de contact (pied de page, page Contact).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `name` | Texte court | nom | 80 car. max |
| `email` | Texte court | e-mail | 254 car. max |
| `phone` | Texte court | téléphone | 20 car. max |
| `subject` | Texte court | objet | 120 car. max |
| `message` | Texte long | message |  |
| `user` | Clé étrangère | membre | → User (mise à vide), vide possible |
| `ip_address` | Adresse IP | adresse IP | vide possible |
| `is_handled` | Booléen | traité |  |
| `created_at` | Date et heure | reçu le |  |

### Application `events`

#### SportEvent — table `events_sportevent`

*Événement (cahier des charges 9.1) : titre, sport, ville, date, description, places, prix éventuel ; brouillon, publié, annulé, terminé.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `organizer` | Clé étrangère | organisateur | → User (protégée) |
| `title` | Texte court | titre | 120 car. max |
| `slug` | Slug | adresse | unique, 140 car. max |
| `sport` | Texte court | sport | 30 car. max, 17 valeurs |
| `city` | Texte court | ville | 80 car. max |
| `venue` | Texte court | lieu | 200 car. max |
| `starts_at` | Date et heure | début | indexé |
| `ends_at` | Date et heure | fin | vide possible |
| `description` | Texte long | description |  |
| `capacity` | Entier ≥ 0 | places |  |
| `price` | Entier ≥ 0 | prix (XAF) |  |
| `cover` | Fichier | photo de couverture |  |
| `status` | Texte court | statut | 10 car. max, 4 valeurs, indexé |
| `cancel_reason` | Texte court | motif d'annulation | 255 car. max |
| `created_at` | Date et heure | créé le |  |
| `updated_at` | Date et heure | modifié le |  |

#### EventRegistration — table `events_eventregistration`

*Inscription d'un membre ; payante, elle est confirmée au paiement (30 minutes pour payer).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `event` | Clé étrangère | événement | → SportEvent (protégée) |
| `member` | Clé étrangère | membre | → User (protégée) |
| `payment` | Clé unique (1-1) | paiement | → Payment (protégée), unique, vide possible |
| `status` | Texte court | statut | 10 car. max, 4 valeurs, indexé |
| `price` | Entier ≥ 0 | prix payé (XAF) |  |
| `cancelled_by` | Texte court | annulée par | 10 car. max, 3 valeurs |
| `created_at` | Date et heure | inscrit le |  |
| `confirmed_at` | Date et heure | confirmée le | vide possible |
| `cancelled_at` | Date et heure | annulée le | vide possible |
| `active_member` | Colonne calculée | membre (inscription active) | calculée par la base, vide hors condition |

*Unicité : event, active_member.*

#### FeaturedEvent — table `events_featuredevent`

*Événement placé à la main par l'équipe dans la section « Événements » de l'accueil, pour une période donnée.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `event` | Clé étrangère | événement | → SportEvent (suppr. en cascade) |
| `position` | Petit entier ≥ 0 | priorité |  |
| `starts_at` | Date et heure | début d'affichage |  |
| `ends_at` | Date et heure | fin d'affichage |  |
| `added_by` | Clé étrangère | ajouté par | → User (mise à vide), vide possible |
| `created_at` | Date et heure | ajouté le |  |

### Application `facilities`

#### Facility — table `facilities_facility`

*Espace sportif proposé à la réservation par un gestionnaire validé.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `manager` | Clé étrangère | gestionnaire | → User (suppr. en cascade) |
| `name` | Texte court | nom | 120 car. max |
| `kind` | Texte court | type | 20 car. max, 11 valeurs |
| `description` | Texte long | description |  |
| `address` | Texte court | adresse | 200 car. max |
| `city` | Texte court | ville | 80 car. max |
| `capacity` | Entier ≥ 0 | capacité (personnes) |  |
| `equipment` | Texte long | équipements |  |
| `phone` | Texte court | téléphone | 20 car. max |
| `hourly_price` | Entier ≥ 0 | prix à l'heure (XAF) |  |
| `opening_hour` | Petit entier ≥ 0 | ouverture |  |
| `closing_hour` | Petit entier ≥ 0 | fermeture |  |
| `cover` | Fichier | photo de couverture |  |
| `status` | Texte court | statut | 10 car. max, 2 valeurs, indexé |
| `created_at` | Date et heure | créé le |  |
| `updated_at` | Date et heure | modifié le |  |

### Application `finance`

#### PlatformSettings — table `finance_platformsettings`

*Paramètres économiques, modifiables sans code par l'équipe.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `commission_rate` | Décimal | commission (%) |  |
| `shop_free_sales` | Entier ≥ 0 | ventes offertes par boutique |  |
| `coach_free_visits` | Entier ≥ 0 | visites offertes par coach |  |
| `facility_free_visits` | Entier ≥ 0 | visites offertes par espace |  |
| `booster_price` | Entier ≥ 0 | prix du Booster (XAF) |  |
| `verified_price` | Entier ≥ 0 | prix du badge Vérifié (XAF) |  |
| `referral_rate` | Décimal | récompense de parrainage (%) |  |
| `referral_cap` | Entier ≥ 0 | plafond du parrainage (XAF) |  |
| `month_days` | Petit entier ≥ 0 | durée d'un mois (jours) |  |
| `about_authors` | Texte long | auteurs (page À propos) |  |
| `about_story` | Texte long | histoire (page À propos) |  |
| `updated_at` | Date et heure | modifié le |  |

#### LedgerEntry — table `finance_ledgerentry`

*Grand livre : une écriture par paiement réussi (brut, commission, net).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `payment` | Clé unique (1-1) | paiement | → Payment (protégée), unique |
| `kind` | Texte court | type | 10 car. max, 2 valeurs |
| `beneficiary` | Clé étrangère | pro | → User (protégée), vide possible |
| `activity` | Texte court | activité | 20 car. max |
| `gross` | Décimal | brut (XAF) |  |
| `commission` | Décimal | commission (XAF) |  |
| `net` | Décimal | net pour le pro (XAF) |  |
| `commission_rate` | Décimal | taux appliqué (%) |  |
| `franchise_applied` | Booléen | démarrage offert appliqué |  |
| `refunded_at` | Date et heure | remboursé le | vide possible |
| `created_at` | Date et heure | date |  |

#### Receipt — table `finance_receipt`

*Reçu numéroté MIT-AAAA-000123, vérifiable publiquement par QR code (RG17).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `number` | Texte court | numéro | unique, 20 car. max |
| `token` | Texte court | jeton de vérification | unique, 32 car. max |
| `payment` | Clé unique (1-1) | paiement | → Payment (protégée), unique |
| `object_label` | Texte court | objet | 200 car. max |
| `amount` | Décimal | montant (XAF) |  |
| `commission` | Décimal | commission (XAF) |  |
| `net` | Décimal | net (XAF) |  |
| `method_label` | Texte court | moyen de paiement | 40 car. max |
| `issued_at` | Date et heure | émis le |  |

#### ProClick — table `finance_proclick`

*Visite unique d'un visiteur sur le profil d'un coach ou sur un espace (RG12).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `kind` | Texte court | type | 10 car. max, 2 valeurs |
| `target_id` | Grand entier ≥ 0 | identifiant visité |  |
| `owner` | Clé étrangère | pro | → User (suppr. en cascade) |
| `visitor_key` | Texte court | visiteur | 80 car. max |
| `created_at` | Date et heure | date |  |

*Unicité : kind, target_id, visitor_key.*

#### BoostSubscription — table `finance_boostsubscription`

*Période de Booster payée (cumulable : elle s'ajoute à la suite de la précédente, RG13).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `user` | Clé étrangère | pro | → User (suppr. en cascade) |
| `payment` | Clé unique (1-1) | paiement | → Payment (protégée), unique |
| `starts_at` | Date et heure | début |  |
| `ends_at` | Date et heure | fin |  |
| `is_cancelled` | Booléen | annulé (remboursé) |  |
| `created_at` | Date et heure | créé le |  |

#### VerificationRequest — table `finance_verificationrequest`

*Demande de badge Vérifié : payée, puis contrôlée à la main par l'équipe (RG14).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `user` | Clé étrangère | pro | → User (suppr. en cascade) |
| `status` | Texte court | statut | 20 car. max, 5 valeurs, indexé |
| `payment` | Clé unique (1-1) | paiement | → Payment (protégée), unique, vide possible |
| `paid_at` | Date et heure | payée le | vide possible |
| `starts_at` | Date et heure | badge actif du | vide possible |
| `ends_at` | Date et heure | badge actif jusqu'au | vide possible |
| `reviewed_by` | Clé étrangère | traitée par | → User (mise à vide), vide possible |
| `reviewed_at` | Date et heure | traitée le | vide possible |
| `decision_message` | Texte long | message de décision |  |
| `created_at` | Date et heure | créée le |  |
| `open_user` | Colonne calculée | pro (demande ouverte) | calculée par la base, vide hors condition |

*Unicité : open_user.*

#### ReferralReward — table `finance_referralreward`

*Récompense de parrainage : 2 % de la première transaction du filleul, plafonnée (RG15).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `sponsor` | Clé étrangère | parrain | → User (suppr. en cascade) |
| `referee` | Clé unique (1-1) | filleul | → User (suppr. en cascade), unique |
| `payment` | Clé étrangère | première transaction | → Payment (protégée) |
| `amount` | Décimal | montant (XAF) |  |
| `status` | Texte court | statut | 10 car. max, 4 valeurs, indexé |
| `payout_method` | Texte court | versement sur | 10 car. max, 2 valeurs |
| `payout_phone` | Texte court | numéro de versement | 20 car. max |
| `payout_reference` | Texte court | référence du versement | 20 car. max |
| `refusal_reason` | Texte court | motif du refus | 255 car. max |
| `requested_at` | Date et heure | demandée le | vide possible |
| `paid_at` | Date et heure | versée le | vide possible |
| `created_at` | Date et heure | créée le |  |

### Application `marketplace`

#### Category — table `marketplace_category`

*Une des 46 catégories de la boutique (RG08).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `name` | Texte court | nom | unique, 80 car. max |
| `slug` | Slug | adresse | unique, 90 car. max |
| `position` | Petit entier ≥ 0 | ordre |  |
| `is_other` | Booléen | catégorie « Autre » |  |

#### Shop — table `marketplace_shop`

*Une boutique par vendeur : nom, description, ville, téléphone, activation.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `owner` | Clé unique (1-1) | vendeur | → User (suppr. en cascade), unique |
| `name` | Texte court | nom de la boutique | 120 car. max |
| `slug` | Slug | adresse | unique, 140 car. max |
| `description` | Texte long | description |  |
| `city` | Texte court | ville | 80 car. max |
| `phone` | Texte court | téléphone | 20 car. max |
| `is_active` | Booléen | boutique ouverte | indexé |
| `created_at` | Date et heure | créée le |  |
| `updated_at` | Date et heure | modifiée le |  |

#### Product — table `marketplace_product`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `shop` | Clé étrangère | boutique | → Shop (suppr. en cascade) |
| `name` | Texte court | nom du produit | 140 car. max |
| `category` | Clé étrangère | catégorie | → Category (protégée) |
| `category_other` | Texte court | précision de la catégorie | 80 car. max |
| `condition` | Texte court | état de l'article | 12 car. max, 5 valeurs |
| `description` | Texte long | description |  |
| `price` | Entier ≥ 0 | prix (XAF) |  |
| `stock` | Entier ≥ 0 | stock |  |
| `photo` | Fichier | photo principale |  |
| `is_visible` | Booléen | visible dans la boutique | indexé |
| `sold_count` | Entier ≥ 0 | vendus |  |
| `created_at` | Date et heure | ajouté le |  |
| `updated_at` | Date et heure | modifié le |  |

#### ProductImage — table `marketplace_productimage`

*Photos supplémentaires d'un produit (8 au maximum), carrées comme la principale.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `product` | Clé étrangère | produit | → Product (suppr. en cascade) |
| `image` | Fichier | photo |  |
| `position` | Petit entier ≥ 0 | ordre |  |

#### CartItem — table `marketplace_cartitem`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `user` | Clé étrangère | membre | → User (suppr. en cascade) |
| `product` | Clé étrangère | produit | → Product (suppr. en cascade) |
| `quantity` | Petit entier ≥ 0 | quantité |  |
| `added_at` | Date et heure | ajouté le |  |

*Unicité : user, product.*

#### Order — table `marketplace_order`

*Commande passée à une seule boutique (le panier est découpé par boutique).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `reference` | Texte court | référence | unique, 12 car. max |
| `buyer` | Clé étrangère | acheteur | → User (protégée) |
| `shop` | Clé étrangère | boutique | → Shop (protégée) |
| `payment` | Clé unique (1-1) | paiement | → Payment (protégée), unique, vide possible |
| `status` | Texte court | statut | 10 car. max, 6 valeurs, indexé |
| `total` | Entier ≥ 0 | total (XAF) |  |
| `address` | Texte court | adresse de livraison | 255 car. max |
| `city` | Texte court | ville | 80 car. max |
| `phone` | Texte court | téléphone | 20 car. max |
| `note` | Texte long | note au vendeur |  |
| `tracking_note` | Texte court | informations d'expédition | 255 car. max |
| `cancel_reason` | Texte court | motif d'annulation | 255 car. max |
| `cancelled_by` | Texte court | annulée par | 10 car. max, 3 valeurs |
| `stock_released` | Booléen | stock rendu |  |
| `created_at` | Date et heure | passée le |  |
| `paid_at` | Date et heure | payée le | vide possible |
| `shipped_at` | Date et heure | expédiée le | vide possible |
| `delivered_at` | Date et heure | livrée le | vide possible |
| `cancelled_at` | Date et heure | annulée le | vide possible |

#### OrderItem — table `marketplace_orderitem`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `order` | Clé étrangère | commande | → Order (suppr. en cascade) |
| `product` | Clé étrangère | produit | → Product (mise à vide), vide possible |
| `name` | Texte court | produit (au moment de l'achat) | 140 car. max |
| `unit_price` | Entier ≥ 0 | prix unitaire (XAF) |  |
| `quantity` | Petit entier ≥ 0 | quantité |  |

### Application `messaging`

#### Conversation — table `messaging_conversation`

*Discussion (cahier des charges 8.2) : privée entre deux membres, ou chat de groupe d'une communauté.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `kind` | Texte court | type | 10 car. max, 2 valeurs |
| `community` | Clé unique (1-1) | communauté | → Community (suppr. en cascade), unique, vide possible |
| `direct_key` | Texte court | clé de la paire | unique, vide possible, 40 car. max |
| `last_message_at` | Date et heure | dernier message | vide possible, indexé |
| `created_at` | Date et heure | créée le |  |

#### ConversationMember — table `messaging_conversationmember`

*Participant d'une discussion ; last_read_at sert aux non-lus et aux accusés de lecture ✓✓.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `conversation` | Clé étrangère | discussion | → Conversation (suppr. en cascade) |
| `user` | Clé étrangère | membre | → User (suppr. en cascade) |
| `last_read_at` | Date et heure | lu jusqu'au | vide possible |
| `joined_at` | Date et heure | depuis le |  |

*Unicité : conversation, user.*

#### Message — table `messaging_message`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `conversation` | Clé étrangère | discussion | → Conversation (suppr. en cascade) |
| `sender` | Clé étrangère | auteur | → User (suppr. en cascade) |
| `kind` | Texte court | type | 5 car. max, 5 valeurs |
| `text` | Texte long | texte |  |
| `attachment` | Fichier | pièce jointe |  |
| `attachment_name` | Texte court | nom du fichier | 150 car. max |
| `attachment_size` | Entier ≥ 0 | taille (octets) |  |
| `duration` | Petit entier ≥ 0 | durée (s) | vide possible |
| `reply_to` | Clé étrangère | en réponse à | → Message (mise à vide), vide possible |
| `edited_at` | Date et heure | modifié le | vide possible, indexé |
| `created_at` | Date et heure | envoyé le | indexé |

### Application `notifications`

#### Notification — table `notifications_notification`

*Notification interne (cloche de l'en-tête).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `recipient` | Clé étrangère | destinataire | → User (suppr. en cascade) |
| `kind` | Texte court | type | 40 car. max, 40 valeurs |
| `title` | Texte court | titre | 140 car. max |
| `message` | Texte long | message |  |
| `url` | Texte court | lien | 300 car. max |
| `is_read` | Booléen | lue |  |
| `read_at` | Date et heure | lue le | vide possible |
| `created_at` | Date et heure | créée le | indexé |

### Application `offers`

#### Offer — table `offers_offer`

*Offre d'un pro (cahier des charges 6.4) : - forfait de séances (coach) : nombre de séances, durée de validité ; - abonnement mensuel (coach ou espace) : accès pendant 30 jours (durée réglable) ; - package / cours…*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `owner` | Clé étrangère | pro | → User (suppr. en cascade) |
| `activity` | Texte court | proposée en tant que | 20 car. max, 2 valeurs |
| `kind` | Texte court | type d'offre | 20 car. max, 3 valeurs |
| `facility` | Clé étrangère | espace concerné | → Facility (suppr. en cascade), vide possible |
| `title` | Texte court | titre | 120 car. max |
| `description` | Texte long | description |  |
| `price` | Entier ≥ 0 | prix (XAF) |  |
| `sessions` | Petit entier ≥ 0 | nombre de séances | vide possible |
| `validity_days` | Petit entier ≥ 0 | durée de validité (jours) |  |
| `with_coach` | Booléen | avec coach |  |
| `photo` | Fichier | photo |  |
| `is_active` | Booléen | proposée | indexé |
| `created_at` | Date et heure | créée le |  |
| `updated_at` | Date et heure | modifiée le |  |

#### OfferPurchase — table `offers_offerpurchase`

*Souscription d'un membre à une offre, activée automatiquement au paiement.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `offer` | Clé étrangère | offre | → Offer (protégée) |
| `member` | Clé étrangère | membre | → User (protégée) |
| `payment` | Clé unique (1-1) | paiement | → Payment (protégée), unique, vide possible |
| `status` | Texte court | statut | 10 car. max, 6 valeurs, indexé |
| `title` | Texte court | offre (au moment de l'achat) | 120 car. max |
| `price` | Décimal | prix payé (XAF) |  |
| `sessions_total` | Petit entier ≥ 0 | séances achetées | vide possible |
| `sessions_remaining` | Petit entier ≥ 0 | séances restantes | vide possible |
| `starts_at` | Date et heure | début | vide possible |
| `ends_at` | Date et heure | fin | vide possible |
| `activated_at` | Date et heure | activée le | vide possible |
| `created_at` | Date et heure | créée le |  |

### Application `payments`

#### Payment — table `payments_payment`

*Paiement générique (simulé) : il peut régler une commande, une réservation, une inscription, une souscription, un Booster ou un badge Vérifié.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `reference` | Texte court | référence | unique, 20 car. max |
| `payer` | Clé étrangère | payeur | → User (protégée) |
| `beneficiary` | Clé étrangère | bénéficiaire (pro) | → User (protégée), vide possible |
| `activity` | Texte court | activité du pro | 20 car. max |
| `purpose` | Texte court | objet | 20 car. max, 7 valeurs |
| `description` | Texte court | libellé | 200 car. max |
| `amount` | Décimal | montant (XAF) |  |
| `content_type` | Clé étrangère | content type | → ContentType (mise à vide), vide possible |
| `object_id` | Grand entier ≥ 0 | object id | vide possible |
| `franchise_object_id` | Grand entier ≥ 0 | objet suivi pour le démarrage offert | vide possible |
| `method` | Texte court | moyen de paiement | 10 car. max, 3 valeurs |
| `phone` | Texte court | numéro Mobile Money | 20 car. max |
| `status` | Texte court | statut | 10 car. max, 5 valeurs, indexé |
| `return_url` | Texte court | page de retour | 300 car. max |
| `created_at` | Date et heure | créé le |  |
| `paid_at` | Date et heure | payé le | vide possible |
| `closed_at` | Date et heure | clôturé le | vide possible |
| `refunded_at` | Date et heure | remboursé le | vide possible |
| `refund_reason` | Texte court | motif du remboursement | 255 car. max |
| `target` | GenericForeignKey | target |  |

### Application `posts`

#### Post — table `posts_post`

*Publication du fil (cahier des charges 5.4) : texte et médias ; un pro peut publier une offre liée à un produit, un espace ou un forfait.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `author` | Clé étrangère | auteur | → User (suppr. en cascade) |
| `kind` | Texte court | type | 10 car. max, 2 valeurs, indexé |
| `text` | Texte long | texte |  |
| `shared_from` | Clé étrangère | publication repartagée | → Post (mise à vide), vide possible |
| `is_share` | Booléen | repartage |  |
| `product` | Clé étrangère | produit | → Product (mise à vide), vide possible |
| `facility` | Clé étrangère | espace | → Facility (mise à vide), vide possible |
| `offer` | Clé étrangère | forfait | → Offer (mise à vide), vide possible |
| `like_count` | Entier ≥ 0 | j'aime |  |
| `comment_count` | Entier ≥ 0 | commentaires |  |
| `share_count` | Entier ≥ 0 | partages |  |
| `is_hidden` | Booléen | masquée par la modération | indexé |
| `created_at` | Date et heure | publiée le | indexé |
| `edited_at` | Date et heure | modifiée le | vide possible |

#### PostMedia — table `posts_postmedia`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `post` | Clé étrangère | publication | → Post (suppr. en cascade) |
| `kind` | Texte court | type | 5 car. max, 2 valeurs |
| `file` | Fichier | fichier |  |
| `position` | Petit entier ≥ 0 | ordre |  |

#### PostLike — table `posts_postlike`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `post` | Clé étrangère | publication | → Post (suppr. en cascade) |
| `user` | Clé étrangère | membre | → User (suppr. en cascade) |
| `created_at` | Date et heure | le |  |

*Unicité : post, user.*

#### Comment — table `posts_comment`

*Commentaire.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `post` | Clé étrangère | publication | → Post (suppr. en cascade) |
| `author` | Clé étrangère | auteur | → User (suppr. en cascade) |
| `parent` | Clé étrangère | commentaire principal | → Comment (suppr. en cascade), vide possible |
| `reply_to` | Clé étrangère | commentaire visé | → Comment (mise à vide), vide possible |
| `text` | Texte long | texte |  |
| `like_count` | Entier ≥ 0 | j'aime |  |
| `is_hidden` | Booléen | masqué par la modération |  |
| `created_at` | Date et heure | publié le |  |

#### CommentLike — table `posts_commentlike`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `comment` | Clé étrangère | commentaire | → Comment (suppr. en cascade) |
| `user` | Clé étrangère | membre | → User (suppr. en cascade) |
| `created_at` | Date et heure | le |  |

*Unicité : comment, user.*

#### Story — table `posts_story`

*Story : photo, vidéo de 30 s ou texte sur fond coloré, visible 24 h à l'accueil (RG04).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `author` | Clé étrangère | auteur | → User (suppr. en cascade) |
| `kind` | Texte court | type | 5 car. max, 3 valeurs |
| `media` | Fichier | fichier |  |
| `text` | Texte court | texte | 200 car. max |
| `background` | Texte court | fond | 10 car. max, 4 valeurs |
| `duration` | Réel | durée (s) |  |
| `overlays` | JSON | textes et emojis |  |
| `is_hidden` | Booléen | masquée par la modération |  |
| `created_at` | Date et heure | publiée le | indexé |
| `expires_at` | Date et heure | visible jusqu'au | indexé |

#### StoryView — table `posts_storyview`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `story` | Clé étrangère | story | → Story (suppr. en cascade) |
| `viewer` | Clé étrangère | membre | → User (suppr. en cascade) |
| `viewed_at` | Date et heure | vue le |  |

*Unicité : story, viewer.*

#### StoryReaction — table `posts_storyreaction`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `story` | Clé étrangère | story | → Story (suppr. en cascade) |
| `user` | Clé étrangère | membre | → User (suppr. en cascade) |
| `emoji` | Texte court | réaction | 8 car. max, 6 valeurs |
| `created_at` | Date et heure | le |  |

*Unicité : story, user.*

### Application `professional_profiles`

#### ProfessionalApplication — table `professional_profiles_professionalapplication`

*Demande d'activité professionnelle, validée manuellement par l'équipe (RG03).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `user` | Clé étrangère | membre | → User (suppr. en cascade) |
| `activity` | Texte court | activité | 20 car. max, 4 valeurs |
| `status` | Texte court | statut | 10 car. max, 3 valeurs, indexé |
| `discipline` | Texte court | discipline principale | 30 car. max, 17 valeurs |
| `disciplines` | JSON | disciplines |  |
| `experience_years` | Petit entier ≥ 0 | années d'expérience | vide possible |
| `zone` | Texte court | zone d'intervention | 120 car. max |
| `hourly_rate` | Entier ≥ 0 | tarif horaire de base (XAF) | vide possible |
| `structure_name` | Texte court | nom de la structure | 120 car. max |
| `city` | Texte court | ville | 80 car. max |
| `phone` | Texte court | téléphone professionnel | 20 car. max |
| `description` | Texte long | présentation |  |
| `useful_links` | Texte long | liens utiles |  |
| `accepted_pro_terms_at` | Date et heure | conditions pro acceptées le |  |
| `pro_terms_version` | Texte court | version des conditions pro | 20 car. max |
| `pending_user` | Colonne calculée | membre (demande en attente) | calculée par la base, vide hors condition |
| `reviewed_by` | Clé étrangère | traitée par | → User (mise à vide), vide possible |
| `reviewed_at` | Date et heure | traitée le | vide possible |
| `decision_message` | Texte long | message de décision |  |
| `created_at` | Date et heure | envoyée le |  |

*Unicité : pending_user, activity.*

#### CoachProfile — table `professional_profiles_coachprofile`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `application` | Clé unique (1-1) | demande d'origine | → ProfessionalApplication (mise à vide), unique, vide possible |
| `city` | Texte court | ville | 80 car. max |
| `phone` | Texte court | téléphone professionnel | 20 car. max |
| `description` | Texte long | présentation |  |
| `useful_links` | Texte long | liens utiles |  |
| `is_active` | Booléen | active |  |
| `validated_at` | Date et heure | validée le |  |
| `updated_at` | Date et heure | modifiée le |  |
| `user` | Clé unique (1-1) | membre | → User (suppr. en cascade), unique |
| `discipline` | Texte court | discipline principale | 30 car. max, 17 valeurs |
| `disciplines` | JSON | disciplines |  |
| `experience_years` | Petit entier ≥ 0 | années d'expérience |  |
| `zone` | Texte court | zone d'intervention | 120 car. max |
| `hourly_rate` | Entier ≥ 0 | tarif horaire de base (XAF) | vide possible |

#### FacilityManagerProfile — table `professional_profiles_facilitymanagerprofile`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `application` | Clé unique (1-1) | demande d'origine | → ProfessionalApplication (mise à vide), unique, vide possible |
| `city` | Texte court | ville | 80 car. max |
| `phone` | Texte court | téléphone professionnel | 20 car. max |
| `description` | Texte long | présentation |  |
| `useful_links` | Texte long | liens utiles |  |
| `is_active` | Booléen | active |  |
| `validated_at` | Date et heure | validée le |  |
| `updated_at` | Date et heure | modifiée le |  |
| `user` | Clé unique (1-1) | membre | → User (suppr. en cascade), unique |
| `structure_name` | Texte court | nom de la structure | 120 car. max |

#### SellerProfile — table `professional_profiles_sellerprofile`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `application` | Clé unique (1-1) | demande d'origine | → ProfessionalApplication (mise à vide), unique, vide possible |
| `city` | Texte court | ville | 80 car. max |
| `phone` | Texte court | téléphone professionnel | 20 car. max |
| `description` | Texte long | présentation |  |
| `useful_links` | Texte long | liens utiles |  |
| `is_active` | Booléen | active |  |
| `validated_at` | Date et heure | validée le |  |
| `updated_at` | Date et heure | modifiée le |  |
| `user` | Clé unique (1-1) | membre | → User (suppr. en cascade), unique |
| `business_name` | Texte court | nom de la boutique | 120 car. max |

#### OrganizerProfile — table `professional_profiles_organizerprofile`

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `application` | Clé unique (1-1) | demande d'origine | → ProfessionalApplication (mise à vide), unique, vide possible |
| `city` | Texte court | ville | 80 car. max |
| `phone` | Texte court | téléphone professionnel | 20 car. max |
| `description` | Texte long | présentation |  |
| `useful_links` | Texte long | liens utiles |  |
| `is_active` | Booléen | active |  |
| `validated_at` | Date et heure | validée le |  |
| `updated_at` | Date et heure | modifiée le |  |
| `user` | Clé unique (1-1) | membre | → User (suppr. en cascade), unique |
| `organization_name` | Texte court | nom de l'organisation | 120 car. max |

### Application `profiles`

#### Profile — table `profiles_profile`

*Profil public d'un membre (créé automatiquement à l'inscription).*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `user` | Clé unique (1-1) | membre | → User (suppr. en cascade), unique |
| `display_name` | Texte court | nom affiché | 60 car. max |
| `avatar` | Fichier | photo de profil |  |
| `banner` | Fichier | bannière |  |
| `bio` | Texte court | bio | 300 car. max |
| `city` | Texte court | ville | 80 car. max |
| `country` | Texte court | pays | 60 car. max |
| `website` | Texte court | site web | 200 car. max |
| `updated_at` | Date et heure | modifié le |  |

#### Follow — table `profiles_follow`

*Abonnement d'un membre à un autre.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `follower` | Clé étrangère | abonné | → User (suppr. en cascade) |
| `following` | Clé étrangère | suivi | → User (suppr. en cascade) |
| `created_at` | Date et heure | depuis le |  |

*Unicité : follower, following.*

### Application `reports`

#### Report — table `reports_report`

*Signalement d'une publication, d'un commentaire, d'une story ou d'un membre.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `reporter` | Clé étrangère | signalé par | → User (suppr. en cascade) |
| `content_type` | Clé étrangère | type d'objet | → ContentType (suppr. en cascade) |
| `object_id` | Grand entier ≥ 0 | identifiant de l'objet |  |
| `target_label` | Texte court | objet signalé | 200 car. max |
| `reason` | Texte court | motif | 15 car. max, 6 valeurs |
| `details` | Texte long | précisions |  |
| `status` | Texte court | statut | 10 car. max, 3 valeurs, indexé |
| `handled_by` | Clé étrangère | traité par | → User (mise à vide), vide possible |
| `handled_at` | Date et heure | traité le | vide possible |
| `open_reporter` | Colonne calculée | auteur (signalement ouvert) | calculée par la base, vide hors condition |
| `created_at` | Date et heure | signalé le |  |
| `target` | GenericForeignKey | target |  |

*Unicité : open_reporter, content_type, object_id.*

#### ReportModerationHistory — table `reports_reportmoderationhistory`

*Trace de chaque décision de modération sur un signalement.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `report` | Clé étrangère | signalement | → Report (suppr. en cascade) |
| `actor` | Clé étrangère | membre de l'équipe | → User (mise à vide), vide possible |
| `action` | Texte court | décision | 10 car. max, 3 valeurs |
| `note` | Texte court | note | 255 car. max |
| `created_at` | Date et heure | le |  |

### Application `reviews`

#### Review — table `reviews_review`

*Avis et note (1 à 5) laissés par un membre sur un coach ou un espace.*

| Champ | Type | Description | Contraintes |
|---|---|---|---|
| `id` | Entier auto | ID | PK |
| `author` | Clé étrangère | auteur | → User (suppr. en cascade) |
| `pro` | Clé étrangère | pro concerné | → User (suppr. en cascade) |
| `target_type` | Texte court | objet | 10 car. max, 3 valeurs |
| `target_id` | Grand entier ≥ 0 | identifiant de l'objet |  |
| `rating` | Petit entier ≥ 0 | note |  |
| `comment` | Texte long | commentaire |  |
| `is_verified_client` | Booléen | client vérifié |  |
| `is_hidden` | Booléen | masqué par la modération |  |
| `created_at` | Date et heure | publié le |  |
| `updated_at` | Date et heure | modifié le |  |

*Unicité : author, target_type, target_id.*


<!-- auto:dictionnaire:end -->
