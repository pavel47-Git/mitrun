---
titre: MITRUN
document: Discours de soutenance
sous_titre: Le texte à dire, diapositive par diapositive et clic par clic, synchronisé avec le diaporama PowerPoint animé
auteur: GOUDJO Arsène Pavel
etablissement: LocalHost Academy
formation: Formation en développement web Fullstack Python
promotion: Promotion de juillet 2026
encadreur: Ngamaleu Donard
date: Décembre 2026
pied: MITRUN · Discours de soutenance
photo: piste.jpg
chapitre: Partie
mention: Discours de la soutenance de fin de formation
---

<!-- cover:start -->

# MITRUN — CREATIVE SPORT ECOSYSTEM

**Discours de soutenance**

*Le texte à dire, diapositive par diapositive et clic par clic, synchronisé avec le diaporama PowerPoint animé*

| | |
|---|---|
| **Auteur** | GOUDJO Arsène Pavel |
| **Établissement** | LocalHost Academy |
| **Formation** | Formation en développement web Fullstack Python |
| **Promotion** | Promotion de juillet 2026 |
| **Encadreur** | Ngamaleu Donard |
| **Soutenance** | Décembre 2026 |

<!-- cover:end -->

<div style="page-break-after: always;"></div>

## Sommaire {.unnumbered}

<!-- toc -->

<div style="page-break-after: always;"></div>

# Mode d'emploi

## Le fichier à utiliser

Le discours suit le fichier **`05_Diaporama_soutenance_MITRUN.pptx`** (copié aussi sous le nom « Soutenance MITRUN - ANIME.pptx »). Les anciens fichiers exportés depuis la version en ligne n'ont **aucune animation** : ne pas les utiliser.

Ce même texte est enregistré dans les **notes du présentateur** de chaque diapositive : en mode Présentateur, il s'affiche sur votre écran, et seulement sur le vôtre.

## Avant de commencer

| Étape | Ce qu'il faut faire |
|---|---|
| 1 | Démarrer **WAMP** et attendre que l'icône **W** soit **verte** (MySQL actif) |
| 2 | Lancer le site : `python manage.py runserver`, puis ouvrir http://127.0.0.1:8000/ et préparer les onglets de la démonstration |
| 3 | Ouvrir le diaporama dans **PowerPoint** ; s'il affiche « Mode protégé », cliquer sur **Activer la modification** |
| 4 | Brancher le vidéoprojecteur, puis lancer avec **Alt + F5** (mode Présentateur) ou **F5** (plein écran simple) |
| 5 | Couper les notifications et mettre le téléphone en silencieux |

## Comment lire ce discours

| Repère | Signification |
|---|---|
| *Arrivée : CLIC* | Le clic qui fait passer à cette diapositive. Les animations de la diapositive se jouent ensuite **toutes seules** |
| **▶ CLIC** | Un clic **à l'intérieur** de la diapositive : il fait apparaître l'élément annoncé. Cliquer **puis** dire la phrase qui suit |
| **◆ ACTION** | Un geste à faire (changer de fenêtre, montrer quelque chose) |
| « Texte entre guillemets » | Ce que vous dites. Inutile de l'apprendre mot à mot : retenir l'idée et les chiffres |

Pour cliquer : la souris, la touche **Espace**, la **flèche droite** ou une télécommande de présentation. En cas de clic de trop, la **flèche gauche** revient en arrière.

## Le minutage

| Diapositives | Partie | Début | Durée | Clics dans la diapositive |
|:-:|---|:-:|:-:|:-:|
| 1 | Ouverture | 0:00 | 0 min 45 | — |
| 2 – 3 | Le problème | 0:45 | 2 min 15 | 4 (diapositive 2) |
| 4 – 5 | La solution | 3:00 | 2 min 45 | — |
| 6 – 7 | Méthode et architecture | 5:45 | 2 min 45 | — |
| 8 – 12 | Le produit en images | 8:30 | 6 min 45 | — |
| 13 – 14 | Sécurité et qualité | 15:15 | 2 min 30 | 6 (diapositive 13) |
| 15 | Démonstration en direct | 17:45 | 3 min 00 | 4 |
| 16 – 18 | Bilan, perspectives, merci | 20:45 | 2 min 30 | 1 (diapositive 16) |
| **18** | **Total** | | **≈ 23 min 15** | **15** |

