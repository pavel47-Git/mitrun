---
titre: MITRUN
accroche: Creative Sport Ecosystem
document: Rapport de projet officiel
sous_titre: Conception et réalisation d'une plateforme web sportive intégrée pour le Cameroun — réseau social, coachs, espaces sportifs, boutique, événements, espace professionnel et back-office
auteur: GOUDJO Arsène Pavel
etablissement: LocalHost Academy
formation: Formation en développement web Fullstack Python
promotion: Promotion de juillet 2026
encadreur: Ngamaleu Donard
date: Décembre 2026
pied: MITRUN · Rapport de projet
---

<!-- cover:start -->

# MITRUN — CREATIVE SPORT ECOSYSTEM

**Rapport de projet officiel**

*Conception et réalisation d'une plateforme web sportive intégrée pour le Cameroun — réseau social, coachs, espaces sportifs, boutique, événements, espace professionnel et back-office*

| | |
|---|---|
| **Auteur** | GOUDJO Arsène Pavel |
| **Établissement** | LocalHost Academy |
| **Formation** | Formation en développement web Fullstack Python |
| **Promotion** | Promotion de juillet 2026 |
| **Encadreur** | Ngamaleu Donard |
| **Soutenance** | Décembre 2026 |

*Rapport présenté en vue de la soutenance de fin de formation.*

<!-- cover:end -->

<div style="page-break-after: always;"></div>

## Remerciements {.unnumbered}

Ce projet n'aurait pas vu le jour sans l'accompagnement de plusieurs personnes, à qui j'adresse mes sincères remerciements.

À **Ngamaleu Donard**, mon encadreur, pour sa disponibilité, la justesse de ses conseils et l'exigence avec laquelle il a suivi l'avancement de MITRUN, de la première maquette jusqu'à la recette finale.

À l'équipe pédagogique de **LocalHost Academy**, pour la qualité de la formation en développement web Fullstack Python, qui m'a donné les bases techniques et la méthode nécessaires pour mener un projet de cette ampleur.

Aux membres de ma promotion, pour les échanges, les relectures et l'entraide tout au long de la formation.

Enfin, à ma famille et à mes proches, pour leur soutien constant.

<div style="page-break-after: always;"></div>

## Sommaire {.unnumbered}

<!-- toc -->

<div style="page-break-after: always;"></div>

## Sigles et abréviations {.unnumbered}

| Sigle | Signification |
|---|---|
| **AJAX** | Échange avec le serveur sans recharger la page (*Asynchronous JavaScript and XML*) |
| **CB** | Carte bancaire |
| **CSP** | Politique de sécurité du contenu (*Content Security Policy*) : liste blanche des scripts et styles autorisés |
| **CSRF** | Falsification de requête intersites (*Cross-Site Request Forgery*) |
| **CSV** | Fichier de données tabulaires, ouvrable dans un tableur |
| **ERP** | Progiciel de gestion intégré (*Enterprise Resource Planning*) ; ici, l'espace professionnel |
| **FCFA / XAF** | Franc CFA de l'Afrique centrale (code ISO 4217 : XAF) |
| **HSTS** | Obligation pour le navigateur d'utiliser HTTPS (*HTTP Strict Transport Security*) |
| **HTTPS** | Protocole web chiffré |
| **KPI** | Indicateur clé de performance (*Key Performance Indicator*) |
| **MoMo** | MTN Mobile Money |
| **MVT** | Architecture Modèle – Vue – Gabarit (*Model – View – Template*) de Django |
| **OG** | Open Graph : balises qui produisent l'aperçu d'un lien partagé |
| **ORM** | Couche d'accès à la base de données par objets (*Object-Relational Mapping*) |
| **QR code** | Code-barres en deux dimensions lisible par un smartphone |
| **RG** | Règle de gestion (règle métier numérotée du cahier des charges) |
| **SQL** | Langage d'interrogation des bases de données relationnelles |
| **UI / UX** | Interface utilisateur / expérience utilisateur |

<div style="page-break-after: always;"></div>

# Résumé exécutif — Executive Summary

## Résumé (français)

**MITRUN — Creative Sport Ecosystem** est une plateforme web qui réunit, en un seul lieu, tout l'écosystème du sport amateur et professionnel au Cameroun : les **sportifs**, les **coachs**, les **gestionnaires d'espaces sportifs**, les **vendeurs d'articles de sport** et les **organisateurs d'événements**. Aujourd'hui, ces acteurs se cherchent sur des groupes WhatsApp, des pages Facebook et par le bouche-à-oreille ; les réservations se font par téléphone, les paiements en espèces ou par Mobile Money sans reçu, et aucun professionnel ne dispose d'outils simples pour suivre son activité.

MITRUN répond à ce problème par un **écosystème intégré** : un réseau social sportif (publications, stories, commentaires, communautés, messagerie privée et de groupe), un annuaire de coachs et d'espaces avec **réservation en ligne**, une **boutique** multi-vendeurs, un module d'**événements**, et des **paiements** par **MTN Mobile Money, Orange Money et carte bancaire** (simulés dans cette version), avec **reçus vérifiables par QR code**. Chaque membre reste un sportif et peut ajouter une ou plusieurs **activités professionnelles** validées par l'équipe ; un **sélecteur de mode** lui permet de basculer instantanément vers son **espace pro**, qui affiche ses revenus et ses indicateurs en direct. L'équipe MITRUN pilote l'ensemble depuis un **back-office** de 32 sections, avec tableau de bord à 360°, statistiques par rubrique, modération, paramètres économiques et une médiathèque qui gère toutes les images du site sans code (historique, retour à l'original, affichage en couleur ou en noir et blanc).

La solution est développée en **Python / Django 6.1**, avec une base **MySQL 8.4** (SQLite reste possible pour une démonstration sans serveur), un design system en CSS natif et des modules JavaScript sans framework. Elle compte **19 applications Django**, **60 modèles de données**, **196 routes** et **158 gabarits**. Sa fiabilité est garantie par **587 tests automatiques, tous au vert**, et par une recette manuelle des parcours critiques. La sécurité a été traitée dès la conception : politique CSP stricte, protection CSRF, limitation des requêtes, verrouillage des connexions, contrôle de la vraie nature des fichiers envoyés et journal d'audit.

Le modèle économique repose sur une **commission de 5 %** prélevée après une période de démarrage offerte, sur des services de visibilité (**Booster** à 2 500 FCFA, **badge Vérifié** à 1 250 FCFA) et sur un programme de **parrainage**. Les prochaines étapes sont le branchement des API de paiement réelles, la mise en ligne sur un hébergement MySQL, le temps réel par WebSocket et une application mobile.

**Mots-clés :** plateforme sportive, écosystème numérique, Django, Python, réseau social, réservation en ligne, marketplace, Mobile Money, Cameroun, back-office, tests automatisés, sécurité web.

## Executive Summary (English)

**MITRUN — Creative Sport Ecosystem** is a web platform that brings the entire Cameroonian sport ecosystem together in a single place: **athletes**, **coaches**, **sports facility managers**, **sporting goods sellers** and **event organizers**. Today, these players find each other through WhatsApp groups, Facebook pages and word of mouth; bookings are made over the phone, payments are made in cash or through Mobile Money without receipts, and professionals lack simple tools to monitor their business.

