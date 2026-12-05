---
titre: MITRUN
document: Cahier des charges et diagrammes
sous_titre: Exigences fonctionnelles, règles de gestion, contraintes techniques, cas d'utilisation, modèle de données, séquence de réservation et architecture du système
auteur: GOUDJO Arsène Pavel
etablissement: LocalHost Academy
formation: Formation en développement web Fullstack Python
promotion: Promotion de juillet 2026
encadreur: Ngamaleu Donard
date: Décembre 2026
pied: MITRUN · Cahier des charges
photo: evenement.jpg
mention: Dossier d'ingénierie logicielle : spécifications et modélisation
---

<!-- cover:start -->

# MITRUN — CREATIVE SPORT ECOSYSTEM

**Cahier des charges et diagrammes**

*Exigences fonctionnelles, règles de gestion, contraintes techniques, cas d'utilisation, modèle de données, séquence de réservation et architecture du système*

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

## Objet et conventions {.unnumbered}

Ce dossier formalise **ce que MITRUN doit faire** (cahier des charges fonctionnel), **dans quelles conditions** (cahier des charges technique) et **comment le système est modélisé** (diagrammes). Les diagrammes sont écrits en syntaxe **Mermaid** : ils s'affichent directement sur GitLab et dans la plupart des éditeurs Markdown, et sont dessinés automatiquement dans la version PDF.

