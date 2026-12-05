# MITRUN v3.1 : guide d'installation et de recette

Plateforme web du sport au Cameroun : coachs, espaces sportifs, boutique, communautés,
événements, réseau social et messagerie, avec paiements simulés (MTN Mobile Money,
Orange Money, carte), reçus vérifiables par QR code et back-office de l'équipe.

Python / Django 6.1.3, MySQL 8.4 (SQLite en option pour une démonstration sans serveur),
CSS et JavaScript sans framework.

## Démarrage rapide (Windows, PowerShell)

Prérequis : Python 3.12 ou plus récent, et un serveur **MySQL 8.4** (par exemple celui de WAMP,
service `wampmysqld64`, port 3306).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Ouvrez `.env` et remplacez `MITRUN_SECRET_KEY` par une clé aléatoire :

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

### Créer la base MySQL

Dans la console MySQL (`mysql -u root`), en remplaçant `MOT_DE_PASSE` par un mot de passe de votre choix :

```sql
CREATE DATABASE mitrun CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'mitrun'@'localhost' IDENTIFIED BY 'MOT_DE_PASSE';
CREATE USER 'mitrun'@'127.0.0.1' IDENTIFIED BY 'MOT_DE_PASSE';
GRANT ALL PRIVILEGES ON mitrun.* TO 'mitrun'@'localhost', 'mitrun'@'127.0.0.1';
GRANT ALL PRIVILEGES ON test_mitrun.* TO 'mitrun'@'localhost', 'mitrun'@'127.0.0.1';
```

Reportez ce mot de passe dans `.env` (`MITRUN_DB_PASSWORD`). La base `test_mitrun` sert aux tests
automatiques : Django la crée puis la supprime à chaque `python manage.py test`.

- Les tables sont créées en **InnoDB** (transactions, clés étrangères, verrous), même si le serveur
  propose MyISAM par défaut, comme WAMP.
- Les dates sont enregistrées à l'heure du Cameroun : inutile de charger les tables de fuseaux
  horaires de MySQL.
- **Sans serveur MySQL** (démonstration rapide) : `MITRUN_DB_ENGINE=sqlite` dans `.env` utilise le
  fichier `db.sqlite3`.

Puis, dans l'ordre du cahier des charges :

```powershell
python manage.py migrate
python manage.py check
python manage.py test
python manage.py runserver
```

Le site s'ouvre sur http://127.0.0.1:8000/.

Sur une base MySQL neuve, chargez ensuite les données de démonstration :

```powershell
python manage.py migrate
python manage.py mitrun_demo
```

Pour reprendre des données existantes d'une base SQLite vers MySQL : exportez-les avec SQLite actif
(`$env:MITRUN_DB_ENGINE='sqlite'`), puis importez-les avec MySQL actif :

```powershell
python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission -e sessions -o donnees.json
python manage.py loaddata donnees.json
```

L'archive `mitrun_v3_1_complet.zip` contient aussi une base `db.sqlite3` remplie avec les données de
démonstration (et le dossier `media/` de leurs photos), utilisable avec `MITRUN_DB_ENGINE=sqlite`.

## Données de démonstration

`python manage.py mitrun_demo` charge un jeu de données cohérent en passant par les vrais services
du site : demandes pro validées par l'équipe, paiements simulés réglés (reçus, grand livre,
commission, parrainage, notifications), réservation confirmée, commande expédiée, publications,
stories, communautés, discussions, signalements et message de contact.

- Refusée hors du mode développement (`MITRUN_DEBUG=0`), sauf `--force`.
- Ne charge rien deux fois : si le compte `equipe` existe, la commande s'arrête sans rien modifier.
- `--mot-de-passe` choisit un autre mot de passe commun (10 caractères minimum).

### Comptes de démonstration

Mot de passe commun : `Mitrun!Demo2026`. **Ces comptes sont publics : ne chargez jamais les données
de démonstration sur un site en ligne, ou changez tous les mots de passe.**