MITRUN addresses this problem with an **integrated ecosystem**: a sports social network (posts, stories, comments, communities, private and group messaging), a directory of coaches and facilities with **online booking**, a multi-vendor **shop**, an **events** module, and **payments** through **MTN Mobile Money, Orange Money and bank card** (simulated in this version), with **receipts that can be verified by QR code**. Every member remains an athlete and can add one or more **professional activities**, approved by the MITRUN team; a **mode switcher** lets them jump instantly to their **pro space**, which shows revenue and key indicators in real time. The MITRUN team runs the whole platform from a 32-section **back office**, with a 360° dashboard, statistics per area, moderation tools, economic settings and a media library that manages every image of the site without code (history, one-click restore, colour or black-and-white display).

The solution is built with **Python / Django 6.1**, a **MySQL 8.4** database (SQLite remains available for a serverless demo), a native CSS design system and framework-free JavaScript modules. It is made of **19 Django applications**, **60 data models**, **196 routes** and **158 templates**. Its reliability is backed by **587 automated tests, all passing**, and by a manual acceptance run of the critical user journeys. Security was addressed from the start: strict Content Security Policy, CSRF protection, rate limiting, login lockout, verification of the real type of uploaded files, and an audit log.

The business model relies on a **5% commission** charged after a free start period, on visibility services (**Booster** at 2,500 XAF, **Verified badge** at 1,250 XAF) and on a **referral** programme. Next steps include connecting real payment APIs, hosting the MySQL database in production, adding WebSocket real-time features and building a mobile app.

**Keywords:** sports platform, digital ecosystem, Django, Python, social network, online booking, marketplace, Mobile Money, Cameroon, back office, automated testing, web security.

<div class="kpis">
<div class="kpi"><strong>19</strong><span>applications Django</span></div>
<div class="kpi"><strong>60</strong><span>modèles de données</span></div>
<div class="kpi"><strong>587</strong><span>tests automatiques au vert</span></div>
<div class="kpi"><strong>32</strong><span>sections de back-office</span></div>
</div>

<div style="page-break-after: always;"></div>

# Introduction et contexte

## La digitalisation du sport : un mouvement mondial

En une décennie, la pratique sportive s'est profondément numérisée. Les sportifs enregistrent leurs sorties sur des applications, suivent des coachs sur les réseaux sociaux, réservent leurs cours ou leurs terrains en ligne et achètent leur équipement sur des boutiques web. Ce « sport connecté » repose sur trois promesses : **trouver** facilement le bon partenaire (coach, terrain, club), **s'organiser** sans friction (réservation, paiement, rappel) et **appartenir** à une communauté qui motive et donne de la visibilité.

Pour les professionnels du sport — coachs indépendants, gérants de complexes, boutiques spécialisées, organisateurs de courses ou de tournois — le numérique est devenu un levier de croissance : il leur permet de remplir leurs créneaux, d'encaisser sans manipuler d'espèces et de mesurer leur activité.

## La problématique au Cameroun

Au Cameroun, la pratique sportive est forte et populaire : football de quartier, running urbain à Douala et Yaoundé, fitness, arts martiaux, basket-ball. Pourtant, l'organisation de cet écosystème reste largement **informelle et fragmentée** :

- **Trouver un coach ou un terrain** passe par le bouche-à-oreille, des groupes WhatsApp ou des pages Facebook, sans information fiable sur les tarifs, les disponibilités ou la qualité ;
- **Réserver** se fait par téléphone, sans confirmation écrite ni règle d'annulation claire ;
- **Payer** se fait en espèces ou par Mobile Money de personne à personne, **sans reçu**, ce qui ne protège ni le client ni le professionnel ;
- **Les professionnels** n'ont aucun tableau de bord : ils ne savent pas combien ils gagnent par mois, quelle offre fonctionne ou d'où viennent leurs clients ;
- **Les événements sportifs** (courses, tournois) sont annoncés sur des affiches et des réseaux sociaux, avec des inscriptions gérées à la main ;
- **Les outils internationaux** existants traitent chacun une seule partie du besoin et ne sont pas pensés pour le marché local (langue, monnaie, moyens de paiement).

> [!IMPORTANT]
> **Problématique centrale :** comment offrir aux acteurs du sport camerounais une plateforme unique, fiable et adaptée aux usages locaux, qui réunisse la communauté, la réservation, l'achat et la gestion professionnelle, tout en garantissant la sécurité des échanges et des paiements ?

## Les opportunités économiques

Plusieurs tendances rendent ce projet pertinent et viable :

| Tendance | Ce qu'elle permet pour MITRUN |
|---|---|
| **Généralisation du Mobile Money** (MTN Mobile Money, Orange Money) | Encaisser en ligne sans carte bancaire, avec un moyen de paiement déjà utilisé au quotidien |
| **Usage massif du smartphone et des réseaux sociaux** | Une interface pensée d'abord pour le mobile et des mécaniques sociales familières (stories, fil, messagerie) |
| **Essor du coaching et du fitness en ville** | Un marché de coachs indépendants qui ont besoin de visibilité et de clients |
| **Multiplication des complexes sportifs privés** (five, basket, salles) | Des gestionnaires qui veulent remplir leurs créneaux et éviter les impayés |
| **Popularité des courses et tournois** | Des organisateurs qui ont besoin d'un outil d'inscription et d'encaissement |
| **Économie numérique africaine en croissance** | Un modèle reproductible dans d'autres pays de la zone CEMAC qui partagent le FCFA |

Le modèle économique de MITRUN repose sur des revenus **proportionnels à la valeur créée** : une commission sur les transactions, après une période de démarrage offerte, et des services de visibilité à petit prix.

## Objectifs stratégiques du projet

| N° | Objectif | Indicateur de réussite |
|---|---|---|
| O1 | **Centraliser** l'écosystème sportif sur une seule plateforme | 5 profils d'acteurs servis (sportif, coach, gestionnaire, vendeur, organisateur) |
| O2 | **Fiabiliser** les transactions | 100 % des paiements réussis donnent un reçu numéroté et vérifiable |
| O3 | **Outiller les professionnels** | Un espace pro avec revenus, statistiques en direct et exports CSV |
| O4 | **Animer une communauté** | Fil, stories, commentaires, communautés et messagerie opérationnels |
| O5 | **Permettre à l'équipe de piloter sans coder** | Paramètres économiques, médiathèque (images, historique, couleur ou noir et blanc), statistiques et modération dans le back-office |
| O6 | **Garantir la qualité et la sécurité** | Au moins 190 tests automatiques exigés par le cahier des charges (587 livrés) ; CSP stricte, audit |
| O7 | **Offrir une expérience moderne** | Interface responsive, thèmes sombre et clair, accessibilité clavier |

## Périmètre du projet

**Inclus dans la version 3.1 :** comptes et profils, demandes d'activité professionnelle et validation, coachs (jusqu'à 5 disciplines), espaces et réservations, cotisation d'équipe, avis, offres et souscriptions, boutique, panier et commandes, publications, stories avec éditeur plein écran, commentaires, signalements, communautés, messagerie, événements, notifications internes, rappels, recherche globale, paiements simulés, reçus, commission, Booster, badge Vérifié, parrainage, espace personnel, espace pro, back-office (statistiques par rubrique, médiathèque, auteurs de la page « Découvrir Mitrun ») et réinitialisation du mot de passe.

**Hors périmètre de cette version :** encaissement réel auprès des opérateurs, envoi de SMS et d'e-mails de notification, application mobile native, temps réel par WebSocket.

<div style="page-break-after: always;"></div>

# Analyse de l'existant et étude comparative

## Les pratiques actuelles

Avant de concevoir MITRUN, l'analyse a porté sur la façon dont les acteurs du sport s'organisent aujourd'hui au Cameroun. Il en ressort quatre outils dominants, tous génériques :

