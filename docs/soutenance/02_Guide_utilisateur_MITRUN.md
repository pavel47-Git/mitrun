---
titre: MITRUN
document: Mode d'emploi et guide utilisateur
sous_titre: Le manuel pratique de la plateforme, pas à pas : compte et profil, réseau social, réservations et achats, espace professionnel et back-office de l'équipe
auteur: GOUDJO Arsène Pavel
etablissement: LocalHost Academy
formation: Formation en développement web Fullstack Python
promotion: Promotion de juillet 2026
encadreur: Ngamaleu Donard
date: Décembre 2026
pied: MITRUN · Guide utilisateur
photo: coach.jpg
chapitre: Partie
mention: Guide destiné aux utilisateurs finaux, aux testeurs et aux membres du jury
---

<!-- cover:start -->

# MITRUN — CREATIVE SPORT ECOSYSTEM

**Mode d'emploi et guide utilisateur**

*Le manuel pratique de la plateforme, pas à pas : compte et profil, réseau social, réservations et achats, espace professionnel et back-office de l'équipe*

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

## Avant de commencer {.unnumbered}

### À qui s'adresse ce guide ?

Ce guide explique, écran par écran, comment utiliser MITRUN. Il s'adresse :

- aux **sportifs** qui veulent publier, échanger, réserver et acheter ;
- aux **professionnels** (coachs, gestionnaires d'espaces, vendeurs, organisateurs) qui veulent vendre leurs services et suivre leur activité ;
- à l'**équipe MITRUN**, qui administre la plateforme depuis le back-office ;
- aux **testeurs et au jury**, qui peuvent rejouer chaque parcours avec les comptes de démonstration.

### Comment lire ce guide

Chaque fonction est présentée de la même façon : **à quoi elle sert**, **où la trouver**, puis **les étapes à suivre**, illustrées par une capture d'écran du site réel.

| Symbole | Signification |
|---|---|
| **Gras** | Nom d'un bouton, d'un menu ou d'un champ, tel qu'il apparaît à l'écran |
| `/adresse/` | Adresse de la page, à ajouter après le nom du site (par exemple `http://127.0.0.1:8000/coachs/`) |
| Encadré « À retenir » | Conseil pratique ou règle importante |
| Encadré « Attention » | Point à vérifier avant d'agir |

### Les comptes de démonstration

Les captures de ce guide ont été réalisées avec les données de démonstration fournies avec MITRUN. Tous ces comptes partagent le même mot de passe : `Mitrun!Demo2026`.

| Pseudo | Rôle | Idéal pour tester |
|---|---|---|
| `awa_ngono` | Sportive | Réservation, souscription, profil, fil d'actualité |
| `arsene237` | Sportif, parrain | Messagerie, commande expédiée, parrainage |
| `coach_paul` | Coach (Boosté, Vérifié) | Espace pro, revenus, offres, sélecteur de mode |
| `five_arena` | Gestionnaire d'espaces | Espaces sportifs, réservations reçues |
| `kmer_sport` | Vendeur | Boutique, produits, commandes reçues |
| `douala_running` | Organisateur | Événements, inscriptions |
| `equipe` | Équipe MITRUN | Back-office complet |

> [!WARNING]
> Ces comptes sont publics et réservés à la démonstration. Ils ne doivent jamais être chargés sur un site ouvert au public.

### Les moyens de paiement

MITRUN accepte **MTN Mobile Money**, **Orange Money** et la **carte bancaire**. Dans la version de démonstration, le paiement est **simulé** : aucun argent réel n'est débité, et vous choisissez vous-même le résultat de la transaction (voir la partie 3). Tous les montants sont en **francs CFA (XAF)**.

<div style="page-break-after: always;"></div>

# Prise en main rapide

## Découvrir la page d'accueil

La page d'accueil présente MITRUN et donne accès à toutes les rubriques. Le **menu du haut** est présent sur toutes les pages :

| Élément du menu | Rôle |
|---|---|
| **Accueil, Coachs, Espaces, Boutique, Communautés, Publications** | Les grandes rubriques du site |
| Icône **lune / soleil** | Basculer entre le thème sombre (par défaut) et le thème clair |
| Icône **loupe** | Recherche globale : membres, coachs, espaces, produits, événements |
| **Connexion** et **S'inscrire** | Visibles quand vous n'êtes pas connecté |
| Cloche, bulle, panier, avatar | Visibles une fois connecté : notifications, messages, panier et menu du compte |
| Bouton **+** | Regroupe le thème, la recherche, les notifications, les messages et le panier ; sa pastille additionne tout ce qui vous attend. Il s'ouvre au survol, au toucher ou au clavier (Échap pour le fermer) |

![Page d'accueil de MITRUN, vue par un visiteur](captures/01-accueil.jpg)

Sur smartphone, les rubriques sont regroupées dans le **menu ☰** en haut à droite, et toutes les pages s'adaptent à la largeur de l'écran.

![Accueil sur smartphone](captures/33-mobile-accueil.jpg)
![Fil d'actualité sur smartphone](captures/34-mobile-fil.jpg)

## Créer un compte

L'inscription est **gratuite pour les sportifs** et se fait dans une fenêtre, sans quitter la page en cours.

1. Cliquez sur **S'inscrire** en haut à droite.
2. Choisissez un **pseudo** (3 à 30 caractères : lettres, chiffres, point ou tiret bas) et saisissez votre **adresse e-mail**.
3. Choisissez un **mot de passe** d'au moins 8 caractères. La jauge sous le champ indique sa solidité ; l'icône en forme d'œil permet de l'afficher.
4. Facultatif : indiquez votre **téléphone** et, si un ami vous a invité, son **code de parrainage**.
5. Cochez **J'ai lu et j'approuve les conditions générales**.
6. Cliquez sur **Créer mon compte**. Vous êtes connecté immédiatement.

![Fenêtre d'inscription](captures/02-inscription.jpg)

> [!TIP]
> Un lien d'invitation de la forme `/inscription/?ref=CODE` remplit automatiquement le code de parrainage. Votre parrain sera récompensé lors de votre premier paiement.

## Se connecter

1. Cliquez sur **Connexion** en haut à droite : une fenêtre s'ouvre.
2. Saisissez votre **pseudo ou votre adresse e-mail**, puis votre **mot de passe**.
3. Cliquez sur **Se connecter**.

![Fenêtre de connexion](captures/03-connexion.jpg)

> [!WARNING]
> Après **5 tentatives incorrectes**, le compte est bloqué pendant **15 minutes** pour le protéger contre le piratage. Attendez la fin du délai ou utilisez « Mot de passe oublié ? ».

### Mot de passe oublié

1. Dans la fenêtre de connexion, cliquez sur **Mot de passe oublié ?**.
2. Saisissez l'adresse e-mail de votre compte et validez.
3. Ouvrez l'e-mail reçu et cliquez sur le lien. Il est valable **2 heures** et ne sert qu'une fois.
4. Choisissez un nouveau mot de passe, puis connectez-vous.

## Mon espace : votre tableau de bord personnel

Après la connexion, **Mon espace** (`/mon-espace/`) résume votre activité de sportif :

- un en-tête avec votre photo, votre bannière et les boutons **Publier**, **Story** et **Mon profil** ;
- quatre compteurs : **réservations** à venir, **abonnements** actifs, **événements** à venir et **messages** non lus ;
- vos **prochains rendez-vous**, vos **forfaits en cours** (avec les séances restantes), le **suivi de vos commandes** et **vos communautés**.

![Mon espace, le tableau de bord du sportif](captures/04-mon-espace.jpg)

## Personnaliser son profil

Votre profil public est votre vitrine sur MITRUN. Pour le modifier, cliquez sur **Mon profil** dans **Mon espace**, ou allez directement sur `/profil/modifier/`.

1. **Photo de profil** : cliquez sur **Changer la photo**, choisissez une image (JPEG, PNG ou WebP, 5 Mo maximum). Une fenêtre de recadrage s'ouvre : déplacez l'image, réglez le zoom, puis cliquez sur **Valider**. La photo est recadrée en carré.
2. **Bannière** : cliquez sur **Changer la bannière** et procédez de la même façon (format panoramique).
3. **Informations** : renseignez votre **nom affiché**, votre **bio** (300 caractères maximum), votre **ville**, votre **pays** et éventuellement votre **site web**.
4. Enregistrez en bas du formulaire.

![Modifier mon profil : photo, bannière et informations](captures/05-profil-modifier.jpg)

> [!TIP]
> Les cases **Retirer la photo** et **Retirer la bannière** remettent l'image par défaut. Le bouton **Voir mon profil public** montre votre profil tel que les autres le voient.

<div style="page-break-after: always;"></div>

# Guide des interactions sociales

## Le fil d'actualité

Le fil (`/publications/`) rassemble les publications de la communauté. Il propose **quatre onglets** :

| Onglet | Contenu |
|---|---|
| **Pour toi** | Une sélection personnalisée : vos abonnements et les membres avec qui vous échangez passent en premier, sans voir deux fois de suite le même auteur |
| **Récent** | Toutes les publications, de la plus récente à la plus ancienne |
| **Abonnements** | Uniquement les membres que vous suivez |
| **Offres pro** | Les publications des professionnels qui mettent en avant une offre |

En haut du fil se trouvent les **stories** des membres. À droite, le bloc **À suivre** propose des membres à suivre en un clic avec **S'abonner**.

![Le fil du sport : stories, onglets et suggestions](captures/06-fil.jpg)

## Publier un texte, des photos ou des vidéos

1. Cliquez sur **Publier** (ou dans la zone « Quoi de neuf ? »).
2. Écrivez votre message (3 000 caractères maximum). Pour mentionner un membre, tapez `@` suivi de son pseudo.
3. Cliquez sur **Ajouter des photos ou des vidéos**, ou glissez vos fichiers dans la zone : jusqu'à **10 fichiers**, photos de 5 Mo maximum, vidéos MP4, MOV ou WebM de 30 Mo maximum.
4. Cliquez sur **Publier**.

![Nouvelle publication](captures/07-nouvelle-publication.jpg)

Le menu **⋯** d'une de vos publications permet de la **modifier** ou de la **supprimer**.

## Publier une story

Une story est un contenu éphémère, visible **24 heures**.

1. Cliquez sur **+ Story** (dans le fil ou sur votre profil) : l'éditeur s'ouvre en plein écran.
2. Choisissez **Galerie** (photos ou vidéos de 30 secondes), **Appareil photo** ou **Texte** (un message sur fond coloré). Sur ordinateur, vous pouvez aussi glisser une photo dans la fenêtre.
3. Avec **Modifier**, ajoutez un **texte** (à déplacer au doigt ou à la souris, à agrandir par pincement ; 4 polices, 7 couleurs), des **emojis**, **recadrez** la photo (format et zoom), ou **changez** / **retirez** le média.
4. Cliquez sur **Publier**. La progression de l'envoi s'affiche ; en cas de coupure, **Réessayer** renvoie la story sans tout refaire.

Plusieurs photos choisies d'un coup donnent plusieurs stories publiées à la suite. Après la publication, **Ajouter une autre story** relance l'éditeur. Les boutons **Annuler**, **Modifier** et **Publier** restent en bas de l'écran, à portée de pouce.

Pour regarder une story, cliquez sur la photo ronde d'un membre en haut du fil. Vous pouvez y **réagir**. Sur vos propres stories, vous voyez **qui les a vues**.

## Aimer, commenter, partager

Sous chaque publication :

| Bouton | Action |
|---|---|
| **Cœur** | Aimer la publication (un second clic retire le j'aime) |
| **Bulle** | Afficher les commentaires et en écrire un |
| **Flèches** | Partager la publication sur votre propre fil, avec un mot facultatif |
| **Copier le lien** | Copier l'adresse de la publication pour l'envoyer ailleurs (WhatsApp, Facebook…) ; le lien partagé affiche un aperçu soigné |

Dans les commentaires, vous pouvez **aimer** un commentaire, y **répondre** (la réponse s'affiche en retrait sous le commentaire) ou le **signaler**.

![Une publication et ses commentaires, avec réponse](captures/08-publication-commentaires.jpg)

## Signaler un contenu

Si une publication, un commentaire ou une story est inapproprié, utilisez **Signaler** (dans le menu **⋯** ou sous le commentaire). Choisissez un motif : spam, harcèlement, contenu choquant, fausse information, arnaque ou autre. L'équipe MITRUN examine chaque signalement (voir la partie 5).

## Suivre des membres

Sur un profil ou dans le bloc **À suivre**, cliquez sur **S'abonner**. Les publications du membre apparaîtront dans l'onglet **Abonnements**. L'annuaire `/membres/` permet de rechercher un membre par nom, pseudo ou ville.

## La messagerie privée

La messagerie (`/messages/`, icône **bulle** du menu) permet d'échanger en privé avec un membre ou en groupe.

1. Pour démarrer une discussion, utilisez le champ **Rechercher ou démarrer une discussion**, ou le bouton de message d'un profil ou d'une carte membre.
2. Tapez votre message dans **Écris un message** et appuyez sur Entrée.
3. Le **trombone** joint une photo ; le **micro** enregistre un **message vocal**.
4. Pour **répondre** à un message précis, utilisez l'action **Répondre** du message : la citation s'affiche au-dessus de votre réponse.
5. Vous pouvez **modifier** un message pendant **60 secondes** après son envoi.

![Discussion privée avec un coach](captures/09-messagerie.jpg)

> [!NOTE]
> Les nouveaux messages arrivent automatiquement toutes les 2,5 secondes, sans recharger la page. Les deux coches indiquent que le message a été lu. Le micro n'est autorisé par les navigateurs que sur une adresse sécurisée (HTTPS) ou en local.

## Les communautés et le chat de groupe

Les communautés réunissent les sportifs autour d'une discipline ou d'un lieu (`/communautes/`).

1. Ouvrez une communauté et cliquez sur **Rejoindre** (pour une communauté privée : **Envoyer ma demande**, que le créateur accepte).
2. Une fois membre, cliquez sur **Ouvrir le chat** pour accéder à **la discussion du groupe** : sorties, photos, vocaux et documents.
3. **Quitter la communauté** vous retire du groupe à tout moment.

Vous pouvez aussi **créer votre propre communauté** depuis `/communautes/nouvelle/` et en gérer les membres.

![Une communauté et l'accès à sa discussion de groupe](captures/10-communaute.jpg)

<div style="page-break-after: always;"></div>

# Guide de réservation et d'achat

## Le paiement, étape par étape

Toutes les transactions de MITRUN (séances, réservations, achats, inscriptions, options pro) passent par le **même écran de paiement sécurisé**, en trois étapes :

1. **Moyen de paiement** : choisissez **MTN Mobile Money**, **Orange Money** ou **carte bancaire**, puis validez. Pour le Mobile Money, indiquez le numéro de téléphone à débiter.
2. **Validation** : la passerelle de paiement affiche le montant et l'objet. En réel, une demande de confirmation arriverait sur votre téléphone ou votre banque vous demanderait de confirmer. **En démonstration**, vous choisissez le résultat : **Paiement réussi**, **Paiement échoué** ou **Annuler**.
3. **Reçu** : si le paiement réussit, un **reçu numéroté** (par exemple MIT-2026-000004) est créé immédiatement.

> [!TIP]
> En cas d'échec, le bouton **Réessayer** relance le paiement, et le lien **Changer de moyen de paiement** permet d'en choisir un autre. Un paiement n'est jamais débité deux fois.

## Trouver un coach et réserver une séance

Sur MITRUN, on « réserve » un coach en **souscrivant à l'une de ses offres** : un **forfait de séances**, un **abonnement mensuel** ou un **package**.

1. Ouvrez **Coachs** (`/coachs/`). Filtrez par **nom**, **discipline** et **ville ou quartier**, puis cliquez sur **Rechercher**.
2. Le badge **Vérifié** signale un profil contrôlé par l'équipe ; **Sponsorisé** signale un coach Boosté.
3. Ouvrez la fiche du coach et choisissez une de ses offres.
4. Vérifiez le contenu : **type**, nombre de **séances**, **validité**.
5. Cliquez sur **S'abonner** (ou **Renouveler** si vous êtes déjà abonné), puis payez.

![Annuaire des coachs, avec filtres](captures/11-coachs.jpg)

![Détail d'une offre de coach : prix, séances et validité](captures/12-offre-coach.jpg)

Votre forfait s'active **dès le paiement**. À chaque séance réalisée, le coach la décompte ; vous suivez les séances restantes dans **Mon espace** et dans **Abonnements** (`/abonnements/`). Un nouvel achat de la même offre s'ajoute à la suite du précédent.

## Louer un terrain ou un espace sportif

1. Ouvrez **Espaces** (`/espaces/`) et choisissez un espace (terrain de five, basket, salle, piscine…).
2. Consultez le **prix à l'heure**, la **capacité**, les **horaires** et les équipements.
3. Dans le bloc **Réserver un créneau** :
   - **1. Le jour** : choisissez une date dans le calendrier (jusqu'à 60 jours à l'avance) ; les jours déjà réservés sont signalés en orange ;
   - **2. L'heure** : choisissez une heure de début libre ;
   - **3. La durée** : de 1 à 6 heures ; le **total** se calcule automatiquement ;
   - **4. Qui paie ?** : **Je paie tout** (paiement immédiat) ou **Cotisation d'équipe** (chacun paie sa part, voir plus bas) ;
   - **Message au gestionnaire** (facultatif), par exemple « Match entre amis, 10 joueurs ».
4. Cliquez sur **Réserver et payer**, puis réglez la réservation.

![Réserver un créneau dans un espace sportif](captures/13-espace-reservation.jpg)

Après le paiement, la réservation est **en attente** : le gestionnaire la **confirme** ou la **refuse** avec un message. En cas de refus, vous êtes **remboursé automatiquement**. Retrouvez toutes vos réservations dans `/reservations/`.

> [!IMPORTANT]
> **Annulation gratuite jusqu'à 24 heures avant le créneau**, avec remboursement automatique. Passé ce délai, seul le gestionnaire peut annuler (et vous êtes alors remboursé).

### Payer à plusieurs : la cotisation d'équipe

Pour un match entre amis, personne n'a besoin d'avancer l'argent des autres.

1. À l'étape **4. Qui paie ?**, choisissez **Cotisation d'équipe**.
2. Indiquez le **nombre de joueurs** (de 2 à 30) et la durée de la collecte (**2 à 48 heures**). La **part de chacun** s'affiche aussitôt.
3. Validez : vous êtes le **capitaine**. La page de la cotisation montre le montant réuni, ce qu'il reste à réunir et qui a déjà payé.
4. Envoyez le **lien d'invitation** à vos coéquipiers (ou faites-leur scanner le **QR code** sur place). Chacun paie sa part avec MTN Mobile Money, Orange Money ou une carte, et reçoit **son propre reçu**.

Le créneau reste bloqué pendant la collecte. Quand la somme est réunie, la réservation est réglée et le gestionnaire la confirme comme d'habitude. Si elle ne l'est pas avant la date limite, **chaque part est remboursée automatiquement** et le créneau est libéré. Le capitaine peut aussi **annuler la cotisation** à tout moment.

> [!NOTE]
> Une part en cours de paiement est gardée 15 minutes : même si plusieurs joueurs paient en même temps, le total ne peut jamais être dépassé.

## Acheter dans la boutique

1. Ouvrez **Boutique** (`/boutique/`). Recherchez un article, filtrez par **catégorie** et triez les résultats.
2. Ouvrez un produit : son **état** (neuf, comme neuf, reconditionné, bon état), son **stock** et le nombre de ventes sont affichés.
3. Choisissez la **quantité**, puis cliquez sur **Ajouter au panier** (pour continuer vos achats) ou **Acheter maintenant**.
4. Ouvrez le **panier** (icône en haut à droite), vérifiez le contenu et passez la commande.
5. Indiquez **où livrer votre commande**, vérifiez le **récapitulatif** et le **total à payer**, puis payez.

![La boutique MITRUN](captures/15-boutique.jpg)

![Fiche produit : état, stock, quantité et achat](captures/16-produit.jpg)

### Suivre une commande

Dans **Mes commandes** (`/commandes/`), chaque commande passe par les étapes suivantes :

| Statut | Signification |
|---|---|
| **En attente de paiement** | La commande est créée mais pas encore payée |
| **Payée · à préparer** | Le vendeur a été prévenu et prépare le colis |
| **Expédiée** | Le colis est parti ; le vendeur peut ajouter des informations d'expédition |
| **Livrée** | Vous avez confirmé la réception (ou le vendeur a indiqué la livraison) |
| **Annulée / remboursée** | La commande a été annulée avant l'expédition et remboursée |

> [!WARNING]
> Une commande peut être annulée et remboursée **tant qu'elle n'est pas expédiée**. Après l'expédition, il n'y a plus d'annulation ni de retour.

## S'inscrire à un événement

1. Ouvrez **Événements** (`/evenements/`) : courses, tournois, stages.
2. Ouvrez un événement et cliquez sur **S'inscrire gratuitement** ou **S'inscrire et payer** : un événement payant passe par l'écran de paiement. **Me désinscrire** annule l'inscription (avec remboursement si elle était payée).
3. Vos inscriptions sont dans `/evenements/mes-inscriptions/`. Un rappel automatique vous est envoyé avant la date.

## Mes reçus et la vérification d'un reçu

Chaque paiement réussi produit un **reçu numéroté**, visible dans **Mes reçus** (menu du compte, ou `/recus/`). Chaque reçu peut être **téléchargé**.

![Mes reçus](captures/17-recus.jpg)

N'importe qui, même sans compte, peut **vérifier l'authenticité** d'un reçu : en scannant son **QR code**, ou sur la page `/recus/verifier/` en saisissant le **numéro du reçu** et le **code de vérification** de 8 caractères imprimé sous le QR code.

![Vérification publique d'un reçu](captures/35-verification-recu.jpg)

## Parrainer ses amis

La page **Parrainage** (`/parrainage/`) donne votre **code** et votre **lien d'invitation**. Lorsqu'un filleul effectue sa **première transaction**, vous recevez une récompense de **2 %** de son montant, plafonnée à **50 000 XAF**.

<div style="page-break-after: always;"></div>

# Guide de l'espace professionnel

## Devenir coach, gestionnaire, vendeur ou organisateur

Tout membre peut ajouter une ou plusieurs **activités professionnelles** à son compte. Chaque demande est **examinée à la main** par l'équipe MITRUN.

1. Ouvrez la page **Devenir pro** (`/devenir-pro/`), ou dans le menu du compte, **Ajouter une activité pro**.
2. **01 / Choisis ton activité** : **Coach**, **Gestionnaire d'espace**, **Vendeur** ou **Organisateur**.
3. **02 / Ton activité en détail** : les champs s'adaptent à l'activité choisie (jusqu'à **5 disciplines**, expérience, zone et tarif pour un coach : la première discipline cochée devient votre discipline principale, et un numéro indique l'ordre de vos choix ; structure et ville pour un gestionnaire, etc.).
4. Cochez **J'ai lu et j'approuve les conditions professionnelles** (commission de 5 %).
5. Cliquez sur **Envoyer ma demande**.

![Demande d'activité professionnelle](captures/18-devenir-pro.jpg)

Vous recevez la réponse par **notification** : un message de bienvenue si la demande est acceptée, ou le motif du refus.

> [!TIP]
> **Démarrage offert :** pas de commission sur les **10 premières ventes** d'une boutique ni sur les **7 premières visites** d'un profil de coach ou d'un espace. La commission de 5 % ne s'applique qu'ensuite.

## Le sélecteur de mode : profil personnel ou profil pro

Un membre reste toujours un sportif. Lorsqu'il a une activité pro validée, il **bascule instantanément** de l'une à l'autre, sans se reconnecter :

1. Cliquez sur votre **avatar** en haut à droite.
2. Dans **Changer de compte**, choisissez **Compte personnel** ou votre activité (**Coach**, **Gestionnaire d'espace**, **Vendeur**, **Organisateur**). Le mode actif est coché.
3. Le mode actif s'affiche sous votre nom dans le menu (par exemple « COACH »), et le menu propose alors **Espace pro** et **Booster & Vérifié**.

![Le sélecteur de mode dans le menu du compte](captures/19-selecteur-mode.jpg)

## Lire son tableau de bord pro

L'**Espace pro** (`/espace-pro/`) affiche votre activité **en direct** : le badge **LIVE** indique l'heure de la dernière mise à jour, qui se fait **toutes les 10 secondes**.

![Le tableau de bord de l'espace pro (coach)](captures/20-espace-pro.jpg)

### Comprendre les indicateurs (KPI)

| Indicateur | Ce qu'il mesure | Comment l'interpréter |
|---|---|---|
| **Mes revenus · ce mois-ci (net)** | Ce qui vous revient ce mois-ci, commission déduite | Votre gain réel ; c'est le chiffre à suivre en priorité |
| **Chiffre d'affaires** | Total payé par vos clients | Mesure le volume de votre activité |
| **Commission MITRUN** | Part prélevée par la plateforme (5 % après le démarrage offert) | Égale à 0 pendant le démarrage offert |
| **Transactions** | Nombre de paiements reçus | Rapporté au chiffre d'affaires, donne votre panier moyen |
| **Revenu net sur 30 jours** et **courbe** | Évolution jour par jour | Repérez les jours forts et l'effet de vos publications |
| **Santé de l'activité** (note sur 100) | Comparaison des 30 derniers jours avec les 30 précédents | « Excellente » quand vos indicateurs progressent |
| Nouveaux abonnés, publications, souscriptions | Les trois moteurs de la note de santé | « 4 vs 0 » : 4 sur la période, 0 sur la période précédente |

### La page Mes revenus

La page **Mes revenus** (`/espace-pro/revenus/`) détaille l'argent gagné :

- trois montants clés : **chiffre d'affaires**, **commission MITRUN** et **net pour toi** ;
- la répartition **par activité** ;
- la jauge du **démarrage offert** (par exemple 7/7 : période offerte terminée) ;
- le tableau de **toutes vos transactions** : date, objet, payeur, brut, commission, net et lien vers le **reçu** ;
- le bouton **Exporter en CSV**, pour ouvrir vos transactions dans un tableur.

![Mes revenus : chiffre d'affaires, commission et net](captures/21-revenus.jpg)

## Gérer son catalogue

### Coach : offres et séances

Dans **Mes offres** (`/espace-pro/offres/`) :

1. Cliquez sur **Nouvelle offre**. Choisissez le **type** (forfait de séances, abonnement mensuel ou package), le **titre**, la **description**, le **prix**, le **nombre de séances** et la **validité** en jours, et une photo.
2. **Modifier** change une offre existante ; **Retirer** la cache sans la supprimer (et **Proposer** la remet en ligne).
3. Dans **Souscriptions reçues**, cliquez sur **Décompter une séance** après chaque séance réalisée : le compteur de séances restantes du client diminue.

![Mes offres et souscriptions reçues](captures/22-offres-pro.jpg)

### Gestionnaire d'espace : espaces, créneaux et réservations

1. Dans **Mes espaces** (`/espace-pro/espaces/`), cliquez sur **Nouvel espace** : nom, type, description, adresse, ville, capacité, équipements, téléphone, **prix à l'heure** et photo.
2. Les **heures d'ouverture et de fermeture** définissent vos **disponibilités** : les clients ne peuvent réserver que dans cette plage, et jamais sur un créneau déjà pris.
3. Un espace est créé en **brouillon** ; publiez-le pour qu'il apparaisse dans l'annuaire.
4. Dans **Réservations reçues** (`/espace-pro/reservations/`), les onglets **À traiter**, **Confirmées** et **Historique** classent les demandes. **Confirmez** ou **refusez** chaque réservation payée avec un message ; une réservation confirmée peut encore être **annulée et remboursée** en indiquant une raison.

![Réservations reçues par un gestionnaire d'espace](captures/23-reservations-recues.jpg)

### Vendeur : produits et commandes

1. Dans **Mes produits** (`/espace-pro/produits/`), cliquez sur **Nouveau produit** : catégorie, état, prix, stock et photos.
2. Le **stock** s'affiche en couleur ; à 0, le produit indique « Rupture de stock » et ne peut plus être acheté.
3. **Masquer** retire un produit de la boutique sans le supprimer.
4. Dans **Commandes reçues**, préparez les commandes payées (bloc **À préparer et expédier**), renseignez les **informations d'expédition**, puis cliquez sur **Marquer comme expédiée**. L'acheteur peut ensuite **confirmer la réception**. Avant l'expédition, vous pouvez **annuler et rembourser** en indiquant un motif envoyé à l'acheteur.

![Mes produits, avec le niveau de stock](captures/24-produits-vendeur.jpg)

### Organisateur : événements

Dans **Mes événements** (`/espace-pro/evenements/`) : créez un événement en **brouillon**, **publiez**-le quand tout est prêt, consultez les **inscrits** et, si besoin, **annulez l'événement** : tous les inscrits sont alors prévenus et **remboursés automatiquement**.

![Mes événements : brouillon, publiés et terminés](captures/25-evenements-organisateur.jpg)

## Gagner en visibilité : Booster et badge Vérifié

La page **Booster & Vérifié** (`/espace-pro/booster-verifie/`) propose deux options de 30 jours :

| Option | Prix | Ce qu'elle apporte |
|---|---|---|
| **Booster** | 2 500 XAF / 30 jours | Vos offres sont marquées « Sponsorisé » et placées en tête du fil, de l'accueil et des recherches. Activé dès le paiement, cumulable |
| **Badge Vérifié** | 1 250 XAF / 30 jours | Badge « Vérifié » sur votre profil et vos cartes, après contrôle par l'équipe. Remboursé si la demande est refusée |

![Booster et badge Vérifié](captures/26-booster-verifie.jpg)

<div style="page-break-after: always;"></div>

# Guide d'administration du back-office

## Accéder au back-office

Le back-office (`/back-office/`) est réservé aux **comptes de l'équipe MITRUN**. Un membre ordinaire qui tente d'y accéder reçoit un refus ; un visiteur est redirigé vers la connexion. Seul un super-administrateur peut donner ou retirer l'accès équipe.

La **barre latérale** classe les rubriques en **9 catégories** : *Gestion des médias*, *Utilisateurs et comptes*, *Communauté*, *Événements*, *Coachs et réservations*, *Espaces sportifs*, *Boutique et commandes*, *Finances* et *Statistiques et rapports*. Le champ **Trouver une rubrique…** en haut du menu trouve une rubrique en quelques lettres. Une pastille orange indique le nombre d'éléments en attente (signalements, certifications).

Partout dans le back-office :

- une **confirmation** est demandée avant chaque action sensible (supprimer, restaurer, refuser) ;
- un bouton cliqué affiche **« Un instant… »** et ne peut pas être cliqué deux fois ;
- un **message vert** confirme la réussite, un **message rouge** explique ce qui ne va pas ;
- l'affichage s'adapte au **téléphone** et à la **tablette**.

## Piloter les métriques globales

La **Vue d'ensemble** affiche la plateforme à 360°, sur les 30 derniers jours comparés aux 30 précédents. Le badge **LIVE** se met à jour toutes les **30 secondes**.

![Vue d'ensemble du back-office](captures/27-backoffice.jpg)

| Élément | Ce qu'il montre |
|---|---|
| **Chiffre d'affaires global** | Total des paiements réussis sur la plateforme |
| **Commissions plateforme** | Revenus de MITRUN, avec le taux moyen réellement appliqué |
| **Volume Mobile Money** | Part des paiements réglés par MTN Mobile Money et Orange Money |
| **Athlètes inscrits** | Nombre de membres et nouveaux inscrits sur la période |
| **Finances · encaissements sur 30 jours** | Courbe des encaissements et des commissions, avec les paiements réussis et les remboursements |
| **Répartition des paiements** | Anneau par moyen de paiement (MTN, Orange, carte), en montant et en pourcentage |

Plus bas, la page détaille les **membres**, les **coachs**, l'**occupation des espaces**, la **boutique** (articles les plus vendus, panier moyen), les **communautés**, les **tâches à traiter** et la **qualité** du site. La page **Pilotage** présente ces chiffres **jour par jour** : volume des paiements, commissions, nouveaux membres, publications, paiements par objet et pros les plus actifs.

### Les statistiques par rubrique

Chaque catégorie du menu a sa page **Statistiques** : utilisateurs et comptes, communauté, événements, coachs et réservations, espaces sportifs, boutique et finances.

1. Choisissez la période : **jour**, **semaine**, **mois** ou **année**.
2. Lisez les graphiques en barres : la courbe montre la tendance, la période en cours est en pointillés, et le survol d'une barre donne le détail.
3. Cliquez sur **Rapport CSV** pour ouvrir les chiffres dans un tableur.

Seules des **données réelles** sont affichées : une rubrique sans activité reste vide plutôt que d'inventer des chiffres.

## Gérer les images du site sans coder

Les **bannières des pages** sont les grandes images panoramiques en tête des pages Coachs, Espaces, Boutique, Communautés, Événements et Publications.

1. Dans la barre latérale, ouvrez **Gestion des médias**, puis **Bannières des pages**.
2. Cliquez sur **Ajouter**.
3. Choisissez la **page** concernée, envoyez l'**image** (format panoramique 3:1), ajoutez un **titre** et un **texte** si besoin.
4. Laissez **Affichée** cochée pour la mettre en ligne immédiatement, puis cliquez sur **Ajouter**.

![Ajouter une bannière de page](captures/28-backoffice-bannieres.jpg)

### La médiathèque : toutes les images du site

La rubrique **Médiathèque · toutes les images** réunit **toutes les images du site, classées par page puis par section** : le logo, l'image des fenêtres de connexion, le grand visuel de l'accueil, la photo du pied de page, la vidéo de la carte Booster, les images par défaut… Des raccourcis en haut de page mènent à chaque page du site.

Pour chaque image :

1. **Remplacer** : choisissez un fichier ; l'**aperçu** change tout de suite, avant l'enregistrement. Cliquez sur **Envoyer et mettre en ligne**.
2. **Annuler le dernier changement** remet ce qui était en ligne juste avant (un second clic refait le changement).
3. **Original MITRUN** : l'image fournie avec le site est toujours disponible et se **restaure en un clic**.
4. **Historique** : chaque fichier envoyé y reste ; **Remettre en ligne** réaffiche une ancienne version.

**Rien ne se perd par erreur** : une image remplacée reste dans l'historique, et retirer une image personnalisée fait revenir l'image d'origine ; le site n'affiche donc jamais d'image cassée. Seule une **ancienne version** de l'historique peut être supprimée définitivement, volontairement et après confirmation ; l'image en ligne et celle que rétablit « Annuler » ne peuvent pas l'être.

Les images des contenus (couverture d'un événement, photo d'un produit, d'une communauté…) se gèrent de la même façon depuis la fiche de l'élément, encart **Images et affichage**. La rubrique **À la une** choisit les éléments mis en avant sur l'accueil, et **Événements à l'accueil** place un événement dans la section « Événements » de l'accueil pour une période donnée.

![Remplacer le logo et les visuels du site](captures/29-backoffice-visuels.jpg)

### Afficher une image en couleur ou en noir et blanc

Chaque image (visuel du site, bannière, photo d'un coach, d'un événement, d'un produit…) propose un **Mode d'affichage** : **Couleur** ou **Noir et blanc**.

1. Cliquez sur le mode voulu : l'aperçu change **immédiatement**.
2. Enregistrez : l'image s'affiche dans ce mode **partout sur le site**.
3. Pour revenir en arrière, cliquez simplement sur **Couleur**.

Le fichier d'origine **n'est jamais modifié** : le noir et blanc est un simple réglage d'affichage, réversible à tout moment.

### Les auteurs de la page « Découvrir Mitrun »

La section **02 / Les auteurs** de la page `/decouvrir/` présente l'équipe en cartes portrait (photo, prénom et **NOM**, rôle, courte description), avec une carte vert citron inclinée derrière chacune.

1. Ouvrez **Gestion des médias › Auteurs (Découvrir Mitrun)**, puis **Ajouter**.
2. Renseignez le **prénom**, le **nom**, le **rôle**, une **description** (220 caractères au plus) et la **photo** (portrait de préférence ; noir et blanc par défaut, modifiable).
3. Le champ **Ordre** fixe l'ordre des cartes (les plus petits numéros d'abord) ; décochez **Affiché** pour masquer un auteur sans le supprimer.

Sans photo, la carte affiche l'initiale de l'auteur. Tant qu'aucun auteur n'est saisi, la page affiche la liste de noms saisie dans les paramètres du site (Page À propos).

> [!NOTE]
> Chaque fichier envoyé est contrôlé (vraie nature du fichier et taille maximale). Toute modification est inscrite au **journal d'audit**, avec les anciennes et les nouvelles valeurs.

## Modérer les signalements

La page **Modération** regroupe les signalements **par contenu**, du plus signalé au moins signalé.

1. Lisez le contenu signalé, les **motifs** et les membres qui l'ont signalé.
2. **Voir le contenu** l'ouvre dans son contexte ; **Fiche** affiche le détail.
3. Décidez :
   - **Classer sans suite** : le contenu reste en ligne et les signalements sont fermés ;
   - **Masquer le contenu** : la publication, le commentaire ou la story disparaît, et tous ses signalements sont traités d'un coup.

![Modération des signalements](captures/30-backoffice-moderation.jpg)

Les compteurs en haut de page indiquent les contenus signalés, les contenus masqués et les signalements classés sur 30 jours.

## Valider les demandes pro et les badges Vérifié

- **Demandes pro** : les onglets **En attente**, **Acceptée** et **Refusée** classent les demandes. Pour chacune, l'équipe lit les informations (discipline, expérience, zone, tarif, présentation, liens) puis **accepte** ou **refuse** avec un message, envoyé au membre.
- **Certifications Vérifié** : les badges payés à contrôler apparaissent ici. L'équipe valide le badge ou le refuse avec un **message au pro** ; un refus **rembourse** automatiquement le pro.

![Demandes pro examinées par l'équipe](captures/31-backoffice-demandes-pro.jpg)

## Régler les paramètres économiques

La page **Paramètres économiques** modifie, sans code, les règles financières. Les changements s'appliquent aux **prochaines transactions**.

![Paramètres économiques](captures/32-backoffice-parametres.jpg)

| Paramètre | Valeur par défaut |
|---|---|
| Commission | 5 % |
| Ventes offertes par boutique | 10 |
| Visites offertes par coach / par espace | 7 / 7 |
| Prix du Booster | 2 500 XAF |
| Prix du badge Vérifié | 1 250 XAF |
| Durée d'un mois de Booster ou de badge | 30 jours |
| Récompense et plafond du parrainage | 2 % · 50 000 XAF |

## Les 32 sections de gestion

Les 9 catégories du menu contiennent 32 sections (membres, profils, publications, stories, espaces, réservations, cotisations d'équipe, produits, commandes, paiements, reçus, médiathèque, auteurs, journal d'audit…). Chacune propose une **liste** avec recherche et filtres, et les actions **ajouter**, **voir**, **modifier** et **supprimer**.

> [!WARNING]
> Les **paiements**, le **grand livre**, les **reçus** et le **journal d'audit** sont en **lecture seule**. Un élément lié à un paiement ne peut pas être supprimé : la fenêtre de suppression explique pourquoi.

<div style="page-break-after: always;"></div>

# FAQ et résolution des problèmes

## Questions fréquentes

| Question | Réponse |
|---|---|
| L'inscription est-elle payante ? | Non. MITRUN est gratuit pour les sportifs. Seuls les achats (séances, réservations, articles, inscriptions payantes) et les options pro sont payants. |
| Puis-je être sportif et coach avec le même compte ? | Oui. Vos activités pro s'ajoutent à votre compte personnel ; passez de l'une à l'autre avec le sélecteur de mode. |
| Combien de temps faut-il pour qu'une demande pro soit validée ? | Chaque demande est examinée à la main par l'équipe ; vous êtes prévenu par notification dès la décision. |
| Comment prouver un paiement ? | Avec votre reçu numéroté : son QR code et son code de vérification permettent à n'importe qui de vérifier son authenticité. |
| Puis-je annuler une réservation ? | Oui, gratuitement jusqu'à 24 heures avant le créneau, avec remboursement automatique. |
| Mes amis peuvent-ils payer leur part d'un terrain ? | Oui, avec la **cotisation d'équipe** : chacun paie sa part par le lien d'invitation. Si la somme n'est pas réunie à temps, tout le monde est remboursé. |
| Puis-je annuler une commande ? | Oui, tant qu'elle n'est pas expédiée ; vous êtes alors remboursé. |
| Que se passe-t-il si un événement est annulé ? | Tous les inscrits sont prévenus et remboursés automatiquement. |
| Combien coûte MITRUN à un professionnel ? | Rien pendant le démarrage offert (10 ventes ou 7 visites), puis 5 % de commission sur chaque transaction. Booster et Vérifié sont facultatifs. |
| L'équipe peut-elle perdre une image en la remplaçant ? | Non. Chaque fichier reste dans l'historique de la médiathèque et l'image d'origine se restaure en un clic. |
| Le site fonctionne-t-il sur téléphone ? | Oui. Toutes les pages s'adaptent aux smartphones, en thème sombre comme en thème clair. |

## Résolution des problèmes courants

| Problème | Cause probable | Solution |
|---|---|---|
| « Identifiants incorrects » à la connexion | Faute de frappe dans le pseudo ou le mot de passe | Vérifiez le pseudo (par exemple un seul tiret bas dans `five_arena`) ; vous pouvez aussi vous connecter avec votre e-mail |
| Compte bloqué après plusieurs essais | 5 tentatives incorrectes | Attendez 15 minutes ou utilisez **Mot de passe oublié ?** |
| Le lien de réinitialisation ne fonctionne plus | Lien expiré (2 heures) ou déjà utilisé | Refaites une demande de réinitialisation |
| Une photo est refusée | Format ou taille non acceptés | Utilisez JPEG, PNG ou WebP de moins de 5 Mo (vidéo : MP4, MOV ou WebM de moins de 30 Mo) |
| Le bouton micro ne fonctionne pas | Le navigateur bloque le micro hors HTTPS | Utilisez le site en HTTPS (ou en local) et autorisez le micro |
| Impossible de choisir un créneau | Créneau déjà réservé, hors horaires ou date trop lointaine | Choisissez un autre jour ou une autre heure, dans les 60 jours à venir |
| Le produit ne s'ajoute pas au panier | Rupture de stock | Choisissez un autre produit ou revenez plus tard |
| Le paiement a échoué | Échec chez l'opérateur (ou choisi en démonstration) | Cliquez sur **Réessayer** ou **Changer de moyen de paiement** |
| L'espace pro n'apparaît pas dans le menu | Aucune activité pro validée, ou mode personnel actif | Faites une demande sur `/devenir-pro/`, puis choisissez votre activité dans **Changer de compte** |
| Une modification du site n'apparaît pas | Ancienne version gardée en mémoire par le navigateur | Rechargez la page (Ctrl + F5) |
| Message « Trop de requêtes » | Protection contre les abus | Patientez quelques instants avant de recommencer |

## Besoin d'aide ?

Le formulaire **Contact** (`/contact/`) permet d'écrire à l'équipe MITRUN. Les messages arrivent dans le back-office, rubrique **Messages de contact**.