<div style="page-break-after: always;"></div>

# Le discours

## Diapositive 1 — Couverture

*Arrivée : lancer le diaporama (Alt + F5). Le logo, le titre « CREATIVE SPORT ECOSYSTEM. » puis la bande d'informations apparaissent seuls. Attendre une seconde, regarder le jury, puis commencer. · 0:00 · 0 min 45*

> « Mesdames et Messieurs les membres du jury, bonjour. Je m'appelle Arsène Pavel GOUDJO, et je vous présente aujourd'hui MITRUN, le projet qui conclut ma formation en développement web Fullstack Python à LocalHost Academy, sous l'encadrement de monsieur Ngamaleu Donard. »

> « MITRUN, c'est un écosystème sportif complet : une seule plateforme où les sportifs, les coachs, les gestionnaires de terrains, les vendeurs et les organisateurs d'événements du Cameroun se retrouvent, échangent et font affaire en toute confiance. »

## Diapositive 2 — Le constat

*Arrivée : CLIC. Seul le titre apparaît ; les quatre cartes attendent vos clics. · 0:45 · 1 min 30*

> « Au Cameroun, le sport est partout : le foot de quartier, le running à Douala et à Yaoundé, le fitness, les tournois. Mais son organisation, elle, reste informelle. »

**▶ CLIC** — carte 01 « Trouver ».

> « Pour trouver un coach ou un terrain, on passe par des groupes WhatsApp ou des pages Facebook. »

**▶ CLIC** — carte 02 « Réserver ».

> « On réserve par téléphone, sans confirmation écrite, et sans savoir ce qui se passe si l'on annule. »

**▶ CLIC** — carte 03 « Payer ».

> « On paie en espèces ou par Mobile Money, de personne à personne, sans aucun reçu. »

**▶ CLIC** — carte 04 « Gérer ».

> « Et de l'autre côté, le coach ou le gérant de terrain n'a aucun outil pour savoir combien il gagne ni d'où viennent ses clients. »

## Diapositive 3 — La problématique

*Arrivée : CLIC. Fond vert ; la question monte seule, puis la ligne « Français · francs CFA · Mobile Money ». · 2:15 · 0 min 45*

> « D'où ma problématique : comment offrir à tous ces acteurs une plateforme unique, fiable et adaptée aux usages locaux ? »

> « Adaptée, c'est-à-dire en français, en francs CFA et avec le Mobile Money. Une plateforme qui réunisse la communauté, la réservation, l'achat et la gestion professionnelle, tout en sécurisant les échanges et les paiements. »

## Diapositive 4 — La solution

*Arrivée : CLIC. Le titre monte, puis « Un compte. Plusieurs casquettes. », puis les cinq rôles glissent depuis la gauche, l'un après l'autre. · 3:00 · 1 min 15*

> « Ma réponse, c'est MITRUN, qui réunit tout l'écosystème. Son principe : un compte, plusieurs casquettes. »

> « Chaque membre est d'abord un sportif : il publie, réserve et achète. S'il est aussi coach, gestionnaire de terrain, vendeur ou organisateur, il demande à ajouter cette activité ; l'équipe la valide, et il passe de son compte personnel à son compte pro en un clic, sans se reconnecter. »

> « Et derrière, l'équipe MITRUN pilote toute la plateforme depuis un back-office complet. »

## Diapositive 5 — Étude comparative

*Arrivée : CLIC. Le tableau apparaît en fondu. Montrer du regard la dernière colonne, MITRUN, entièrement en vert. · 4:15 · 1 min 30*

> « Avant de construire, j'ai étudié l'existant. Strava est un excellent réseau social sportif, mais on n'y réserve rien. Playtomic gère la réservation de terrains, et Eventbrite la billetterie d'événements. »

> « Chacun fait une partie du travail. Aucun n'accepte le Mobile Money, et aucun n'est pensé pour le marché camerounais, comme le montrent les deux dernières lignes. »

> « La valeur ajoutée de MITRUN, c'est de réunir au même endroit la communauté, la transaction et la gestion professionnelle, avec les moyens de paiement locaux. »

## Diapositive 6 — La méthode