| Notation | Signification |
|---|---|
| **EF01 … EF22** | Exigence fonctionnelle : un service rendu à un utilisateur (EF19 à EF22 ajoutées en décembre 2026) |
| **RG01 … RG21** | Règle de gestion : contrainte métier stricte, codée dans les services et vérifiée par des tests |
| **ENF01 …** | Exigence non fonctionnelle : performance, ergonomie, sécurité, qualité |
| **Priorité** | **Essentielle** (le produit n'a pas de sens sans elle) · **Importante** (forte valeur) · **Utile** (confort) |
| **Statut** | ✅ réalisée et testée dans la version 3.1 |

> [!NOTE]
> Les diagrammes entité-association du chapitre 4 sont **générés à partir du code source** (outil `docs/soutenance/_outils/inventaire.py`) : ils représentent exactement les 60 tables de la base de données.

<div style="page-break-after: always;"></div>

# Cahier des charges fonctionnel

## Contexte et acteurs

MITRUN est une plateforme web qui réunit l'écosystème sportif camerounais : réseau social, réservation de coachs et d'espaces, boutique, événements, paiements Mobile Money et outils de gestion pour les professionnels. Sept acteurs interagissent avec le système.

| Acteur | Description | Accès |
|---|---|---|
| **Visiteur** | Personne non connectée | Pages publiques, inscription, vérification d'un reçu |
| **Sportif (athlète)** | Tout membre inscrit ; rôle de base de chaque compte | Réseau social, réservations, achats, événements |
| **Coach** | Membre dont l'activité de coach a été validée | Offres, souscriptions, statistiques, revenus |
| **Gestionnaire d'espace** | Membre qui gère des terrains ou salles | Espaces, créneaux, réservations reçues |
| **Vendeur** | Membre qui tient une boutique | Produits, stock, commandes reçues |
| **Organisateur** | Membre qui organise des événements | Événements, inscriptions |
| **Équipe MITRUN (SuperAdmin)** | Compte d'équipe (`is_staff`) | Back-office complet |
| *Opérateur de paiement* | Système externe : MTN Mobile Money, Orange Money, banque | Valide ou refuse un paiement (simulé dans cette version) |

## Les 18 exigences fonctionnelles

| ID | Exigence | Acteurs | Priorité | Module | Statut |
|---|---|---|---|---|:-:|
| **EF01** | Créer un compte, se connecter (fenêtre), se déconnecter, réinitialiser son mot de passe par e-mail | Visiteur, membre | Essentielle | `accounts` | ✅ |
| **EF02** | Personnaliser son profil public (photo, bannière recadrées, bio, ville) et s'abonner à d'autres membres | Membre | Essentielle | `profiles` | ✅ |
| **EF03** | Demander une activité professionnelle (coach, gestionnaire, vendeur, organisateur), validée par l'équipe, et basculer entre compte personnel et compte pro ; un coach indique de 1 à 5 disciplines | Membre, équipe | Essentielle | `professional_profiles` | ✅ |
| **EF04** | Publier du texte, des photos et des vidéos ; consulter un fil à quatre onglets (Pour toi, Récent, Abonnements, Offres pro) | Membre | Essentielle | `posts` | ✅ |
| **EF05** | Aimer, commenter, répondre à un commentaire, partager une publication, mentionner un membre | Membre | Importante | `posts` | ✅ |
| **EF06** | Publier et regarder des stories éphémères (éditeur plein écran : texte déplaçable, emojis, recadrage), y réagir, voir qui les a vues | Membre | Utile | `posts` | ✅ |
| **EF07** | Échanger par messagerie privée et de groupe : texte, photo, message vocal, réponse, modification | Membre | Importante | `messaging` | ✅ |
| **EF08** | Créer et rejoindre des communautés publiques ou privées, discuter dans leur chat de groupe | Membre | Importante | `communities` | ✅ |
| **EF09** | Trouver un coach (filtres) et souscrire à ses offres : forfait de séances, abonnement mensuel, package | Sportif, coach | Essentielle | `profiles`, `offers` | ✅ |
| **EF10** | Réserver un créneau dans un espace sportif, le faire confirmer par le gestionnaire, l'annuler | Sportif, gestionnaire | Essentielle | `facilities`, `bookings` | ✅ |
| **EF11** | Noter et commenter un coach ou un espace | Sportif | Utile | `reviews` | ✅ |
| **EF12** | Acheter dans une boutique multi-vendeurs : catalogue, panier, commande, suivi de livraison | Sportif, vendeur | Essentielle | `marketplace` | ✅ |
| **EF13** | Créer, publier et annuler des événements ; s'inscrire (gratuit ou payant) et se désinscrire | Sportif, organisateur | Importante | `events` | ✅ |
| **EF14** | Payer par MTN Mobile Money, Orange Money ou carte ; recevoir un reçu numéroté vérifiable par QR code | Sportif, opérateur | Essentielle | `payments`, `finance` | ✅ |
| **EF15** | Appliquer le modèle économique : commission après démarrage offert, Booster, badge Vérifié, parrainage | Pro, équipe | Essentielle | `finance` | ✅ |
| **EF16** | Suivre son activité pro en direct : revenus, indicateurs, santé de l'activité, exports CSV | Pro | Importante | `pro_space` | ✅ |
| **EF17** | Recevoir des notifications et des rappels automatiques ; rechercher dans tout le site | Membre | Importante | `notifications`, `core` | ✅ |
| **EF18** | Administrer la plateforme : tableau de bord 360°, 32 sections rangées en 9 catégories, modération, demandes pro, paramètres, visuels sans code, journal d'audit | Équipe | Essentielle | `backoffice` | ✅ |

## Les 18 règles de gestion

Chaque règle est codée **à un seul endroit** (le service indiqué) et vérifiée par des tests automatiques.

| ID | Règle de gestion | Implémentation |
|---|---|---|
| **RG01** | Tout membre est d'abord un sportif. L'inscription exige un pseudo unique (3 à 30 caractères), une adresse e-mail unique, un mot de passe d'au moins 8 caractères et l'**acceptation des conditions générales**, dont la date est enregistrée | `accounts/forms.py`, `accounts/models.py` |
| **RG02** | Après **5 échecs** de connexion, l'identifiant est **bloqué 15 minutes** | `accounts/lockout.py` |
| **RG03** | Toute activité professionnelle est **validée manuellement** par l'équipe ; le membre reçoit un message de bienvenue ou le motif du refus. Si une activité est suspendue, le membre revient à son compte personnel | `professional_profiles/services.py`, `middleware.py` |
| **RG04** | Une story est une photo, une **vidéo de 30 s maximum** ou un texte sur fond coloré, **visible 24 heures** | `posts/services.py` |
| **RG05** | Une réponse à un commentaire est rattachée au commentaire visé et s'affiche en retrait ; l'auteur est notifié | `posts/services.py` |
| **RG06** | Une seule discussion privée par paire de membres ; un chat de groupe par communauté ; un message peut être **modifié pendant 60 s** par son auteur | `messaging/services.py` |
| **RG07** | Réservation : **aucun chevauchement** sur un même espace ; prix = tarif horaire × durée (1 à 6 h) ; créneau gardé 30 min en attendant le paiement ; confirmation ou refus motivé du gestionnaire ; **annulation gratuite jusqu'à 24 h avant**, avec remboursement automatique | `bookings/services.py` |
| **RG08** | Un produit appartient à l'une des **46 catégories** (« Autre » exige une précision) ; il n'est achetable que s'il est visible, **en stock** et vendu par un vendeur actif | `marketplace/services.py` |
| **RG09** | Le stock est réservé à la commande ; une commande **non payée en 30 minutes** est annulée et le stock rendu ; annulation remboursée possible **jusqu'à l'expédition**, aucun retour ensuite | `marketplace/services.py` |
| **RG10** | Une offre coûte **au moins 100 XAF** ; un pro ne souscrit pas à sa propre offre ; une nouvelle souscription s'ajoute à la suite de la souscription active ; le coach décompte les séances | `offers/services.py` |
| **RG11** | Commission MITRUN de **5 % du brut**, arrondie à l'unité, prélevée sur chaque transaction d'un pro **après sa période de démarrage offert** | `finance/commission.py` |
| **RG12** | Démarrage offert : **10 premières ventes** par boutique, **7 premières visites uniques** par profil de coach ou par espace | `finance/visits.py`, `commission.py` |
| **RG13** | **Booster** : 2 500 XAF pour 30 jours, activé au paiement, **cumulable** (ajouté à la suite du Booster en cours) | `finance/options.py` |
| **RG14** | **Badge Vérifié** : 1 250 XAF pour 30 jours, **contrôlé à la main** par l'équipe, **remboursé** en cas de refus | `finance/options.py` |
| **RG15** | **Parrainage** : à la première transaction réussie du filleul, le parrain reçoit **2 %** du montant, **plafonné à 50 000 XAF**, une seule fois par filleul | `finance/referral.py` |
| **RG16** | Les effets d'un paiement (activation, grand livre, reçu, notifications) **ne s'appliquent qu'une fois**, même en cas de double clic ou de rejeu | `payments/services.py` |
| **RG17** | Chaque paiement réussi donne un **reçu numéroté** MIT-AAAA-NNNNNN, **vérifiable publiquement** par QR code ou par son code de vérification | `finance/receipts.py`, `finance/views.py` |
| **RG18** | Les **rappels automatiques** (veille d'une réservation, événement à venir…) ne sont envoyés **qu'une fois** par membre | `core/reminders.py` |

## Exigences ajoutées en décembre 2026

Après la livraison, le cahier des charges a été complété par quatre exigences et trois règles de gestion. Elles s'ajoutent aux précédentes sans en modifier aucune.

| ID | Exigence | Acteurs | Priorité | Module | Statut |
|---|---|---|---|---|:-:|
| **EF19** | Payer une réservation à plusieurs (**cotisation d'équipe**) : le capitaine fixe le nombre de joueurs et une date limite, chacun paie sa part par un lien d'invitation et reçoit son propre reçu | Sportif, gestionnaire | Importante | `bookings`, `payments` | ✅ |
| **EF20** | Gérer **toutes les images du site** sans code, classées par page et par section : remplacer avec aperçu, annuler, restaurer l'original, historique complet ; un remplacement ne supprime jamais l'ancien fichier | Équipe | Importante | `core`, `backoffice` | ✅ |
| **EF21** | Choisir pour chaque image l'affichage **« Couleur » ou « Noir et blanc »**, avec aperçu immédiat et retour à la couleur en un clic, appliqué partout sur le site sans modifier le fichier | Équipe | Utile | `core`, `backoffice` | ✅ |
| **EF22** | Consulter des **statistiques par rubrique** (jour, semaine, mois, année) et les exporter en CSV ; présenter les **auteurs** de la page « Découvrir Mitrun » ; placer un **événement à l'accueil** pour une période donnée | Équipe | Utile | `backoffice`, `core`, `events` | ✅ |

| ID | Règle de gestion | Implémentation |
|---|---|---|
| **RG19** | Cotisation d'équipe : **2 à 30 participants** ; le créneau reste bloqué jusqu'à la date limite ; une part en cours de paiement est réservée **15 minutes** ; le total ne peut **jamais être dépassé** ; un paiement tardif ou en trop est **remboursé automatiquement** ; sans la somme à l'échéance, **chaque part est remboursée** et le créneau libéré | `bookings/team.py` |
| **RG20** | Remplacer ou retirer une image **ne supprime jamais de fichier** : chaque fichier envoyé reste dans l'historique et retirer une image personnalisée fait revenir l'image d'origine. Seule une ancienne version peut être effacée, volontairement et après confirmation, **jamais** l'image en ligne ni celle que rétablit « Annuler » | `core/image_history.py`, `backoffice/views.py` |
| **RG21** | Le mode « Noir et blanc » est un **réglage d'affichage** (filtre CSS) : le fichier d'origine n'est jamais modifié ; sans choix de l'équipe, chaque image garde le rendu prévu par MITRUN | `core/assets.py`, `core/models.py` |

## Traçabilité : exigences, modules et tests

| Exigences | Modules | Tests automatiques |
|---|---|--:|
| EF01, RG01, RG02 | `accounts` | 47 |
| EF02 | `profiles` | 21 |
| EF03, RG03 | `professional_profiles` | 42 |
| EF04 à EF06, RG04, RG05 | `posts` (+ `reports`) | 48 |
| EF07, RG06 | `messaging` | 14 |
| EF08 | `communities` | 8 |
| EF09, RG10 | `offers` | 22 |
| EF10, EF19, RG07, RG19 | `facilities`, `bookings` | 9 + 35 |
| EF11 | `reviews` | 13 |
| EF12, RG08, RG09 | `marketplace` | 34 |
| EF13, EF22 | `events` | 28 |
| EF14, RG16, RG17 | `payments`, `finance` | 15 + 38 |
| EF15, RG11 à RG15 | `finance` | (inclus ci-dessus) |
| EF16 | `pro_space` | 17 |
| EF17, RG18 | `notifications`, `core` | 8 + 89 |
| EF18, EF20 à EF22, RG20, RG21 | `backoffice` | 99 |
| **Total** | **19 applications** | **587** |

<div style="page-break-after: always;"></div>

# Cahier des charges technique

## Exigences non fonctionnelles

| ID | Catégorie | Exigence | Mise en œuvre | Statut |
|---|---|---|---|:-:|
| **ENF01** | Performance | Temps de réponse du serveur inférieur à **1 seconde** pour toute page | Requêtes optimisées (`select_related`, `annotate`), rendu serveur, cache ; mesures ci-dessous | ✅ |
| **ENF02** | Performance | Pages légères pour les connexions mobiles | Aucun framework JS ; HTML de 25 à 90 Ko ; images réencodées et chargées à la demande | ✅ |
| **ENF03** | Temps réel | Informations à jour sans recharger la page | Rafraîchissement périodique : chat 2,5 s, espace pro 10 s, cloche 30 s, back-office 30 s ; pause quand l'onglet est caché | ✅ |
| **ENF04** | Responsive | Conception **mobile d'abord**, utilisable de 360 px à 1 920 px de large | Grilles fluides, requêtes média et requêtes de conteneur ; vérifié à 390 px sans défilement horizontal | ✅ |
| **ENF05** | Accessibilité | Navigation complète au **clavier** avec focus visible | Éléments natifs (`button`, `dialog`), contour de focus, listes déroulantes accessibles | ✅ |
| **ENF06** | Accessibilité | Contenu compréhensible par les **lecteurs d'écran** | Textes alternatifs, `aria-label`, libellés masqués visuellement, étoiles décrites (« 4 sur 5 ») | ✅ |
| **ENF07** | Accessibilité | Respect des préférences du système | Animations désactivées si « réduire les animations » est actif ; thèmes clair et sombre contrastés | ✅ |
| **ENF08** | Sécurité | Protection contre XSS, CSRF, injection SQL, clickjacking, force brute, fichiers piégés | CSP stricte avec nonce, CSRF, ORM, `X-Frame-Options: DENY`, verrouillage, limitation, contrôle des signatures | ✅ |
| **ENF09** | Sécurité | Confidentialité des données | Secrets dans `.env` ; métadonnées GPS des photos supprimées ; noms de fichiers aléatoires ; HTTPS et HSTS en production | ✅ |
| **ENF10** | Fiabilité | Aucune incohérence financière | Transactions, verrous de ligne, idempotence des paiements, grand livre en lecture seule | ✅ |
| **ENF11** | Fiabilité | Une erreur secondaire ne bloque jamais la page | Rappels isolés (`try/except` journalisé), pages d'erreur 403, 404, 429 et 500 dédiées | ✅ |
| **ENF12** | Maintenabilité | Code testé et documenté | 587 tests automatiques ; logique métier isolée dans les services ; docstrings en français | ✅ |
| **ENF13** | Maintenabilité | Peu de dépendances | 3 dépendances Python (Django, Pillow, mysqlclient) | ✅ |
| **ENF14** | Localisation | Interface en français, montants en FCFA, heure du Cameroun | `LANGUAGE_CODE = "fr"`, filtre `xaf`, `TIME_ZONE = "Africa/Douala"`, numéros Mobile Money camerounais | ✅ |
| **ENF15** | Compatibilité | Navigateurs modernes sur ordinateur et smartphone | Vérifié sous Chromium (Chrome, Edge) ; Safari et iPhone restent à valider | 🟡 |
| **ENF17** | Portabilité | Même code sur MySQL et SQLite | Règles d'unicité par colonnes calculées, requêtes compatibles ; les tests passent sur les deux bases | ✅ |
| **ENF16** | Évolutivité | Passage en production sans réécriture | Configuration par variables d'environnement ; base MySQL ou SQLite au choix par simple réglage ; passerelle de paiement isolée | ✅ |

## Temps de réponse mesurés

Mesures réalisées sur les données de démonstration : 5 requêtes par page après une requête de chauffe, en mode **développement** (`DEBUG=1`, serveur `runserver`, base **MySQL 8.4**, ordinateur local). Le temps indiqué est celui de la génération complète de la page par le serveur.

| Page | Utilisateur | Temps médian | Taille HTML |
|---|---|--:|--:|
| Accueil `/` | Visiteur | 134 ms | 83 Ko |
| Coachs `/coachs/` | Visiteur | 60 ms | 28 Ko |
| Espaces `/espaces/` | Visiteur | 74 ms | 25 Ko |
| Boutique `/boutique/` | Visiteur | 85 ms | 42 Ko |
| Événements `/evenements/` | Visiteur | 91 ms | 27 Ko |
| Fil d'actualité `/publications/` | Sportif | 205 ms | 87 Ko |
| Mon espace `/mon-espace/` | Sportif | 136 ms | 51 Ko |
| Fiche espace et réservation | Sportif | 110 ms | 48 Ko |
| Fiche produit | Sportif | 94 ms | 37 Ko |
| Discussion privée | Sportif | 125 ms | 41 Ko |
| Recherche globale | Sportif | 130 ms | 45 Ko |
| Espace pro (tableau de bord) | Coach | 157 ms | 51 Ko |
| Statistiques en direct (JSON) | Coach | 58 ms | 6 Ko |
| Back-office (vue 360°) | Équipe | 137 ms | 67 Ko |
| Rafraîchissement du back-office (JSON) | Équipe | 33 ms | < 1 Ko |

> [!TIP]
> **Toutes les pages respectent l'objectif de 1 seconde**, la plus lourde (le fil d'actualité, qui classe les publications) restant à 0,21 s. En production (`DEBUG=0`, serveur d'application), ces temps diminuent encore : le mode développement ajoute des vérifications à chaque requête.

## Contraintes de réalisation

| Domaine | Contrainte retenue |
|---|---|
| Langage et framework | Python 3.12+ et Django 6.1 |
| Base de données | MySQL 8.4 (moteur InnoDB) en développement comme en production ; SQLite en option pour une démonstration sans serveur |
| Interface | HTML rendu côté serveur, CSS natif à jetons de design, JavaScript natif en modules ; aucun framework |
| Identité visuelle | Noir `#050505`, vert citron `#b8ff4f`, police Archivo, photographie de sport en noir et blanc (chaque image peut repasser en couleur depuis le back-office) |
| Paiement | Interface unique pour MTN Mobile Money, Orange Money et carte ; passerelle simulée en développement |
| Fichiers envoyés | Photos 5 Mo, vidéos 30 Mo, audio 10 Mo, PDF 10 Mo ; contrôle de la vraie nature du fichier |
| Qualité | Au moins 190 tests automatiques exigés (587 livrés) ; `manage.py check` sans erreur |
| Sécurité | Aucun script ni style en ligne (CSP stricte) ; aucun secret dans le code ni dans Git |

<div style="page-break-after: always;"></div>

# Diagrammes de cas d'utilisation

Mermaid ne propose pas de notation UML dédiée aux cas d'utilisation : les diagrammes suivants en reprennent les conventions, avec les **acteurs** à gauche, les **cas d'utilisation** (ovales) dans la frontière du **système MITRUN**, et en pointillés les relations « est un », « inclut » et « étend ».

## Visiteur et sportif

```mermaid
flowchart LR
  V(["Visiteur"])
  S(["Sportif"])
  OP(["Opérateur<br/>de paiement"])
  S -. "est un" .-> V
  subgraph SYS["Système MITRUN"]
    direction TB
    U1(["Consulter le catalogue"])
    U2(["Créer un compte, se connecter"])
    U3(["Vérifier un reçu"])
    U4(["Gérer profil et abonnements"])
    U5(["Publier, commenter, partager"])
    U6(["Stories"])
    U7(["Messagerie"])
    U8(["Rejoindre une communauté"])
    U9(["Souscrire à une offre"])
    U10(["Réserver un créneau"])
    U11(["Acheter en boutique"])
    U12(["S'inscrire à un événement"])
    U13(["Payer, recevoir un reçu"])
    U14(["Noter un coach, un espace"])
    U15(["Demander une activité pro"])
    U16(["Cotisation d'équipe"])
  end
  V --- U1 & U2 & U3
  S --- U4 & U5 & U6 & U7 & U8 & U9 & U10 & U11 & U12 & U14 & U15 & U16
  U9 & U10 & U11 & U16 -. "inclut" .-> U13
  U16 -. "étend" .-> U10
  U12 -. "étend" .-> U13
  U13 --- OP
```

## Professionnels

Chaque professionnel **est un sportif** : il garde tous les cas d'utilisation du diagramme précédent et y ajoute ceux de son activité.

```mermaid
flowchart LR
  C(["Coach"])
  G(["Gestionnaire"])
  VD(["Vendeur"])
  O(["Organisateur"])
  subgraph PRO["Espace pro"]
    direction TB
    P1(["Changer de mode"])
    P2(["Revenus et statistiques"])
    P3(["Booster, badge Vérifié"])
    P4(["Offres et séances"])
    P5(["Espaces et créneaux"])
    P6(["Traiter les réservations"])
    P7(["Produits et stock"])
    P8(["Traiter les commandes"])
    P9(["Gérer les événements"])
  end
  C --- P1 & P2 & P3 & P4
  G --- P1 & P2 & P5 & P6
  VD --- P1 & P2 & P7 & P8
  O --- P1 & P2 & P9
```

## Équipe MITRUN

```mermaid
flowchart LR
  E(["Équipe MITRUN"])
  subgraph BO["Back-office"]
    direction TB
    A1(["Indicateurs 360°"])
    A2(["Valider demandes pro et badges"])
    A3(["Modérer les signalements"])
    A4(["Paramètres économiques"])
    A5(["Médiathèque : remplacer,<br/>annuler, restaurer"])
    A6(["32 sections et journal d'audit"])
    A7(["Couleur ou noir et blanc"])
    A8(["Statistiques par rubrique"])
    A9(["Auteurs, événements<br/>à l'accueil"])
  end
  E --- A1 & A2 & A3 & A4 & A5 & A6 & A7 & A8 & A9
```

## Description des cas d'utilisation principaux

| Cas d'utilisation | Acteur | Préconditions | Scénario nominal | Postconditions |
|---|---|---|---|---|
| Réserver un créneau | Sportif | Connecté ; espace publié | Choisit jour, heure, durée → paie → le gestionnaire confirme | Réservation confirmée, reçu émis, rappel la veille |
| Souscrire à une offre | Sportif | Connecté ; offre proposée ; pas sa propre offre | Ouvre l'offre → S'abonner → paie | Souscription active, séances disponibles |
| Acheter un article | Sportif | Produit visible et en stock | Panier → commande → adresse → paiement | Commande payée, stock réservé, vendeur notifié |
| Demander une activité pro | Sportif | Connecté ; activité non déjà validée | Choisit l'activité → détaille → accepte les conditions pro → envoie | Demande en attente, équipe notifiée |
| Valider une demande pro | Équipe | Demande en attente | Lit la demande → accepte ou refuse avec un message | Activité validée (mode disponible) ou refus notifié |
| Modérer un signalement | Équipe | Contenu signalé | Lit le contenu et les motifs → classe sans suite ou masque | Signalements traités, historique enregistré |
| Payer à plusieurs (cotisation d'équipe) | Sportif (capitaine), coéquipiers | Connecté ; créneau libre | Le capitaine choisit « Cotisation d'équipe », le nombre de joueurs et la date limite → partage le lien → chacun paie sa part | Somme réunie : réservation réglée, à confirmer par le gestionnaire ; sinon, tout le monde remboursé et créneau libéré |
| Remplacer une image du site | Équipe | Connecté avec un compte équipe | Ouvre la médiathèque → choisit un fichier (aperçu) → envoie ; peut annuler, restaurer l'original, choisir couleur ou noir et blanc | Nouvelle image en ligne, ancienne gardée dans l'historique, action inscrite au journal d'audit |

<div style="page-break-after: always;"></div>

# Diagrammes entité-association

## Lecture des diagrammes

La base de données compte **60 tables**, présentées par domaine pour rester lisibles. Chaque boîte est une table : sa **clé primaire** (PK), ses **clés étrangères** (FK) et ses principaux champs métier. Une table d'un autre domaine apparaît sous forme réduite, avec sa seule clé.

| Symbole | Cardinalité | Exemple dans MITRUN |
|---|---|---|
| `\|\|--o{` | Un-à-plusieurs, lien obligatoire | Un espace a zéro ou plusieurs réservations ; une réservation appartient à exactement un espace |
| `\|o--o{` | Un-à-plusieurs, lien facultatif | Une offre peut être liée à un espace (offre d'un gestionnaire) ou à aucun |
| `\|o--o\|` | Un-à-un, facultatif | Une réservation a au plus un paiement, et un paiement règle au plus une réservation |
| `}o--o{` | Plusieurs-à-plusieurs | (non utilisé : MITRUN passe par des tables d'association explicites, comme `Follow` ou `CommunityMembership`) |

Le dictionnaire de données complet (chaque champ, son type et ses contraintes) figure en annexe A du dossier technique.

## Comptes, profils et notifications

<!-- auto:erd-comptes:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  User {
    bigint id PK
    string username
    string email
    string role
    bigint referred_by_id FK
  }
  LoginThrottle {
    bigint id PK
  }
  Profile {
    bigint id PK
    bigint user_id FK
  }
  Follow {
    bigint id PK
    bigint follower_id FK
    bigint following_id FK
  }
  Notification {
    bigint id PK
    bigint recipient_id FK
    string kind
    string title
  }
  User |o--o{ User : "referred_by"
  User ||--o| Profile : "user"
  User ||--o{ Follow : "follower"
  User ||--o{ Follow : "following"
  User ||--o{ Notification : "recipient"
```

<!-- auto:erd-comptes:end -->

## Activités professionnelles

<!-- auto:erd-pro:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  ProfessionalApplication {
    bigint id PK
    bigint user_id FK
    string status
    bigint reviewed_by_id FK
  }
  CoachProfile {
    bigint id PK
    bigint application_id FK
    bigint user_id FK
  }
  FacilityManagerProfile {
    bigint id PK
    bigint application_id FK
    bigint user_id FK
  }
  SellerProfile {
    bigint id PK
    bigint application_id FK
    bigint user_id FK
  }
  OrganizerProfile {
    bigint id PK
    bigint application_id FK
    bigint user_id FK
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User ||--o{ ProfessionalApplication : "user"
  User |o--o{ ProfessionalApplication : "reviewed_by"
  ProfessionalApplication |o--o| CoachProfile : "application"
  User ||--o| CoachProfile : "user"
  ProfessionalApplication |o--o| FacilityManagerProfile : "application"
  User ||--o| FacilityManagerProfile : "user"
  ProfessionalApplication |o--o| SellerProfile : "application"
  User ||--o| SellerProfile : "user"
  ProfessionalApplication |o--o| OrganizerProfile : "application"
  User ||--o| OrganizerProfile : "user"
```

<!-- auto:erd-pro:end -->

## Paiements, grand livre et reçus

<!-- auto:erd-finance:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  Payment {
    bigint id PK
    string reference
    bigint payer_id FK
    bigint beneficiary_id FK
    string purpose
    decimal amount
    bigint content_type_id FK
    string method
    string status
  }
  PlatformSettings {
    bigint id PK
    decimal commission_rate
  }
  LedgerEntry {
    bigint id PK
    bigint payment_id FK
    string kind
    bigint beneficiary_id FK
    decimal gross
    decimal commission
    decimal net
    decimal commission_rate
  }
  Receipt {
    bigint id PK
    string number
    bigint payment_id FK
    decimal amount
    decimal commission
    decimal net
  }
  ContentType {
    bigint id PK "table d'une autre partie"
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User ||--o{ Payment : "payer"
  User |o--o{ Payment : "beneficiary"
  ContentType |o--o{ Payment : "content_type"
  Payment ||--o| LedgerEntry : "payment"
  User |o--o{ LedgerEntry : "beneficiary"
  Payment ||--o| Receipt : "payment"
```

<!-- auto:erd-finance:end -->

Le `Payment` est **générique** : grâce aux champs `content_type` et `object_id` (lien générique de Django), un même paiement peut régler une commande, une réservation, une inscription, une souscription, un Booster ou un badge Vérifié. Chaque paiement réussi donne exactement **une écriture au grand livre** (`LedgerEntry`) et **un reçu** (`Receipt`).

## Options payantes et parrainage

<!-- auto:erd-options:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  BoostSubscription {
    bigint id PK
    bigint user_id FK
    bigint payment_id FK
    datetime starts_at
    datetime ends_at
  }
  VerificationRequest {
    bigint id PK
    bigint user_id FK
    string status
    bigint payment_id FK
    datetime starts_at
    datetime ends_at
    bigint reviewed_by_id FK
  }
  ReferralReward {
    bigint id PK
    bigint sponsor_id FK
    bigint referee_id FK
    bigint payment_id FK
    decimal amount
    string status
  }
  ProClick {
    bigint id PK
    string kind
    bigint owner_id FK
  }
  Payment {
    bigint id PK "table d'une autre partie"
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User ||--o{ BoostSubscription : "user"
  Payment ||--o| BoostSubscription : "payment"
  User ||--o{ VerificationRequest : "user"
  Payment |o--o| VerificationRequest : "payment"
  User |o--o{ VerificationRequest : "reviewed_by"
  User ||--o{ ReferralReward : "sponsor"
  User ||--o| ReferralReward : "referee"
  Payment ||--o{ ReferralReward : "payment"
  User ||--o{ ProClick : "owner"
```

<!-- auto:erd-options:end -->

## Espaces, réservations, avis et offres

<!-- auto:erd-activites:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  Facility {
    bigint id PK
    bigint manager_id FK
    string name
    string kind
    int capacity
    int hourly_price
    string status
  }
  Booking {
    bigint id PK
    bigint facility_id FK
    bigint client_id FK
    datetime start_at
    datetime end_at
    int hours
    decimal price
    string status
    bigint payment_id FK
  }
  TeamCollection {
    bigint id PK
    bigint booking_id FK
    bigint captain_id FK
    string status
  }
  Review {
    bigint id PK
    bigint author_id FK
    bigint pro_id FK
    int rating
  }
  Offer {
    bigint id PK
    bigint owner_id FK
    string kind
    bigint facility_id FK
    string title
    int price
    int sessions
  }
  OfferPurchase {
    bigint id PK
    bigint offer_id FK
    bigint member_id FK
    bigint payment_id FK
    string status
    string title
    decimal price
    datetime starts_at
    datetime ends_at
  }
  Payment {
    bigint id PK "table d'une autre partie"
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User ||--o{ Facility : "manager"
  Facility ||--o{ Booking : "facility"
  User ||--o{ Booking : "client"
  Payment |o--o| Booking : "payment"
  Booking ||--o| TeamCollection : "booking"
  User ||--o{ TeamCollection : "captain"
  User ||--o{ Review : "author"
  User ||--o{ Review : "pro"
  User ||--o{ Offer : "owner"
  Facility |o--o{ Offer : "facility"
  Offer ||--o{ OfferPurchase : "offer"
  User ||--o{ OfferPurchase : "member"
  Payment |o--o| OfferPurchase : "payment"
```

<!-- auto:erd-activites:end -->

## Boutique

<!-- auto:erd-boutique:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "TB"}}}%%
erDiagram
  Category {
    bigint id PK
    string name
    string slug
  }
  Shop {
    bigint id PK
    bigint owner_id FK
    string name
    string slug
  }
  Product {
    bigint id PK
    bigint shop_id FK
    string name
    bigint category_id FK
    int price
    int stock
  }
  ProductImage {
    bigint id PK
    bigint product_id FK
  }
  CartItem {
    bigint id PK
    bigint user_id FK
    bigint product_id FK
    int quantity
  }
  Order {
    bigint id PK
    string reference
    bigint buyer_id FK
    bigint shop_id FK
    bigint payment_id FK
    string status
    int total
  }
  OrderItem {
    bigint id PK
    bigint order_id FK
    bigint product_id FK
    string name
    int quantity
  }
  Payment {
    bigint id PK "table d'une autre partie"
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User ||--o| Shop : "owner"
  Shop ||--o{ Product : "shop"
  Category ||--o{ Product : "category"
  Product ||--o{ ProductImage : "product"
  User ||--o{ CartItem : "user"
  Product ||--o{ CartItem : "product"
  User ||--o{ Order : "buyer"
  Shop ||--o{ Order : "shop"
  Payment |o--o| Order : "payment"
  Order ||--o{ OrderItem : "order"
  Product |o--o{ OrderItem : "product"
```

<!-- auto:erd-boutique:end -->

## Publications, commentaires et j'aime

<!-- auto:erd-publications:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  Post {
    bigint id PK
    bigint author_id FK
    string kind
    text text
    bigint shared_from_id FK
    bigint product_id FK
    bigint facility_id FK
    bigint offer_id FK
  }
  PostMedia {
    bigint id PK
    bigint post_id FK
    string kind
  }
  PostLike {
    bigint id PK
    bigint post_id FK
    bigint user_id FK
  }
  Comment {
    bigint id PK
    bigint post_id FK
    bigint author_id FK
    bigint parent_id FK
    bigint reply_to_id FK
    text text
  }
  CommentLike {
    bigint id PK
    bigint comment_id FK
    bigint user_id FK
  }
  Facility {
    bigint id PK "table d'une autre partie"
  }
  Offer {
    bigint id PK "table d'une autre partie"
  }
  Product {
    bigint id PK "table d'une autre partie"
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User ||--o{ Post : "author"
  Post |o--o{ Post : "shared_from"
  Product |o--o{ Post : "product"
  Facility |o--o{ Post : "facility"
  Offer |o--o{ Post : "offer"
  Post ||--o{ PostMedia : "post"
  Post ||--o{ PostLike : "post"
  User ||--o{ PostLike : "user"
  Post ||--o{ Comment : "post"
  User ||--o{ Comment : "author"
  Comment |o--o{ Comment : "parent"
  Comment |o--o{ Comment : "reply_to"
  Comment ||--o{ CommentLike : "comment"
  User ||--o{ CommentLike : "user"
```

<!-- auto:erd-publications:end -->

## Stories et modération

<!-- auto:erd-stories:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  Story {
    bigint id PK
    bigint author_id FK
    string kind
    string text
    datetime expires_at
  }
  StoryView {
    bigint id PK
    bigint story_id FK
    bigint viewer_id FK
  }
  StoryReaction {
    bigint id PK
    bigint story_id FK
    bigint user_id FK
  }
  Report {
    bigint id PK
    bigint reporter_id FK
    bigint content_type_id FK
    string reason
    string status
    bigint handled_by_id FK
  }
  ReportModerationHistory {
    bigint id PK
    bigint report_id FK
    bigint actor_id FK
    string action
  }
  ContentType {
    bigint id PK "table d'une autre partie"
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User ||--o{ Story : "author"
  Story ||--o{ StoryView : "story"
  User ||--o{ StoryView : "viewer"
  Story ||--o{ StoryReaction : "story"
  User ||--o{ StoryReaction : "user"
  User ||--o{ Report : "reporter"
  ContentType ||--o{ Report : "content_type"
  User |o--o{ Report : "handled_by"
  Report ||--o{ ReportModerationHistory : "report"
  User |o--o{ ReportModerationHistory : "actor"
```

<!-- auto:erd-stories:end -->

## Communautés, messagerie et événements

<!-- auto:erd-communaute:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  Community {
    bigint id PK
    string name
    string slug
    bigint creator_id FK
  }
  CommunityMembership {
    bigint id PK
    bigint community_id FK
    bigint user_id FK
    string role
    string status
  }
  Conversation {
    bigint id PK
    string kind
    bigint community_id FK
  }
  ConversationMember {
    bigint id PK
    bigint conversation_id FK
    bigint user_id FK
  }
  Message {
    bigint id PK
    bigint conversation_id FK
    bigint sender_id FK
    string kind
    text text
    bigint reply_to_id FK
  }
  SportEvent {
    bigint id PK
    bigint organizer_id FK
    string title
    string slug
    datetime starts_at
    datetime ends_at
    int capacity
    int price
    string status
  }
  EventRegistration {
    bigint id PK
    bigint event_id FK
    bigint member_id FK
    bigint payment_id FK
    string status
    int price
  }
  FeaturedEvent {
    bigint id PK
    bigint event_id FK
    datetime starts_at
    datetime ends_at
    bigint added_by_id FK
  }
  Payment {
    bigint id PK "table d'une autre partie"
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User ||--o{ Community : "creator"
  Community ||--o{ CommunityMembership : "community"
  User ||--o{ CommunityMembership : "user"
  Community |o--o| Conversation : "community"
  Conversation ||--o{ ConversationMember : "conversation"
  User ||--o{ ConversationMember : "user"
  Conversation ||--o{ Message : "conversation"
  User ||--o{ Message : "sender"
  Message |o--o{ Message : "reply_to"
  User ||--o{ SportEvent : "organizer"
  SportEvent ||--o{ EventRegistration : "event"
  User ||--o{ EventRegistration : "member"
  Payment |o--o| EventRegistration : "payment"
  SportEvent ||--o{ FeaturedEvent : "event"
  User |o--o{ FeaturedEvent : "added_by"
```

<!-- auto:erd-communaute:end -->

## Socle : audit, rappels et contenus du site

<!-- auto:erd-socle:start -->

```mermaid
%%{init: {"er": {"layoutDirection": "LR"}}}%%
erDiagram
  AuditLog {
    bigint id PK
    bigint actor_id FK
    string action
  }
  ReminderLog {
    bigint id PK
    bigint user_id FK
    string kind
  }
  SiteAsset {
    bigint id PK
    string key
    bigint previous_version_id FK
  }
  SiteAssetVersion {
    bigint id PK
    bigint asset_id FK
    bigint created_by_id FK
  }
  ImageDisplay {
    bigint id PK
    bigint content_type_id FK
    bigint updated_by_id FK
  }
  ImageSlot {
    bigint id PK
    bigint content_type_id FK
  }
  ImageVersion {
    bigint id PK
    bigint slot_id FK
    string name
    bigint created_by_id FK
  }
  SiteBanner {
    bigint id PK
    string page
    string title
    string text
  }
  FeaturedItem {
    bigint id PK
    string title
    string text
    datetime starts_at
    datetime ends_at
  }
  AboutAuthor {
    bigint id PK
    string role
  }
  ContactMessage {
    bigint id PK
    string name
    string email
    bigint user_id FK
  }
  ContentType {
    bigint id PK "table d'une autre partie"
  }
  User {
    bigint id PK "table d'une autre partie"
  }
  User |o--o{ AuditLog : "actor"
  User ||--o{ ReminderLog : "user"
  SiteAssetVersion |o--o{ SiteAsset : "previous_version"
  SiteAsset ||--o{ SiteAssetVersion : "asset"
  User |o--o{ SiteAssetVersion : "created_by"
  ContentType ||--o{ ImageDisplay : "content_type"
  User |o--o{ ImageDisplay : "updated_by"
  ContentType ||--o{ ImageSlot : "content_type"
  ImageSlot ||--o{ ImageVersion : "slot"
  User |o--o{ ImageVersion : "created_by"
  User |o--o{ ContactMessage : "user"
```

<!-- auto:erd-socle:end -->

<div style="page-break-after: always;"></div>

# Diagramme de séquence : une réservation de bout en bout

## Scénario nominal

Le diagramme suit une réservation réelle dans le code, de la demande de créneau à la notification de confirmation. Les noms des fonctions sont ceux du code source (`bookings/services.py`, `payments/services.py`, `finance/receivers.py`). Pour rester lisible, il est présenté en deux temps : **la demande et le choix du paiement** (étapes 1 à 12), puis **la validation du paiement et la confirmation** (étapes 13 à 25).

### Première partie : demande de créneau et paiement

```mermaid
%%{init: {"sequence": {"wrap": true, "width": 100, "actorMargin": 12, "messageMargin": 26, "boxMargin": 6, "noteMargin": 6}}}%%
sequenceDiagram
  autonumber
  actor C as Sportif (navigateur)
  participant V as Vues Django
  participant B as bookings
  participant P as payments
  participant F as finance
  participant NO as notifications
  actor M as Gestionnaire
  C->>V: GET disponibilités du jour
  V->>B: day_availability()
  B-->>C: Heures libres (JSON)
  C->>V: POST reserver/ (heure, durée)
  V->>B: create_booking()
  activate B
  Note over B: Transaction, verrou<br/>pas de chevauchement (RG07)
  B->>P: create_payment()
  P-->>B: Paiement en attente
  B->>NO: Client : payer sous 30 min
  deactivate B
  V-->>C: Redirection vers le paiement
  C->>V: POST paiement/ (MTN, Orange, carte)
  V->>P: choose_method()
  V-->>C: Redirection passerelle
```

### Seconde partie : validation du paiement et confirmation

```mermaid
%%{init: {"sequence": {"wrap": true, "width": 100, "actorMargin": 12, "messageMargin": 26, "boxMargin": 6, "noteMargin": 6}}}%%
sequenceDiagram
  autonumber 13
  actor C as Sportif (navigateur)
  participant V as Vues Django
  participant B as bookings
  participant P as payments
  participant F as finance
  participant NO as notifications
  actor M as Gestionnaire
  C->>V: POST passerelle/ « Paiement réussi »
  V->>P: complete_payment()
  activate P
  Note over P: Verrou, idempotence (RG16)
  P->>F: Signal payment_succeeded
  F->>F: Grand livre, commission, reçu (RG11, RG17)
  F->>B: on_payment_success()
  B->>NO: Gestionnaire : à confirmer
  F->>NO: Client : reçu
  F->>NO: Gestionnaire : paiement reçu
  deactivate P
  V-->>C: Page de succès et reçu
  M->>V: POST action/ (confirmer)
  V->>B: confirm_booking()
  B->>NO: Client : confirmée
  NO-->>C: Notification puis rappel (RG18)
```

## Étapes clés

| Étapes | Ce qui se passe | Garantie |
|:-:|---|---|
| 1 – 3 | Le calendrier charge les heures libres du jour choisi, sans recharger la page | Créneaux déjà pris affichés en orange |
| 4 – 9 | La réservation est créée **en attente**, avec un paiement en attente ; le client a 30 minutes pour payer | Verrou sur l'espace : deux clients ne peuvent pas prendre le même créneau |
| 10 – 12 | Le client choisit son moyen de paiement | Numéro Mobile Money camerounais vérifié |
| 13 – 21 | La passerelle confirme ; le signal déclenche **une seule fois** grand livre, reçu, activation et notifications | Idempotence : un double clic ne débite pas deux fois |
| 22 – 25 | Le gestionnaire confirme ; le client est notifié, puis reçoit un rappel la veille | Seule une réservation payée peut être confirmée |

## Scénarios alternatifs

| Situation | Comportement du système |
|---|---|
| Le créneau est pris entre-temps | `create_booking` refuse : « Ce créneau vient d'être réservé. Choisissez une autre heure. » |
| Paiement échoué | Le paiement passe « échoué » ; le client peut **réessayer** ou changer de moyen de paiement |
| Paiement annulé | La réservation est annulée par le système et le créneau libéré |
| Pas de paiement sous 30 minutes | Le créneau est libéré automatiquement (`release_expired_holds`) |
| Paiement arrivé après l'expiration | Le client est **remboursé automatiquement** |
| Le gestionnaire refuse | Refus motivé obligatoire, remboursement automatique, client notifié |
| Le client annule plus de 24 h avant | Annulation gratuite et remboursement automatique |
| Le client veut annuler moins de 24 h avant | Refusé ; seul le gestionnaire peut annuler (et rembourser) |

<div style="page-break-after: always;"></div>

# Diagramme d'architecture système

## Vue globale des flux

```mermaid
flowchart TB
  CL["Navigateurs<br/>ordinateur et smartphone"]
  WS["Serveur web HTTPS<br/>Nginx · runserver"]
  subgraph DJ["Django 6.1 · MITRUN"]
    direction LR
    MW["Intergiciels<br/>sécurité, session"] --> VW["Routes et vues<br/>196 routes"] --> SV["Services<br/>RG01 à RG21"] --> ORM["ORM<br/>60 modèles"]
  end
  DB[("Base de données<br/>MySQL 8.4 · InnoDB")]
  ST[("Statiques<br/>CSS, JS, images")]
  ME[("Médias<br/>fichiers envoyés")]
  CA[("Cache")]
  PAY["Paiement<br/>simulé · MTN, Orange"]
  MAIL["E-mail SMTP"]
  CRON["Rappels<br/>toutes les 10 min"]
  CL -- HTTPS --> WS
  WS --> ST
  WS --> MW
  ORM --> DB
  SV --> ME
  MW --> CA
  SV <--> PAY
  SV --> MAIL
  CRON --> SV
```

## Description des flux

| Flux | Description |
|---|---|
| Navigateur → serveur web | Toutes les requêtes passent en **HTTPS** en production (redirection et HSTS) |
| Serveur web → fichiers statiques | CSS, JavaScript et images sont servis directement, sans passer par Django |
| Intergiciels | Chaque requête est sécurisée (HTTPS, CSP, CSRF, session, authentification, mode actif) avant d'atteindre une vue |
| Vues → services | Les vues contrôlent les droits et valident les saisies ; les services appliquent les règles métier |
| Services → ORM → base de données | Toutes les écritures passent par des **transactions** ; l'ORM empêche l'injection SQL |
| Services → fichiers envoyés | Photos réencodées et vidéos contrôlées avant d'être enregistrées dans `media/` |
| Intergiciels → cache | La limitation des requêtes et les visuels du site utilisent le cache |
| Services ↔ passerelle de paiement | Création du paiement puis réponse de l'opérateur ; simulée dans cette version, prête pour les API réelles |
| Services → SMTP | E-mails de réinitialisation du mot de passe et formulaire de contact |
| Planificateur → services | Rappels automatiques et libération des créneaux, commandes et inscriptions non payés |

## Déploiement cible

| Élément | Développement et soutenance | Production recommandée |
|---|---|---|
| Serveur | `python manage.py runserver` | Gunicorn derrière Nginx, HTTPS |
| Base de données | MySQL 8.4 sous WAMP (SQLite en option) | MySQL 8.4 chez l'hébergeur, sauvegardes quotidiennes |
| Cache | Cache mémoire de Django | Redis |
| Paiement | Passerelle simulée | API MTN Mobile Money, Orange Money, prestataire carte |
| E-mails | Affichés dans la console | Serveur SMTP |
| Tâches planifiées | Rappels déclenchés à la navigation | `mitrun_rappels` toutes les 10 minutes |