| Pseudo | Rôle | Pour montrer |
|---|---|---|
| `equipe` | Équipe MITRUN (super-administrateur) | Back-office `/back-office/` : 1 demande pro, 1 badge Vérifié, 1 contenu signalé et 1 message de contact à traiter |
| `arsene237` | Sportif, parrain | Commande expédiée, inscriptions aux événements, récompense de parrainage, chat |
| `awa_ngono` | Sportive | Réservation confirmée, souscription, inscription à payer |
| `brice_fotso` | Sportif, filleul d'Arsène | Première souscription (qui a créé la récompense de parrainage), avis sur un coach |
| `linda_mbarga` | Sportive, demande pro en attente | Validation d'une demande pro depuis le back-office |
| `coach_paul` | Coach running (Boosté, Vérifié) | Espace pro en direct, revenus, offres, stories, communauté |
| `coach_mireille` | Coach fitness | Badge Vérifié payé, en attente de contrôle |
| `five_arena` | Gestionnaire d'espaces | Deux espaces, réservations reçues, carte de 5 matchs |
| `kmer_sport` | Vendeur | Boutique de 7 produits (dont un en rupture), commande à suivre |
| `douala_running` | Organisateur | Quatre événements (gratuit, payant, brouillon) |

## Recette manuelle (cahier des charges, section 16)

Recette faite le 29/11/2026 sur une base neuve (`migrate` puis `mitrun_demo`), dans Chromium.

| Parcours | Résultat |
|---|---|
| Visiteur → inscription avec code de parrainage → premier achat | ✅ Lien `?ref=` qui pré-remplit le code, compte créé, commande payée, reçu MIT-2026-000009, récompense de 2 % créée pour le parrain |
| Demande pro → validation dans le back-office → création d'une offre → souscription par un autre compte → reçu | ✅ Demande de `linda_mbarga` approuvée par `equipe`, offre publiée, souscription d'`awa_ngono` payée, reçu MIT-2026-000010 |
| Story, publication avec offre, commentaire et réponse | ✅ Présents dans les données de démonstration et couverts par les tests automatiques ; à rejouer à la main avant la soutenance |
| Chat : photo, vocal, réponse, modification | ✅ Couvert par les tests automatiques. Le message vocal se teste dans un vrai navigateur sur `localhost` ou en HTTPS (le micro y est autorisé) |
| Booster et badge Vérifié de bout en bout | ✅ `coach_paul` est Boosté et Vérifié, `coach_mireille` attend le contrôle de l'équipe ; refus avec remboursement couvert par les tests |
| Affichage sur smartphone, en mode sombre et en mode clair | ✅ Vérifié à 390 px de large dans les deux thèmes, sans défilement horizontal ; **à refaire sur un smartphone réel** |

## Tests automatiques

`python manage.py test` : **587 tests** (le cahier des charges en demande au moins 190), tous au vert
**sous MySQL comme sous SQLite**. Ils couvrent :

- **sécurité** : en-têtes et CSP, fichiers piégés refusés, verrouillage de connexion, champ piège, redirections sûres ;
- **comptes** : conditions acceptées, parrainage à l'inscription, demande pro par activité, disciplines des coachs (1 à 5), message de bienvenue ;
- **social** : réponses ciblées, j'aime de commentaires, classement et diversité du fil, stories (bandeau, vues, réactions, mur, droits, éditeur et textes posés), abonnement en AJAX ;
- **chat** : photos, vocaux, fichiers interdits, réponses, modification sous 60 s, droits du groupe ;
- **argent** : Booster cumulable, Vérifié validé ou remboursé, commission 5 % après la franchise, visites uniques, reçus et QR code, parrainage 2 % ;
- **réservations** : annulation gratuite jusqu'à 24 h et remboursement ; cotisation d'équipe (parts, plafond, échéance, remboursements) ;
- **back-office** : les 32 sections, droits, journal d'audit, paramètres, statistiques par rubrique, médiathèque (historique, annuler, restaurer l'original), modes couleur / noir et blanc, auteurs de « Découvrir Mitrun », menu ; recherche, rappels, thèmes ;
- **accueil** : événements mis en avant par l'équipe, bouton « + » de l'en-tête ;
- **données de démonstration** : chargement complet, cohérence des paiements, refus en production ;
- **base de données** : règles d'unicité garanties sous MySQL (colonnes calculées), pages paginées compatibles MySQL.