*Arrivée : CLIC. Les quatorze cases de 0 à 13 s'allument une par une, puis les trois blocs montent. · 5:45 · 1 min 15*

> « Pour un projet de cette ampleur, j'ai suivi une démarche agile, en quatorze phases, de zéro à treize. »

> « J'ai commencé par les fondations : la sécurité, les comptes et les paiements, parce que tout le reste en dépend. Puis les fonctions : réservations, boutique, réseau social, messagerie, événements. Et enfin le pilotage : les espaces professionnels et le back-office. »

> « Chaque phase devait respecter la même définition de « terminé », écrite en bas : les règles de gestion respectées, les tests au vert, aucune erreur au contrôle de Django, et un affichage vérifié sur smartphone. »

## Diapositive 7 — L'architecture

*Arrivée : CLIC. Les cinq couches glissent de haut en bas ; la couche verte « Services métier » est celle à souligner. Puis les quatre chiffres montent. · 7:00 · 1 min 30*

> « Techniquement, MITRUN est construit en Python avec Django 6.1, et ses données sont enregistrées dans une base MySQL 8.4. »

> « Une requête traverse ces couches de haut en bas : le navigateur, la sécurité, les vues, puis — et c'est ce que j'ai ajouté au modèle classique de Django — une couche de services, en vert. Toutes les règles métier, comme la commission ou le remboursement d'une réservation, y sont écrites à un seul endroit, et utilisées partout, par le site comme par le back-office. »

> « Le projet compte dix-neuf applications, soixante tables, cent quatre-vingt-seize routes, et seulement trois dépendances : Django, Pillow pour les images, et le pilote MySQL. Pas de framework CSS ni JavaScript : les pages sont légères et la sécurité plus stricte. »

## Diapositive 8 — Le parcours du sportif

*Arrivée : CLIC. La capture du fil monte à gauche, puis celle de « Mon espace » à droite. · 8:30 · 1 min 15*

> « Voici le parcours du sportif. À gauche, le fil d'actualité : il ressemble aux réseaux qu'il connaît, avec des publications, photos et vidéos, des stories de vingt-quatre heures, créées dans un éditeur plein écran, des commentaires et des réponses. L'onglet « Pour toi » classe les publications selon ses abonnements et ses échanges. »

> « À droite, « Mon espace » lui résume tout : ses prochains rendez-vous, les séances qu'il lui reste, le suivi de ses commandes et ses communautés. »

## Diapositive 9 — Réservation et paiement

*Arrivée : CLIC. La capture apparaît, puis les trois étapes, puis le reçu « MIT-2026-000004 ». · 9:45 · 1 min 30*

> « Réserver un terrain se fait en trois étapes. Un : le sportif choisit le jour, l'heure libre et la durée, et le prix se calcule tout seul. Deux : il paie par MTN Mobile Money, Orange Money ou carte. Trois : il reçoit immédiatement un reçu numéroté. »

> « Ce reçu, n'importe qui peut le vérifier en scannant son QR code, même sans compte. C'est exactement la confiance qui manquait. »

> « Le système empêche aussi deux personnes de réserver le même créneau, et l'annulation est gratuite jusqu'à vingt-quatre heures avant, avec un remboursement automatique. »

> « Et pour un match entre amis, la cotisation d'équipe permet à chaque joueur de payer sa part. Si la somme n'est pas réunie à temps, tout le monde est remboursé. »

## Diapositive 10 — L'espace professionnel

*Arrivée : CLIC. Le titre, la capture de l'espace coach, puis les trois points glissent à gauche. · 11:15 · 1 min 30*

> « Côté professionnel, voici l'espace d'un coach. Il voit ce qu'il a gagné ce mois-ci, net de commission, le nombre de transactions et l'évolution de ses revenus. »

> « Tout est en direct : l'écran se met à jour toutes les dix secondes, sans recharger la page. Et la note de santé, sur cent, compare ses trente derniers jours aux trente précédents. »

> « Il gère ici ses offres, décompte les séances de ses clients et exporte ses transactions pour sa comptabilité. Le gestionnaire de terrain, le vendeur et l'organisateur ont le même principe, adapté à leur métier. »

## Diapositive 11 — Le back-office

*Arrivée : CLIC. La capture du back-office, puis la liste glisse à droite. · 12:45 · 1 min 15*