| Outil utilisé aujourd'hui | Usage sportif | Limites constatées |
|---|---|---|
| **Groupes WhatsApp** | Organiser un match, un entraînement, une sortie running | Pas de réservation, pas de paiement tracé, informations noyées dans les messages |
| **Pages et groupes Facebook** | Promouvoir un coach, une salle ou un événement | Visibilité dépendante de l'algorithme, aucun outil de gestion |
| **Appels téléphoniques** | Réserver un terrain ou une séance | Pas de confirmation écrite, conflits de créneaux, oublis |
| **Mobile Money de personne à personne** | Payer une séance, une inscription | Pas de reçu, pas de remboursement encadré, aucune comptabilité |

## Benchmark des plateformes existantes

Plusieurs plateformes internationales couvrent une partie du besoin. Le tableau ci-dessous compare leurs fonctions principales avec celles de MITRUN.

| Fonction | Strava | ClassPass | Playtomic | Eventbrite | Réseaux sociaux | **MITRUN** |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| Réseau social sportif (fil, abonnements) | ✅ | ❌ | 🟡 | ❌ | ✅ | ✅ |
| Stories et messagerie | 🟡 | ❌ | 🟡 | ❌ | ✅ | ✅ |
| Annuaire et réservation de coachs | ❌ | ✅ | 🟡 | ❌ | ❌ | ✅ |
| Location de terrains et d'espaces | ❌ | 🟡 | ✅ | ❌ | ❌ | ✅ |
| Boutique d'articles de sport | ❌ | ❌ | ❌ | ❌ | 🟡 | ✅ |
| Billetterie et inscriptions aux événements | 🟡 | ❌ | 🟡 | ✅ | 🟡 | ✅ |
| Espace de gestion pour les professionnels | ❌ | 🟡 | 🟡 | ✅ | ❌ | ✅ |
| Paiement par Mobile Money (MTN, Orange) | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| Interface en français et prix en FCFA | 🟡 | ❌ | 🟡 | 🟡 | ✅ | ✅ |
| Pensé pour le marché camerounais | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |

*Légende : ✅ fonction principale · 🟡 fonction partielle ou indirecte · ❌ absente. « Réseaux sociaux » désigne les réseaux généralistes (Facebook, WhatsApp, Instagram). Comparatif établi à partir des fonctions publiques principales de chaque service au moment de la rédaction.*

### Lecture du benchmark

- **Strava** excelle dans le partage d'activités et la communauté, mais ne propose ni réservation, ni boutique, ni outil de gestion pour les professionnels.
- **ClassPass** gère la réservation de cours dans des studios partenaires, sans dimension sociale et sans présence en Afrique centrale.
- **Playtomic** est spécialisé dans la réservation de terrains (padel, tennis, football), avec un volet communautaire limité aux parties.
- **Eventbrite** est une référence de la billetterie, mais ne s'intéresse ni à la pratique régulière ni aux coachs.
- **Les réseaux sociaux généralistes** donnent de la visibilité mais aucun outil de transaction ou de gestion.

## Valeur ajoutée unique de MITRUN

> [!TIP]
> **Positionnement :** MITRUN est la seule solution étudiée qui réunit **la communauté, la transaction et la gestion professionnelle** dans une même plateforme, avec les **moyens de paiement locaux** et une interface conçue pour le marché camerounais.

1. **Un compte, plusieurs casquettes.** Chaque membre est un sportif ; il peut ajouter des activités de coach, de gestionnaire d'espace, de vendeur ou d'organisateur, et passer de l'une à l'autre en un clic grâce au sélecteur de mode.
2. **Le social au service du business.** Une publication peut mettre en avant une offre pro ; les stories, les communautés et la messagerie créent du lien entre clients et professionnels.
3. **La confiance par la preuve.** Chaque paiement réussi produit un **reçu numéroté** (par exemple MIT-2026-000009) que n'importe qui peut **vérifier par QR code** ; le badge **Vérifié** est attribué après contrôle par l'équipe.
4. **Un modèle économique équitable.** Les professionnels démarrent gratuitement (10 premières ventes par boutique, 7 premières visites par coach ou par espace) ; la commission de 5 % ne s'applique qu'ensuite.
5. **Une équipe autonome.** Commission, prix, bannières, visuels et textes se modifient depuis le back-office, sans intervention technique.

<div style="page-break-after: always;"></div>

# Méthodologie et déroulement du projet

## Approche agile et incrémentale

Le projet a été conduit selon une **démarche agile incrémentale**, inspirée de Scrum et adaptée à un développeur unique accompagné d'un encadreur. Le produit a été découpé en **14 phases** (de 0 à 13), chacune livrant un ensemble de fonctionnalités **utilisables, testées et démontrables**. Chaque phase s'appuie sur les précédentes : on ne commence pas les paiements sans comptes, ni les réservations sans paiements.

Ce découpage présente trois avantages :

- **Une valeur visible à chaque étape :** à la fin de chaque phase, le site fonctionne et peut être montré ;
- **Une maîtrise des risques :** les fondations (sécurité, modèle utilisateur, design system) sont posées en premier, quand elles coûtent le moins cher à modifier ;
- **Une qualité constante :** aucune phase n'est close tant que ses tests ne passent pas et que les tests des phases précédentes restent au vert.

## Cycle de développement d'une phase

Chaque phase suit le même cycle, du besoin à la validation :

<div class="steps">
<div class="step"><b>1</b><strong>Analyse</strong><span>Relecture du cahier des charges, règles de gestion (RG) concernées, parcours utilisateurs</span></div>
<div class="step"><b>2</b><strong>Conception</strong><span>Modèles de données, services métier, routes, maquettes des écrans</span></div>
<div class="step"><b>3</b><strong>Réalisation</strong><span>Modèles, migrations, services, vues, formulaires, gabarits, styles et scripts</span></div>
<div class="step"><b>4</b><strong>Tests</strong><span>Tests automatiques de la phase, puis exécution de toute la suite</span></div>
<div class="step"><b>5</b><strong>Validation</strong><span>Vérification dans le navigateur, sur ordinateur et à 390 px, en thème sombre et clair</span></div>
</div>

### Définition de « terminé »

Une fonctionnalité est considérée comme terminée lorsque :