## Livrables

| Livrable | Emplacement |
|---|---|
| Code source complet, migrations et tests | `mitrun_v3_1_complet.zip` |
| Guide d'installation et de recette | `MITRUN_V3_LISEZMOI.md` (ce fichier) |
| Base SQLite de démonstration et ses photos | `db.sqlite3` et `media/` dans l'archive |
| Modèle de configuration | `.env.example` (le fichier `.env` n'est jamais livré) |
| Pack de soutenance (rapport, guide utilisateur, dossier technique, cahier des charges, script, diaporama PowerPoint animé, discours clic par clic) | `docs/soutenance/` |
| Cahier des charges | `Cahier des charges MITRUN.pdf`, à joindre à côté de l'archive |

## Adresses principales

| Adresse | Contenu |
|---|---|
| `/` | Accueil |
| `/inscription/`, `/connexion/` | Inscription (lien d'invitation : `/inscription/?ref=CODE`) et connexion |
| `/mon-espace/` | Espace personnel |
| `/espace-pro/` | Espace pro : statistiques toutes les 10 s · `/espace-pro/revenus/` · exports CSV |
| `/membres/<pseudo>/`, `/profil/modifier/` | Profil public, modification du profil |
| `/devenir-pro/` | Demande d'activité professionnelle |
| `/coachs/`, `/espaces/`, `/offres/` | Annuaire des coachs, espaces sportifs, offres |
| `/reservations/`, `/abonnements/` | Mes réservations, mes abonnements |
| `/cotisations/<jeton>/` | Page d'une cotisation d'équipe : parts payées, lien d'invitation, paiement de sa part |
| `/boutique/`, `/panier/`, `/commandes/` | Boutique, panier, mes commandes |
| `/publications/` | Fil (Pour toi, Récent, Abonnements, Offres pro) et stories |
| `/communautes/`, `/messages/` | Communautés, messagerie privée et de groupe |
| `/evenements/` | Événements |
| `/recherche/` | Recherche globale |
| `/recus/`, `/recus/verifier/` | Mes reçus, vérification publique d'un reçu |
| `/espace-pro/booster-verifie/`, `/parrainage/` | Booster et badge Vérifié, parrainage |
| `/decouvrir/`, `/contact/` | Page « Découvrir Mitrun », formulaire de contact |
| `/conditions-generales/`, `/conditions-professionnelles/` | Conditions d'utilisation |
| `/back-office/` | Back-office : vue d'ensemble · `pilotage/` · `statistiques/` · `moderation/` · `parametres/` · `visuels-du-site/` (médiathèque) · `demandes-pro/` · `certifications/` |
| `/back-office/statistiques/<rubrique>/` | Statistiques d'une rubrique par jour, semaine, mois ou année ; `?format=csv` pour l'export |
| `/back-office/<section>/` | Les 32 sections : liste, `ajouter/`, `<n°>/`, `<n°>/modifier/`, `<n°>/supprimer/` ; images d'un élément : `<n°>/image/<champ>/…` (mode, remplacer, annuler, origine) |
| `/admin/` | Administration Django (super-administrateurs) |
| `/design/` | Vitrine des composants (uniquement avec `MITRUN_DEBUG=1`) |

## Back-office de l'équipe

- Réservé aux comptes actifs `is_staff` : un membre reçoit une erreur 403, un visiteur passe par la connexion.
- Seul un super-administrateur peut donner ou retirer l'accès équipe. Créer un compte d'équipe :
  `python manage.py createsuperuser`, ou depuis la section Membres par un super-administrateur.
- Paiements, grand livre, reçus et journal d'audit sont en lecture seule. Un élément lié à un paiement
  ne peut pas être supprimé : la fenêtre de suppression explique pourquoi.
- Chaque création, modification, suppression et décision est inscrite au journal d'audit, avec les
  anciennes et nouvelles valeurs.
- **Paramètres économiques** (`/back-office/parametres/`) : commission, démarrage offert, prix du Booster et
  du badge Vérifié, durée d'un mois, parrainage, auteurs et histoire de la page À propos.
- **Menu** : 9 catégories (Gestion des médias, Utilisateurs et comptes, Communauté, Événements, Coachs et
  réservations, Espaces sportifs, Boutique et commandes, Finances, Statistiques et rapports) et un champ
  « Trouver une rubrique… ». Chaque action sensible demande une confirmation ; les boutons indiquent le
  chargement ; les images se prévisualisent avant l'enregistrement.
- **Médiathèque** (`/back-office/visuels-du-site/`) : toutes les images du site, classées par page puis par
  section (logo, fenêtres de connexion, accueil, carte Booster, pied de page, images par défaut…). Remplacer
  garde l'ancien fichier dans l'historique ; « Annuler » remet l'image précédente ; l'original MITRUN se
  restaure en un clic. Sans fichier envoyé, l'image fournie avec MITRUN est utilisée. Les images des
  contenus (événements, produits, bannières…) se gèrent pareil depuis la fiche de l'élément.
- **Couleur ou noir et blanc** : chaque image a son mode d'affichage, avec aperçu immédiat. Le fichier
  n'est jamais modifié (filtre CSS `photo-mono`), le choix s'applique partout sur le site.
- **Gestion des médias** regroupe aussi **Bannières des pages**, **À la une** et **Auteurs (Découvrir
  Mitrun)** : cartes portrait (photo, prénom et NOM, rôle, description) de la section « 02 / Les auteurs ».

## Structure

```
config/                      réglages (lecture du .env), URL racines
apps/core/                   socle : sécurité, journal d'audit, accueil, recherche, rappels, médiathèque, démonstration
apps/accounts/               modèle User (mode actif, parrainage, conditions acceptées), connexion
apps/profiles/               profils, abonnements entre membres, annuaire
apps/professional_profiles/  demandes pro et profils coach, espace, vendeur, organisateur
apps/notifications/          notifications internes
apps/payments/               paiements simulés
apps/finance/                commission, grand livre, reçus, Booster, Vérifié, parrainage
apps/facilities/  apps/bookings/  apps/reviews/  apps/offers/
apps/marketplace/            boutique, panier, commandes
apps/posts/  apps/reports/   publications, commentaires, stories ; signalements
apps/communities/  apps/messaging/  apps/events/
apps/pro_space/              espace pro en direct
apps/backoffice/             back-office de l'équipe (registre des 32 sections, statistiques)
templates/  static/css/  static/js/modules/
```

Commandes : `python manage.py mitrun_demo` (démonstration) et `python manage.py mitrun_rappels`
(rappels et ménage, à planifier toutes les 10 minutes ; option `--sans-entretien` : rappels seulement).

## Conventions du code

### Sécurité
- **CSP stricte** avec jeton unique par page : aucun script en ligne sans `nonce="{{ csp_nonce }}"`, aucun
  attribut `style="…"` ni `onclick="…"`. Les largeurs dynamiques passent par `data-width`.
- **Limitation des requêtes** : `@rate_limit("login")` (`apps/core/ratelimit.py`), limites dans `MITRUN_RATE_LIMITS`.
- **Fichiers envoyés** : `inspect_upload(fichier, "image")` contrôle la vraie signature, l'extension et la
  taille (photo 5 Mo, vidéo 30 Mo, PDF 10 Mo).
- **Champ piège** : `HoneypotFormMixin` et `{% honeypot form %}`.
- **Redirections** : `safe_next_url()` et `next_url_from_request()` (`apps/core/security.py`).
- **Droits** : `@member_required`, `@staff_required` (`apps/accounts/decorators.py`).
- **Journal d'audit** : `audit(AuditLog.Action.UPDATE, request=request, target=objet)`.

### Gabarits et fenêtres
- `{% optional_url "app:route" as url %}`, `{% icon "search" 20 %}`, `{% field form.champ %}`, `{{ montant|xaf }}`.
- `data-modal-url="/chemin/"` charge un fragment dans la fenêtre commune ; `form[data-modal-form]` s'envoie
  sans recharger la page (réponse HTML ou JSON `{redirect, message, level, reload}`).

### Couleurs et thèmes
Toutes les couleurs sont dans `tokens.css` (sombre, par défaut) et `theme-light.css` (clair). Un bloc posé
sur une photo porte la classe `.on-media` et garde les couleurs sombres.

## Direction artistique

- Photographie de sport en noir et blanc, accent vert `#b8ff4f` sur fond `#050505` (clair : `#f4f5f0`).
- Police Archivo à largeur variable, grands titres en capitales, étiquettes entre crochets, flèches ↗.
- Grilles en mosaïque, cartes arrondies à bordure fine, boutons en pilule.
- Photos par défaut dans `static/img/photos/` (licence Unsplash, voir `CREDITS.md`), remplaçables depuis le back-office.

## Mise en production

Dans `.env` : `MITRUN_DEBUG=0`, `MITRUN_HTTPS=1`, `MITRUN_ALLOWED_HOSTS` et `MITRUN_CSRF_TRUSTED_ORIGINS`
renseignés, et les réglages SMTP (`MITRUN_EMAIL_*`) pour le formulaire de contact. Cela active les cookies
sécurisés, la redirection HTTPS et HSTS sur un an.

`python manage.py check --deploy` ne signale alors que `SECURE_HSTS_PRELOAD`, laissé désactivé
volontairement : l'inscription dans la liste de préchargement des navigateurs est difficile à annuler.

Base de données : MySQL 8.4 (`MITRUN_DB_*` dans `.env`), avec un utilisateur dédié qui n'a de droits que
sur la base `mitrun`, et des sauvegardes régulières (`mysqldump --single-transaction mitrun`). Le cache
mémoire de Django convient à un seul processus ; avec plusieurs processus (Gunicorn), utilisez Redis pour
que la limitation des requêtes reste cohérente.

## Limites connues (cahier des charges 17.3)

- Paiements simulés uniquement ; la simulation n'est active qu'en mode développement (`MITRUN_DEBUG=1`).
- Le micro (messages vocaux) n'est autorisé par les navigateurs que sur `localhost` ou en HTTPS.
- Pas d'envoi de SMS ni d'e-mails de notification (notifications internes uniquement).
- Temps réel par rafraîchissement périodique (chat 2,5 s, espace pro 10 s), pas par WebSocket.
- Affichage vérifié sous Chromium (ordinateur et 390 px) ; Safari et iPhone non testés.
- Pas de vraie vidéo Booster fournie : la carte s'affiche sur une animation légère tant que l'équipe n'en envoie pas une.
- La police Archivo est chargée depuis Google Fonts ; hors connexion, le site utilise la police du système.

## État d'avancement

| Phase | Contenu | État |
|---|---|---|
| 0 | Socle : réglages, sécurité, modèle `User`, design system, gabarits | ✅ |
| 1 | Comptes et profils | ✅ |
| 2 | Activités pro et validation par l'équipe | ✅ |
| 3 | Paiements, reçus, commission, Booster, Vérifié, parrainage | ✅ |
| 4 | Coachs, espaces, réservations, avis | ✅ |
| 5 | Offres et souscriptions | ✅ |
| 6 | Boutique, panier, commandes | ✅ |
| 7 | Publications, commentaires, stories, signalements | ✅ |
| 8 | Communautés et messagerie | ✅ |
| 9 | Événements, notifications, rappels, recherche globale | ✅ |
| 10 | Accueil complet, À propos, contact, visuels sans code | ✅ |
| 11 | Espace personnel et espace pro en direct | ✅ |
| 12 | Back-office de l'équipe | ✅ |
| 13 | Finalisation : données de démonstration, recette, guide, archive | ✅ 422 tests |
| Après | Tableaux de bord 360°, mot de passe oublié, aperçus de liens, cartes coachs et membres, passage à MySQL | ✅ 459 tests |
| Déc. 2026 | Cotisation d'équipe, éditeur de stories, coachs multi-disciplines, nouvel accueil, médiathèque avec historique, mode couleur / noir et blanc, auteurs de « Découvrir Mitrun », statistiques par rubrique, ergonomie du back-office | ✅ 587 tests |