> « L'équipe MITRUN dispose d'un back-office complet. La vue d'ensemble montre la plateforme à trois cent soixante degrés, en direct : chiffre d'affaires, commissions, part du Mobile Money, nouveaux membres, occupation des terrains. »

> « Dans ses trente-deux sections, l'équipe valide les demandes pro et les badges, modère les signalements, règle la commission et les prix, et suit des statistiques par rubrique. »

> « Sa médiathèque gère toutes les images du site : on remplace, on annule, on revient à l'original, et rien ne se perd par erreur. Chaque image peut même s'afficher en couleur ou en noir et blanc, sans toucher au fichier. Le tout sans écrire une ligne de code, et chaque action est inscrite dans un journal d'audit. »

## Diapositive 12 — Le modèle économique

*Arrivée : CLIC. Les quatre cartes montent l'une après l'autre ; la première, en vert, est la commission. · 14:00 · 1 min 15*

> « Le modèle économique est simple et équitable : MITRUN gagne quand ses professionnels gagnent. »

> « Un nouveau pro démarre gratuitement : dix ventes pour une boutique, sept visites pour un coach ou un terrain. Ensuite, la plateforme prélève cinq pour cent. »

> « S'y ajoutent deux options à petit prix : le Booster, à deux mille cinq cents francs, pour être mis en avant trente jours, et le badge Vérifié, à mille deux cent cinquante francs, contrôlé par l'équipe. Enfin, le parrainage reverse deux pour cent à ceux qui font venir de nouveaux membres. Tous ces montants se règlent depuis le back-office. »

## Diapositive 13 — La sécurité

*Arrivée : CLIC. Seul le titre apparaît ; les six protections attendent vos clics. · 15:15 · 1 min 15*

> « La sécurité n'a pas été ajoutée à la fin : elle est là depuis la phase zéro. »

**▶ CLIC** — « CSP stricte ».

> « Une politique de sécurité du contenu empêche l'exécution de tout script injecté. »

**▶ CLIC** — « CSRF ».

> « Chaque action est signée par un jeton, ce qui empêche la falsification de requête. »

**▶ CLIC** — « Verrouillage ».

> « Après cinq échecs de connexion, le compte est bloqué quinze minutes. »

**▶ CLIC** — « Fichiers contrôlés ».

> « Je vérifie la vraie nature de chaque fichier envoyé, pas seulement son extension. »

**▶ CLIC** — « Paiement unique ».

> « Un double clic ne débite jamais deux fois : un paiement ne peut être appliqué qu'une seule fois. »

**▶ CLIC** — « Journal d'audit ».

> « Et chaque décision de l'équipe est tracée. »

## Diapositive 14 — La qualité

*Arrivée : CLIC. Le nombre 587 apparaît en zoom, puis les trois chiffres à droite. Laisser le 587 s'afficher avant de parler. · 16:30 · 1 min 15*

> « Comment je sais que tout cela fonctionne ? Grâce à cinq cent quatre-vingt-sept tests automatiques, tous au vert. »

> « C'est plus de trois fois ce qu'exigeait le cahier des charges, qui en demandait cent quatre-vingt-dix. Ils s'exécutent après chaque modification, sur MySQL comme sur SQLite, ce qui m'a permis de faire évoluer le projet, et même de changer de base de données, sans rien casser. »

> « J'ai aussi mesuré les performances : une page est générée en deux dixièmes de seconde environ. Et le contrôle de Django ne signale aucune erreur. »

## Diapositive 15 — Démonstration

*Arrivée : CLIC. Seul « DÉMONSTRATION. » apparaît ; les quatre étapes attendent vos clics. · 17:45 · 3 min 00*

> « Passons maintenant à la démonstration en direct. Je vais vous montrer quatre choses. »

**▶ CLIC** — étape 1.

> « Réserver un terrain, comme un sportif. »

**▶ CLIC** — étape 2.

> « Vérifier le reçu, sans compte. »

**▶ CLIC** — étape 3.

> « Voir la réservation arriver chez le gérant, qui la confirme. »

**▶ CLIC** — étape 4.

> « Et piloter la plateforme depuis le back-office. »

**◆ ACTION** — Alt + Tab : passer au navigateur, sans quitter le diaporama.