1. elle respecte les règles de gestion du cahier des charges ;
2. ses tests automatiques sont écrits et passent, ainsi que l'ensemble de la suite existante ;
3. `python manage.py check` ne signale aucun problème ;
4. elle s'affiche correctement sur ordinateur et sur smartphone, en thème sombre et en thème clair ;
5. elle respecte les conventions de sécurité (CSP, CSRF, droits d'accès, contrôle des fichiers).

## Jalons franchis

| Phase | Contenu livré | Jalon |
|:-:|---|---|
| **0** | Socle : réglages, sécurité, modèle `User`, design system, gabarits de base | Fondations validées |
| **1** | Comptes et profils : inscription, connexion, profil public, abonnements | Premier parcours membre |
| **2** | Activités professionnelles et validation par l'équipe | Multi-rôles opérationnel |
| **3** | Paiements, reçus, commission, Booster, badge Vérifié, parrainage | Moteur financier en place |
| **4** | Coachs, espaces sportifs, réservations, avis | Première transaction de service |
| **5** | Offres et souscriptions | Catalogue pro |
| **6** | Boutique, panier, commandes | Marketplace opérationnelle |
| **7** | Publications, commentaires, stories, signalements | Réseau social |
| **8** | Communautés et messagerie | Communication privée et de groupe |
| **9** | Événements, notifications, rappels, recherche globale | Écosystème complet |
| **10** | Accueil, page À propos, contact, visuels modifiables sans code | Vitrine publique |
| **11** | Espace personnel et espace pro en direct | Tableaux de bord |
| **12** | Back-office de l'équipe (29 sections) | Pilotage de la plateforme |
| **13** | Données de démonstration, recette, guide d'installation, archive | Version 3.1 livrée (422 tests) |
| **Post-livraison** | Tableaux de bord 360°, réinitialisation du mot de passe, aperçus de liens partagés, cartes coachs et membres, passage à MySQL | 459 tests |
| **Décembre 2026** | Cotisation d'équipe, éditeur de stories, coachs multi-disciplines, nouvel accueil, médiathèque avec historique, mode couleur / noir et blanc, auteurs de « Découvrir Mitrun », statistiques par rubrique, ergonomie du back-office | 587 tests |

## Outils et organisation

| Domaine | Outil | Usage |
|---|---|---|
| Langage et framework | Python 3.12+, Django 6.1.3 | Développement du serveur |
| Base de données | MySQL 8.4 (WAMP en local), SQLite en option | Développement, démonstration et production |
| Environnement | PyCharm, environnement virtuel `.venv` | Écriture et exécution du code |
| Gestion de versions | Git, dépôt privé GitLab | Historique, sauvegarde et partage du code |
| Qualité | Suite de tests Django (`manage.py test`), `manage.py check` | Non-régression à chaque modification |
| Vérification visuelle | Navigateur Chromium, affichage 390 px | Contrôle responsive et thèmes |
| Documentation | Guide d'installation et de recette (`MITRUN_V3_LISEZMOI.md`) | Installation, comptes de démonstration, recette |

## Gestion des risques

| Risque identifié | Impact | Mesure prise |
|---|---|---|
| Ampleur fonctionnelle (19 domaines) pour un seul développeur | Retard, fonctionnalités incomplètes | Découpage en 14 phases livrables ; priorité aux parcours critiques |
| Régressions lors des évolutions | Fonctionnalités cassées sans le savoir | 587 tests automatiques exécutés après chaque changement |
| Failles de sécurité (scripts injectés, fichiers piégés, force brute) | Vol de comptes, atteinte à l'image | Sécurité dès la phase 0 : CSP, CSRF, limitation, contrôle des fichiers, audit |
| Absence d'accès aux API de paiement réelles | Impossible d'encaisser en vrai | Paiements simulés derrière une interface unique, prête à recevoir les vraies API |
| Diversité des écrans (smartphones d'entrée de gamme) | Mauvaise expérience mobile | Conception mobile d'abord, vérification systématique à 390 px |
| Cache des navigateurs pendant le développement | Modifications invisibles pour l'utilisateur | Fichiers statiques versionnés (`?v=…`) et carte d'import des modules JavaScript |

<div style="page-break-after: always;"></div>

# Réalisation et architecture de la solution

## Vue d'ensemble de l'écosystème

MITRUN est organisé autour du **membre**. Toute personne inscrite est d'abord un **sportif** ; elle peut ensuite demander une ou plusieurs **activités professionnelles**, que l'équipe valide. L'**équipe MITRUN** dispose d'un back-office séparé.

| Acteur | Ce qu'il fait sur MITRUN |
|---|---|
| **Visiteur** | Découvre l'accueil, les coachs, les espaces, la boutique, les événements ; vérifie un reçu ; crée un compte |
| **Sportif** (tout membre) | Publie, commente, suit d'autres membres, rejoint des communautés, discute, réserve, achète, s'inscrit aux événements, parraine ses amis |
| **Coach** | Publie ses offres (séances, programmes), reçoit des réservations et des souscriptions, suit ses revenus |
| **Gestionnaire d'espace** | Présente ses terrains et salles, gère les créneaux et les réservations reçues |
| **Vendeur** | Gère sa boutique et ses produits, traite les commandes (préparation, expédition, livraison) |
| **Organisateur** | Crée des événements gratuits ou payants et gère les inscriptions |
| **Équipe MITRUN** (staff) | Valide les demandes pro et les badges, modère, règle les paramètres, pilote les indicateurs |

### Le sélecteur de mode

Le champ « mode actif » du compte mémorise la casquette sous laquelle le membre navigue : **Sportif, Coach, Gestionnaire d'espace, Vendeur ou Organisateur**. Un intergiciel dédié (`ActiveModeMiddleware`) garantit qu'un membre ne peut activer que les modes correspondant à des activités validées. Le passage d'un mode à l'autre est instantané et ne demande pas de nouvelle connexion.

## Architecture technique

MITRUN suit l'architecture **Modèle – Vue – Gabarit (MVT)** de Django, enrichie d'une **couche de services** qui isole la logique métier.

<div class="layers">
<div class="layer"><strong>Navigateur</strong><span>Pages HTML rendues par le serveur · design system CSS (thèmes sombre et clair) · 37 modules JavaScript natifs (fenêtres, AJAX, graphiques, recadrage d'images, chat, éditeur de stories)</span></div>
<div class="layer"><strong>Sécurité</strong><span>HTTPS et HSTS en production · CSP avec jeton unique par page · CSRF · en-têtes de sécurité · limitation des requêtes · mode actif</span></div>
<div class="layer"><strong>Vues et formulaires</strong><span>196 routes · contrôle des droits (<code>member_required</code>, <code>staff_required</code>) · validation des données · réponses HTML ou JSON</span></div>
<div class="layer"><strong>Services métier</strong><span>Paiements, commission, reçus, réservations, commandes, fil d'actualité, notifications, rappels : chaque règle de gestion est codée à un seul endroit</span></div>
<div class="layer"><strong>Modèles et ORM</strong><span>60 modèles (tables), plus un modèle abstrait commun aux profils pro · 43 migrations · contraintes d'intégrité</span></div>
<div class="layer"><strong>Stockage</strong><span>Base MySQL 8.4, moteur InnoDB (SQLite en option) · dossier <code>media/</code> des fichiers envoyés · fichiers statiques versionnés</span></div>
</div>

### Choix techniques justifiés

| Choix | Justification |
|---|---|
| **Django 6.1** | Framework mature et sécurisé par défaut (CSRF, ORM protégé contre les injections SQL, authentification), administration intégrée, excellent outillage de tests |
| **Rendu côté serveur** | Pages rapides à afficher sur des smartphones modestes et des connexions lentes ; référencement naturel ; moins de JavaScript à charger |
| **JavaScript natif en modules** | Aucune dépendance à un framework ; 30 modules ciblés chargés uniquement quand la page en a besoin |
| **Design system en CSS natif** | Toutes les couleurs, espacements et rayons sont des variables (`tokens.css`, `theme-light.css`) : changer de thème ou d'identité visuelle se fait en un endroit |
| **MySQL 8.4** | Base relationnelle répandue, proposée par tous les hébergeurs et déjà installée avec WAMP ; moteur InnoDB pour les transactions et les verrous. SQLite reste possible pour une démonstration sans serveur |
| **Trois dépendances seulement** | `Django`, `Pillow` (traitement des images) et `mysqlclient` (pilote MySQL) : surface d'attaque et maintenance réduites |

## Organisation en applications

Le code est réparti en **19 applications Django**, chacune responsable d'un domaine métier.

| Application | Domaine | Modèles principaux |
|---|---|---|
| `core` | Socle : sécurité, journal d'audit, accueil, recherche, rappels, médiathèque et modes d'affichage des images, auteurs de « Découvrir Mitrun », démonstration | `AuditLog`, `SiteAsset`, `SiteAssetVersion`, `ImageDisplay`, `ImageSlot`, `ImageVersion`, `SiteBanner`, `FeaturedItem`, `AboutAuthor`, `ContactMessage`, `ReminderLog` |
| `accounts` | Compte membre, mode actif, parrainage, connexion, mot de passe oublié, espace personnel | `User`, `LoginThrottle` |
| `profiles` | Profils publics, abonnements entre membres, annuaire des membres | `Profile`, `Follow` |
| `professional_profiles` | Demandes d'activité pro et profils pro | `Activity`, `ProfessionalApplication`, `CoachProfile`, `FacilityManagerProfile`, `SellerProfile`, `OrganizerProfile` |
| `payments` | Paiement générique simulé (MTN MoMo, Orange Money, carte) | `Payment` |
| `finance` | Paramètres économiques, grand livre, reçus, Booster, Vérifié, parrainage | `PlatformSettings`, `LedgerEntry`, `Receipt`, `BoostSubscription`, `VerificationRequest`, `ReferralReward`, `ProClick` |
| `facilities` | Espaces sportifs | `Facility` |
| `bookings` | Réservations de coachs et d'espaces, cotisation d'équipe | `Booking`, `TeamCollection` |
| `reviews` | Avis et notes | `Review` |
| `offers` | Offres pro et souscriptions | `Offer`, `OfferPurchase` |
| `marketplace` | Boutique, panier, commandes | `Category`, `Shop`, `Product`, `ProductImage`, `CartItem`, `Order`, `OrderItem` |
| `posts` | Publications, médias, j'aime, commentaires, stories | `Post`, `PostMedia`, `PostLike`, `Comment`, `CommentLike`, `Story`, `StoryView`, `StoryReaction` |
| `reports` | Signalements et historique de modération | `Report`, `ReportModerationHistory` |
| `communities` | Communautés sportives | `Community`, `CommunityMembership` |
| `messaging` | Messagerie privée et de groupe | `Conversation`, `ConversationMember`, `Message` |
| `events` | Événements, inscriptions, mise en avant sur l'accueil | `SportEvent`, `EventRegistration`, `FeaturedEvent` |
| `notifications` | Notifications internes | `Notification` |
| `pro_space` | Espace pro en direct (revenus, statistiques, exports) | — (agrège les autres applications) |
| `backoffice` | Back-office de l'équipe : 32 sections, pilotage, statistiques, modération, paramètres, médiathèque | — (agrège les autres applications) |

## Les parcours fonctionnels clés

### Réseau social sportif

- **Fil d'actualité** à quatre onglets : *Pour toi* (classement et diversité des auteurs), *Récent*, *Abonnements* et *Offres pro* ;
- **Publications** avec texte, photos ou vidéo, j'aime, commentaires, réponses ciblées et j'aime de commentaires ;
- **Stories** visibles 24 heures, avec compteur de vues et réactions, créées dans un **éditeur plein écran** (galerie, appareil photo ou texte seul, texte déplaçable, emojis, recadrage) ;
- **Abonnements** entre membres sans rechargement de page ;
- **Signalement** d'un contenu pour six motifs (spam, harcèlement, contenu choquant, fausse information, arnaque, autre), traité par l'équipe.

### Communautés et messagerie

- **Communautés** thématiques (running, football, fitness…) avec adhésion et discussion de groupe ;
- **Messagerie** privée et de groupe : photos, **messages vocaux**, réponses à un message, modification possible pendant 60 secondes ; rafraîchissement toutes les 2,5 secondes.

### Réservations et offres

- **Annuaire des coachs et des espaces** avec cartes visuelles, notes et avis ; un coach peut afficher **jusqu'à 5 disciplines** ;
- **Réservation** d'une séance ou d'un créneau, avec un cycle clair : *en attente → confirmée → terminée*, ou *refusée / annulée* ;
- **Annulation gratuite jusqu'à 24 heures** avant le début, avec **remboursement** automatique ;
- **Cotisation d'équipe** : le capitaine réserve un terrain et chaque coéquipier paie sa part par un lien d'invitation ; sans la somme à la date limite, tout le monde est remboursé ;
- **Offres** (séances, programmes, abonnements) et **souscriptions** payées en ligne.

### Boutique

- Boutiques multi-vendeurs, catégories, fiches produits avec plusieurs photos et gestion du stock (produit en rupture) ;
- **Panier** et **commande** avec un cycle complet : *en attente de paiement → payée, à préparer → expédiée → livrée*, ou *annulée / remboursée*.

### Événements

- Événements **gratuits ou payants**, brouillons, inscriptions, rappels automatiques avant la date ;
- **Mise en avant sur l'accueil** : l'équipe place un événement pour une période donnée ; il s'affiche dans une pile de cartes animée au défilement.

## Le moteur de paiement et le modèle économique

### Un paiement générique

Un seul modèle `Payment` règle **sept types d'achats** : commande, réservation, inscription à un événement, souscription à une offre, Booster, badge Vérifié et part d'une cotisation d'équipe. Il propose trois moyens de paiement — **MTN Mobile Money, Orange Money et carte bancaire** — et quatre statuts : *en attente, réussi, échoué, annulé*.

> [!NOTE]
> **Paiements simulés.** Dans cette version, l'encaissement est simulé : le client choisit son moyen de paiement et confirme. La simulation n'est active qu'en mode développement. L'architecture isole ce point d'entrée : brancher les API réelles des opérateurs ne modifiera ni les commandes, ni les réservations, ni la comptabilité.

**Règle d'idempotence (RG16) :** les effets d'un paiement (confirmation, reçu, écriture comptable, notification) ne s'appliquent **qu'une seule fois**, même si la confirmation est reçue plusieurs fois.

### Ce qui se passe après un paiement réussi

1. L'objet acheté change d'état (commande payée, réservation confirmée, inscription validée…) ;
2. Une **écriture au grand livre** enregistre le montant brut, la commission et le net reversé au professionnel ;
3. Un **reçu numéroté** (format MIT-AAAA-NNNNNN) est créé, avec un **QR code** qui renvoie vers la page publique de vérification ;
4. Le client et le professionnel reçoivent une **notification** ;
5. S'il s'agit de la première transaction d'un filleul, la **récompense de parrainage** du parrain est créée.

### Paramètres économiques (modifiables par l'équipe)

| Paramètre | Valeur par défaut |
|---|---|
| Commission de la plateforme | **5 %** du montant de la transaction |
| Démarrage offert — boutique | 10 premières ventes sans commission |
| Démarrage offert — coach | 7 premières visites sans commission |
| Démarrage offert — espace | 7 premières visites sans commission |
| Prix du Booster (mise en avant) | **2 500 FCFA (XAF)** par mois, cumulable |
| Prix du badge Vérifié | **1 250 FCFA (XAF)** pour 30 jours, remboursé en cas de refus |
| Récompense de parrainage | **2 %** de la première transaction du filleul, plafonnée à **50 000 FCFA (XAF)** |
| Durée d'un mois | 30 jours |

**Exemple chiffré :** un coach qui a déjà dépassé ses 7 visites offertes vend une séance à **10 000 FCFA**. La plateforme prélève une commission de **500 FCFA (5 %)** et le coach perçoit **9 500 FCFA**. Le grand livre enregistre les trois montants et le client reçoit son reçu vérifiable.

## L'espace professionnel (ERP pro)

L'espace pro transforme MITRUN en **outil de gestion** pour chaque professionnel :

- **Tableau de bord par rôle** (coach, gestionnaire, vendeur, organisateur), mis en page en grille de cartes ;
- **Revenus** : chiffre d'affaires brut, commission, net, évolution dans le temps ;
- **Statistiques en direct**, actualisées toutes les **10 secondes** : visites, réservations, ventes, inscriptions ;
- **Graphiques** : courbes lissées, barres et anneaux de répartition, conçus sur mesure en SVG ;
- **Exports CSV** pour la comptabilité ;
- **Booster et badge Vérifié** pour gagner en visibilité.

## Le back-office de l'équipe

Réservé aux comptes de l'équipe, le back-office permet de **piloter toute la plateforme sans écrire de code** :

| Rubrique | Fonction |
|---|---|
| **Vue d'ensemble 360°** | Finances (moyens de paiement, revenus), membres, coachs, taux d'occupation des espaces sur 30 jours, boutique (articles les plus vendus, panier moyen), communautés, qualité ; actualisation en direct toutes les 30 secondes |
| **32 sections de gestion** | Liste, ajout, détail, modification et suppression pour chaque type de donnée, rangées en 9 catégories dans le menu, avec une recherche |
| **Statistiques par rubrique** | Utilisateurs, communauté, événements, coachs, espaces, boutique et finances ; par jour, semaine, mois ou année ; export CSV |
| **Demandes pro et certifications** | Validation ou refus des activités professionnelles et des badges Vérifié |
| **Modération** | Traitement des signalements : classer sans suite ou masquer le contenu, avec historique |
| **Paramètres économiques** | Commission, démarrage offert, prix du Booster et du Vérifié, parrainage |
| **Gestion des médias** | Toutes les images du site classées par page et par section : remplacer, annuler, restaurer l'original, historique complet (remplacer ne supprime jamais l'ancienne image ; seule une ancienne version peut être effacée, volontairement et après confirmation), affichage « Couleur » ou « Noir et blanc » ; bannières, « À la une », auteurs de la page « Découvrir Mitrun » |
| **Journal d'audit** | Chaque création, modification, suppression et décision est enregistrée, avec les anciennes et les nouvelles valeurs |

Les paiements, le grand livre, les reçus et le journal d'audit sont en **lecture seule** : un élément lié à un paiement ne peut pas être supprimé.

**Ergonomie.** Chaque action sensible (supprimer, restaurer, refuser) demande une confirmation ; les boutons indiquent le chargement et ne peuvent pas être cliqués deux fois ; chaque image se prévisualise avant l'enregistrement ; un message clair confirme la réussite ou explique l'erreur. Le back-office garde l'identité MITRUN (noir, vert citron, Archivo) et s'adapte au téléphone et à la tablette.

## Les évolutions de décembre 2026

Après la livraison, la plateforme a continué de progresser sans toucher aux règles de gestion existantes. Chaque évolution est couverte par de nouveaux tests.

| Évolution | Ce que ça change |
|---|---|
| **Cotisation d'équipe** | Le capitaine réserve un terrain, fixe le nombre de joueurs et une date limite ; chaque coéquipier paie sa part par un lien d'invitation. Chaque part est un vrai paiement MITRUN (grand livre, reçu à QR code). Le total ne peut jamais être dépassé ; sans la somme à l'échéance, tout le monde est remboursé et le créneau est libéré. |
| **Éditeur de stories** | Publication plein écran depuis la galerie, l'appareil photo ou en texte seul : texte déplaçable et redimensionnable (4 polices, 7 couleurs), emojis, recadrage, plusieurs stories d'un coup, envoi compressé avec progression et « Réessayer ». |
| **Coachs multi-disciplines** | Un coach choisit jusqu'à 5 disciplines, dans l'ordre ; la première est sa discipline principale. |
| **Accueil retravaillé** | Section « Événements » en cartes empilées au défilement, événements mis en avant par l'équipe pour une période donnée, anneau de texte animé sur la carte « Paiement ». |
| **Bouton « + » de l'en-tête** | Regroupe thème, recherche, notifications, messages et panier, avec une pastille qui additionne les compteurs. |
| **Bannières lisibles** | L'ombre posée sous les textes s'adapte à la luminosité réelle de chaque image. |
| **Gestion des médias** | Toutes les images du site, classées par page et par section. Remplacer une image ne supprime jamais l'ancienne : historique, « Annuler » et « Restaurer l'original » en un clic. |
| **Couleur ou noir et blanc** | Pour chaque image, l'équipe choisit l'affichage « Couleur » ou « Noir et blanc », avec aperçu immédiat. Le fichier d'origine n'est jamais modifié : le noir et blanc est un simple filtre d'affichage, appliqué partout sur le site. |
| **Auteurs de « Découvrir Mitrun »** | Les cartes portrait des auteurs (photo, prénom et NOM, rôle, courte description, carte vert citron inclinée derrière) se gèrent dans le back-office, rubrique *Gestion des médias › Auteurs*. |
| **Statistiques par rubrique** | Utilisateurs, communauté, événements, coachs, espaces, boutique et finances, par jour, semaine, mois ou année, uniquement avec des données réelles, et export CSV. |
| **Ergonomie du back-office** | Menu classé en 9 catégories avec recherche, demande de confirmation avant chaque action sensible, boutons qui indiquent le chargement, aperçu des images avant l'enregistrement, animations discrètes, affichage adapté au téléphone et à la tablette. |

## La sécurité, intégrée dès la conception

| Menace | Protection mise en place |
|---|---|
| Injection de scripts (XSS) | **CSP stricte** avec jeton unique par page ; aucun script ni style en ligne ; échappement automatique des gabarits |
| Falsification de requêtes (CSRF) | Jeton CSRF de Django sur tous les formulaires et les appels AJAX ; cookies `SameSite=Lax` |
| Injection SQL | Accès à la base exclusivement par l'ORM de Django |
| Force brute sur les mots de passe | **Verrouillage** après 5 échecs pendant 15 minutes ; limitation à 10 tentatives par minute |
| Abus et robots | **Limitation des requêtes** sur 14 actions sensibles (inscription, contact, chat, paiements, publications…) et **champ piège** invisible dans les formulaires |
| Fichiers piégés | Contrôle de la **vraie signature** du fichier, de l'extension et de la taille (photo 5 Mo, vidéo 30 Mo, PDF 10 Mo) |
| Redirections malveillantes | Vérification de toute adresse de retour (`safe_next_url`) |
| Accès non autorisé | Décorateurs `member_required` et `staff_required` ; un membre reçoit une erreur 403 sur le back-office |
| Mot de passe oublié | Lien à usage unique valable **2 heures**, limité à 5 demandes par heure, sans révéler si l'adresse existe |
| Interception réseau | En production : **HTTPS** obligatoire, **HSTS** d'un an, cookies sécurisés |
| Traçabilité | **Journal d'audit** des actions de l'équipe |

## Design et expérience utilisateur

- **Direction artistique :** photographie de sport en noir et blanc (chaque image peut aussi passer en couleur depuis le back-office), accent vert citron `#b8ff4f` sur fond noir `#050505`, police Archivo à largeur variable, titres en capitales, cartes arrondies et boutons en pilule ;
- **Deux thèmes**, sombre (par défaut) et clair, choisis par le membre ;
- **Responsive, mobile d'abord :** chaque écran est vérifié à 390 pixels de large, sans défilement horizontal ;
- **Accessibilité :** navigation complète au clavier avec contour de focus visible, textes alternatifs, libellés pour les lecteurs d'écran, contrastes respectés ;
- **Fluidité :** fenêtres et formulaires qui s'envoient sans recharger la page, recadrage des photos de profil et des bannières directement dans le navigateur ;
- **Partage :** chaque page (profil, événement, produit, offre, espace) produit un **aperçu soigné** quand son lien est partagé sur WhatsApp, Facebook ou LinkedIn.

## Le projet en chiffres

<div class="kpis kpis--six">
<div class="kpi"><strong>22 100</strong><span>lignes de Python (hors tests et migrations)</span></div>
<div class="kpi"><strong>7 100</strong><span>lignes de tests</span></div>
<div class="kpi"><strong>158</strong><span>gabarits HTML</span></div>
<div class="kpi"><strong>22</strong><span>feuilles de style (≈ 19 600 lignes)</span></div>
<div class="kpi"><strong>37</strong><span>modules JavaScript</span></div>
<div class="kpi"><strong>196</strong><span>routes</span></div>
</div>

<div style="page-break-after: always;"></div>

# Bilan de validation et tests

## Stratégie de test

La qualité de MITRUN repose sur deux niveaux complémentaires :

1. **Les tests automatiques**, écrits avec le framework de test de Django, qui vérifient le comportement de chaque fonctionnalité à chaque modification du code ;
2. **La recette manuelle**, qui rejoue dans un vrai navigateur les parcours critiques définis par le cahier des charges.

Chaque test s'exécute sur une **base de données vierge** créée pour l'occasion : les tests sont indépendants les uns des autres et ne touchent jamais aux données réelles.

## Résultat de la campagne

<div class="kpis">
<div class="kpi kpi--ok"><strong>587</strong><span>tests exécutés</span></div>
<div class="kpi kpi--ok"><strong>587</strong><span>tests réussis</span></div>
<div class="kpi"><strong>0</strong><span>échec · 0 erreur</span></div>
<div class="kpi"><strong>≈ 1 min</strong><span>durée d'exécution complète sous MySQL</span></div>
</div>

```
> python manage.py check
System check identified no issues (0 silenced).

> python manage.py test
Found 587 test(s).
Ran 587 tests in 59.043s
OK
```

> [!NOTE]
> Le cahier des charges exigeait **au moins 190 tests**. La version 3.1 en livrait **422** ; les améliorations apportées après la livraison (tableaux de bord 360°, réinitialisation du mot de passe, aperçus de liens partagés, nouvelles cartes, passage à MySQL) ont porté le total à **459** ; celles de décembre 2026 (cotisation d'équipe, éditeur de stories, disciplines des coachs, accueil, médiathèque, modes d'affichage des images, auteurs, statistiques) le portent à **587**, soit **plus de 3 fois l'exigence**.

## Répartition des tests par application

| Application | Tests | Ce qui est vérifié |
|---|:-:|---|
| `core` | 89 | Règles d'unicité de la base sous MySQL, en-têtes de sécurité et CSP, fichiers piégés refusés, redirections sûres, recherche, rappels, accueil, logo, aperçus de liens, versions des fichiers statiques, bouton « + » de l'en-tête, données de démonstration |
| `accounts` | 47 | Inscription, conditions acceptées, parrainage, connexion et verrouillage, mot de passe oublié, espace personnel |
| `backoffice` | 99 | 32 sections, droits d'accès, journal d'audit, paramètres, tableau de bord 360°, statistiques, médiathèque (historique, annuler, restaurer, rien n'est supprimé), modes couleur / noir et blanc, auteurs, menu |
| `finance` | 38 | Commission après la franchise, Booster cumulable, Vérifié validé ou remboursé, reçus et QR code, parrainage plafonné |
| `marketplace` | 34 | Panier, stock, commandes, cycle de livraison, remboursement |
| `posts` | 48 | Publications, réponses ciblées, j'aime, classement et diversité du fil, stories (vues, réactions, droits, éditeur, textes posés) |
| `professional_profiles` | 42 | Demandes pro par activité, validation, mode actif, disciplines des coachs (1 à 5) |
| `offers` | 22 | Offres, souscriptions, paiement |
| `profiles` | 21 | Profils, abonnements en AJAX, cartes coachs et membres |
| `pro_space` | 17 | Statistiques en direct, revenus, exports CSV, tableaux de bord par rôle |
| `bookings` | 35 | Réservation, confirmation, annulation gratuite jusqu'à 24 h et remboursement, cotisation d'équipe (parts, plafond, échéance, remboursements) |
| `payments` | 15 | Moyens de paiement, statuts, idempotence (RG16) |
| `messaging` | 14 | Photos, vocaux, fichiers interdits, réponses, modification sous 60 s, droits du groupe |
| `reviews` | 13 | Avis, notes, droits |
| `events` | 28 | Événements gratuits et payants, inscriptions, mise en avant sur l'accueil |
| `facilities` | 9 | Espaces sportifs, créneaux |
| `communities` | 8 | Adhésion, discussions de groupe |
| `notifications` | 8 | Création et lecture des notifications |
| `reports` | — | Couvert par les tests de `posts` et du `backoffice` (modération) |
| **Total** | **587** | **Tous au vert** |

## Recette manuelle des parcours critiques

| Parcours | Résultat |
|---|---|
| Visiteur → inscription avec code de parrainage → premier achat | ✅ Lien d'invitation qui pré-remplit le code, compte créé, commande payée, reçu MIT-2026-000009, récompense de 2 % créée pour le parrain |
| Demande pro → validation dans le back-office → création d'une offre → souscription par un autre compte → reçu | ✅ Demande approuvée par l'équipe, offre publiée, souscription payée, reçu MIT-2026-000010 |
| Story, publication avec offre, commentaire et réponse | ✅ Présents dans les données de démonstration et couverts par les tests |
| Chat : photo, message vocal, réponse, modification | ✅ Couvert par les tests ; le vocal se teste sur `localhost` ou en HTTPS |
| Booster et badge Vérifié de bout en bout | ✅ Coach Boosté et Vérifié ; refus avec remboursement couvert par les tests |
| Affichage sur smartphone, thème sombre et thème clair | ✅ Vérifié à 390 px dans les deux thèmes, sans défilement horizontal |

## Fiabilité et gestion des erreurs

| Situation | Comportement de MITRUN |
|---|---|
| Paiement confirmé deux fois | Les effets ne s'appliquent qu'une fois (idempotence) |
| Annulation tardive d'une réservation | Refusée moins de 24 h avant le début, avec un message clair |
| Produit en rupture de stock | Impossible à ajouter au panier ; la commande vérifie le stock disponible |
| Suppression d'un élément lié à un paiement | Bloquée ; la fenêtre explique pourquoi |
| Fichier envoyé invalide ou déguisé | Refusé avec un message précis (type, taille) |
| Page inexistante ou accès interdit | Pages d'erreur 404 et 403 aux couleurs de MITRUN |
| Trop de requêtes | Réponse de limitation, sans bloquer les autres membres |
| Données de démonstration en production | Chargement refusé hors du mode développement |

## Limites connues

Conformément au cahier des charges, les limites suivantes sont assumées et documentées :

- les paiements sont **simulés** ; la simulation n'est active qu'en mode développement ;
- le micro (messages vocaux) n'est autorisé par les navigateurs que sur `localhost` ou en HTTPS ;
- pas d'envoi de SMS ni d'e-mails de notification (notifications internes uniquement) ;
- le temps réel repose sur un rafraîchissement périodique (chat 2,5 s, espace pro 10 s, back-office 30 s), et non sur WebSocket ;
- l'affichage est vérifié sous Chromium (ordinateur et 390 px) ; Safari et iPhone restent à tester.

<div style="page-break-after: always;"></div>

# Conclusion et perspectives

## Bilan technique

Le projet MITRUN a atteint ses objectifs. La plateforme livrée réunit, dans une interface unique et moderne, **toutes les briques d'un écosystème sportif** : réseau social, communautés, messagerie, réservations, boutique, événements, paiements avec reçus vérifiables, espace professionnel et back-office.

| Objectif | Atteint | Preuve |
|---|:-:|---|
| O1 — Centraliser l'écosystème | ✅ | 5 profils d'acteurs, 19 applications intégrées |
| O2 — Fiabiliser les transactions | ✅ | Reçus numérotés et QR code, grand livre, idempotence |
| O3 — Outiller les professionnels | ✅ | Espace pro en direct, revenus, exports CSV |
| O4 — Animer une communauté | ✅ | Fil, stories, communautés, messagerie |
| O5 — Piloter sans coder | ✅ | Back-office de 32 sections, statistiques, paramètres et médiathèque |
| O6 — Qualité et sécurité | ✅ | 587 tests au vert, CSP, CSRF, audit, limitation |
| O7 — Expérience moderne | ✅ | Responsive, deux thèmes, accessibilité clavier |

## Retour d'expérience

Ce projet a été une expérience de développement complète, de l'analyse à la livraison. J'en retiens plusieurs enseignements :

- **Les fondations décident de tout.** Avoir posé la sécurité, le modèle utilisateur et le design system dès la phase 0 a rendu les 13 phases suivantes plus rapides et plus sûres.
- **Les tests sont un filet de sécurité, pas une contrainte.** Avec près de 600 tests, chaque évolution peut être faite sereinement : si quelque chose casse, on le sait immédiatement.
- **Isoler la logique métier** dans des services a évité de dupliquer les règles (commission, remboursement, reçus) entre les vues, le back-office et les données de démonstration.
- **Penser mobile d'abord** est indispensable pour un public qui navigue surtout sur smartphone.
- **Les détails font la qualité perçue :** un bouton qui répond partout, une image recadrée sans marge, un aperçu de lien soigné inspirent confiance.
- **La rigueur de la gestion de versions** (Git, dépôt GitLab privé, fichiers sensibles exclus) protège le travail et facilite la collaboration.

Les principales difficultés rencontrées — la cohérence des flux financiers entre six types d'achats, la sécurité CSP stricte qui interdit tout style en ligne, la mise à jour des fichiers en cache dans le navigateur, ou le passage à MySQL (règles d'unicité conditionnelles et fuseaux horaires que MySQL ne gère pas) — ont chacune été résolues par une solution générique et testée.

## Feuille de route

| Horizon | Évolution | Bénéfice attendu |
|---|---|---|
| **Court terme** (0–3 mois) | Hébergement de la base **MySQL** en production, sauvegardes automatiques | Accès simultanés, données protégées |
| | Mise en ligne sécurisée (HTTPS, serveur d'application, stockage des médias) | Ouverture aux premiers utilisateurs |
| | Intégration continue sur GitLab (tests automatiques à chaque envoi) | Qualité garantie à chaque modification |
| **Moyen terme** (3–6 mois) | Branchement des **API MTN Mobile Money et Orange Money**, puis d'un prestataire carte | Encaissement réel et reversement automatique aux professionnels |
| | Notifications par **e-mail et SMS** | Rappels de réservation et d'événement plus efficaces |
| | Temps réel par **WebSocket** (Django Channels) | Chat et statistiques instantanés, moins de requêtes |
| **Long terme** (6–12 mois) | **Application mobile native** (Android d'abord, puis iOS), adossée à une API REST | Expérience mobile optimale, notifications push |
| | Géolocalisation des coachs, espaces et événements | Trouver une activité près de chez soi |
| | Ouverture aux autres pays de la zone CEMAC | Croissance régionale sur la même monnaie |

## Conclusion générale

MITRUN démontre qu'il est possible de construire, avec des technologies ouvertes et maîtrisées, une plateforme **complète, sûre et adaptée aux réalités du sport camerounais**. Au-delà de la réalisation technique, le projet propose une réponse concrète à un besoin réel : donner aux sportifs un lieu pour se retrouver, et aux professionnels du sport les outils pour vivre de leur passion.

La version actuelle constitue une base solide, testée et documentée. Les évolutions prévues — paiements réels, mise en ligne sur MySQL, temps réel et application mobile — permettront à MITRUN de passer du prototype abouti au **produit en exploitation**.

<div style="page-break-after: always;"></div>

# Annexes

## Annexe A — Comptes de démonstration

La commande `python manage.py mitrun_demo` charge un jeu de données cohérent en passant par les vrais services du site. Mot de passe commun : `Mitrun!Demo2026`.

> [!WARNING]
> Ces comptes sont publics et réservés à la démonstration : ils ne doivent jamais être chargés sur un site en ligne.

| Pseudo | Rôle | Pour montrer |
|---|---|---|
| `equipe` | Équipe MITRUN (super-administrateur) | Back-office : demande pro, badge Vérifié, contenu signalé, message de contact à traiter |
| `arsene237` | Sportif, parrain | Commande expédiée, inscriptions aux événements, récompense de parrainage, chat |
| `awa_ngono` | Sportive | Réservation confirmée, souscription, inscription à payer |
| `brice_fotso` | Sportif, filleul | Première souscription, avis sur un coach |
| `linda_mbarga` | Sportive, demande pro en attente | Validation d'une demande pro depuis le back-office |
| `coach_paul` | Coach running (Boosté, Vérifié) | Espace pro en direct, revenus, offres, stories, communauté |
| `coach_mireille` | Coach fitness | Badge Vérifié payé, en attente de contrôle |
| `five_arena` | Gestionnaire d'espaces | Deux espaces, réservations reçues |
| `kmer_sport` | Vendeur | Boutique de 7 produits (dont un en rupture), commande à suivre |
| `douala_running` | Organisateur | Quatre événements (gratuit, payant, brouillon) |

## Annexe B — Installation et commandes principales

| Commande | Rôle |
|---|---|
| `python -m venv .venv` | Créer l'environnement virtuel |
| `pip install -r requirements.txt` | Installer les dépendances (Django 6.1.3, Pillow 13.0.0, mysqlclient 2.3.2) |
| `mysql -u root` puis `CREATE DATABASE mitrun …` | Créer la base MySQL et son utilisateur (voir le guide d'installation) |
| `python manage.py migrate` | Créer ou mettre à jour la base de données |
| `python manage.py mitrun_demo` | Charger les données de démonstration |
| `python manage.py check` | Vérifier la configuration du projet |
| `python manage.py test` | Exécuter les 587 tests automatiques |
| `python manage.py runserver` | Lancer le site sur http://127.0.0.1:8000/ |
| `python manage.py createsuperuser` | Créer un compte d'équipe |
| `python manage.py mitrun_rappels` | Envoyer les rappels et faire le ménage (à planifier toutes les 10 minutes) |
| `python manage.py check --deploy` | Contrôler la configuration de production |

## Annexe C — Principales adresses du site

| Adresse | Contenu |
|---|---|
| `/` | Accueil |
| `/inscription/`, `/connexion/`, `/mot-de-passe-oublie/` | Inscription, connexion, mot de passe oublié |
| `/mon-espace/` | Espace personnel du sportif |
| `/espace-pro/` | Espace pro : statistiques en direct, revenus, exports CSV |
| `/devenir-pro/` | Demande d'activité professionnelle |
| `/coachs/`, `/espaces/`, `/offres/` | Coachs, espaces sportifs, offres |
| `/reservations/`, `/abonnements/` | Mes réservations, mes abonnements |
| `/boutique/`, `/panier/`, `/commandes/` | Boutique, panier, commandes |
| `/publications/` | Fil d'actualité et stories |
| `/communautes/`, `/messages/` | Communautés et messagerie |
| `/membres/` | Annuaire des membres |
| `/evenements/` | Événements |
| `/recherche/` | Recherche globale |
| `/recus/`, `/recus/verifier/` | Mes reçus, vérification publique d'un reçu |
| `/back-office/` | Back-office de l'équipe |