**◆ ACTION** — Compte awa_ngono : Espaces, Five Arena Bonamoussadi, choisir un jour, une heure, 1 h, Réserver et payer, MTN Mobile Money, Paiement réussi.

> « Je réserve un terrain comme un sportif. Le paiement est simulé ici, mais le parcours est celui de la production. »

**◆ ACTION** — Onglet privé : adresse /recus/verifier/, saisir le numéro et le code du reçu.

> « N'importe qui peut vérifier ce reçu, même sans compte. »

**◆ ACTION** — Compte five_arena : Espace pro, Réservations reçues, Confirmer.

> « Le gérant reçoit la réservation et la confirme. »

**◆ ACTION** — Compte equipe : Back-office, vue d'ensemble, puis Modération.

> « L'équipe voit le paiement remonter et modère la plateforme. Voilà MITRUN en fonctionnement. »

**◆ ACTION** — Alt + Tab : revenir au diaporama, puis CLIC pour la diapositive 16.

## Diapositive 16 — Bilan

*Arrivée : CLIC. Le titre, puis les sept objectifs cochés arrivent seuls ; la phrase du bas attend votre clic. · 20:45 · 1 min 00*

> « En bilan, les sept objectifs fixés au départ sont atteints : centraliser l'écosystème, fiabiliser les transactions, outiller les professionnels, animer une communauté, piloter sans coder, garantir la qualité et la sécurité, et offrir une expérience moderne. »

**▶ CLIC** — « Ce que j'en retiens ».

> « Sur le plan personnel, ce projet m'a appris trois choses : les fondations décident de tout ; les tests sont un filet de sécurité, pas une contrainte ; et ce sont les détails, comme un reçu vérifiable ou un bouton qui répond bien, qui font la confiance des utilisateurs. »

## Diapositive 17 — Perspectives

*Arrivée : CLIC. Les trois colonnes montent l'une après l'autre : court, moyen et long terme. · 21:45 · 1 min 00*

> « La suite est déjà tracée. À court terme : la mise en ligne sécurisée, avec la base MySQL chez un hébergeur et des sauvegardes automatiques. »

> « À moyen terme : le branchement des vraies API de MTN Mobile Money et d'Orange Money. L'architecture a été pensée pour : il suffit de remplacer la passerelle simulée. »

> « Et à plus long terme : une application mobile native, et l'ouverture aux autres pays de la zone CEMAC, qui partagent le franc CFA. »

## Diapositive 18 — Merci

*Arrivée : CLIC. Le logo, puis « MERCI. » en zoom. Ne plus cliquer ensuite : un clic de plus termine le diaporama. · 22:45 · 0 min 30*

> « Je remercie monsieur Ngamaleu Donard pour son accompagnement, l'équipe de LocalHost Academy, et vous, membres du jury, pour votre attention. »

> « Je suis prêt à répondre à vos questions. »

<div style="page-break-after: always;"></div>

# En cas d'imprévu

| Situation | Que faire |
|---|---|
| Rien ne bouge à l'écran | Vous êtes en mode modification : appuyer sur **F5** (ou **Maj + F5** pour reprendre à la diapositive affichée) |
| Toujours aucune animation en plein écran | Ce n'est pas le bon fichier : ouvrir **05_Diaporama_soutenance_MITRUN.pptx** |
| Un clic de trop | **Flèche gauche** pour revenir en arrière |
| Aller directement à une diapositive | Taper son **numéro** puis **Entrée** (par exemple 16 puis Entrée) |
| Le site affiche une erreur de base de données | WAMP n'est pas vert : le démarrer, puis relancer `python manage.py runserver` |
| La démonstration ne fonctionne pas | Revenir au diaporama et commenter les captures des diapositives 8 à 11, puis celles du guide utilisateur |
| Vous avez pris du retard | Raccourcir les diapositives 5, 8 et 12 à une seule phrase chacune ; ne jamais couper la démonstration ni la diapositive 14 |
| Un trou de mémoire | Lire le **titre de la diapositive** à voix haute : c'est toujours la phrase clé, puis enchaîner |

Les réponses aux questions probables du jury sont dans le livrable 5, **Présentation de soutenance**, partie « Préparer les questions du jury ».
