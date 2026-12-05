# Construit le diaporama de soutenance au format PowerPoint (.pptx), AVEC de vraies animations
# PowerPoint, en pilotant PowerPoint lui-même (aucun logiciel à installer).
#   powershell -ExecutionPolicy Bypass -File docs\soutenance\_outils\diaporama_pptx.ps1
# Entrées : docs\soutenance\_build\diapos\ (photos, logo, captures) et docs\soutenance\_build\diaporama-relu\project\slides\ (notes).
# Sortie  : docs\soutenance\05_Diaporama_soutenance_MITRUN.pptx (+ aperçus PNG dans _build\pptx-apercu).

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)          # docs\soutenance
$img = Join-Path $root '_build\diapos'
$notesDir = Join-Path $root '_build\diaporama-relu\project\slides'
$out = Join-Path $root '05_Diaporama_soutenance_MITRUN.pptx'
$preview = Join-Path $root '_build\pptx-apercu'
New-Item -ItemType Directory -Force $preview | Out-Null

# --- Identité MITRUN -----------------------------------------------------------------------
$FONT_H = 'Bahnschrift SemiBold Condensed'   # titres condensés en capitales (proches d'Oswald)
$FONT_B = 'Segoe UI'; $FONT_BS = 'Segoe UI Semibold'
function C([string]$hex) { [int]("0x" + $hex.Substring(0, 2)) + 256 * [int]("0x" + $hex.Substring(2, 2)) + 65536 * [int]("0x" + $hex.Substring(4, 2)) }
$INK = '0B0C0A'; $INK2 = '151714'; $PAPER = 'F4F5F0'; $LIME = 'B8FF4F'; $OLIVE = '3F6000'; $WHITE = 'FFFFFF'
$MUTED_D = 'A9AEA3'; $MUTED_L = '4A4F45'; $LINE_D = '2C2F2A'; $LINE_L = 'D5D9CE'

# Effets PowerPoint (énumérations MsoAnimEffect / MsoAnimTriggerType)
$FADE = 10; $ASCEND = 39; $FLY = 2; $ZOOM = 23; $AUTO = 2; $CLICK = 1
$script:n = 0

function Name($sh) { $script:n++; $sh.Name = "mitrun_$($script:n)"; $sh }

function Txt($s, [string]$text, $l, $t, $w, $h, $size, $color, $font = $FONT_B, [bool]$bold = $false, [int]$align = 1) {
    $sh = $s.Shapes.AddTextbox(1, $l, $t, $w, $h)
    $tf = $sh.TextFrame; $tf.WordWrap = -1; $tf.AutoSize = 0
    $tf.MarginLeft = 0; $tf.MarginRight = 0; $tf.MarginTop = 0; $tf.MarginBottom = 0
    $r = $tf.TextRange; $r.Text = $text
    $r.Font.Name = $font; $r.Font.Size = $size; $r.Font.Color.RGB = (C $color); $r.Font.Bold = $(if ($bold) { -1 } else { 0 })
    $r.ParagraphFormat.Alignment = $align
    Name $sh
}

function Dot($sh) { # dernier caractère (le point) en vert citron
    $r = $sh.TextFrame.TextRange; $r.Characters($r.Length, 1).Font.Color.RGB = (C $LIME)
}

function Box($s, $l, $t, $w, $h, $fill, $line = $null, [double]$radius = 0.12, [int]$kind = 5) {
    $sh = $s.Shapes.AddShape($kind, $l, $t, $w, $h)
    if ($kind -eq 5) { $sh.Adjustments.Item(1) = $radius }
    $sh.Fill.Solid(); $sh.Fill.ForeColor.RGB = (C $fill)
    if ($line) { $sh.Line.Visible = -1; $sh.Line.ForeColor.RGB = (C $line); $sh.Line.Weight = 1 } else { $sh.Line.Visible = 0 }
    $sh.Shadow.Visible = 0
    Name $sh
}

function Badge($s, $l, $t, $d, $fill, [string]$text, $color, $size = 12) {
    $sh = Box $s $l $t $d $d $fill $null 0 9   # 9 = ellipse
    $r = $sh.TextFrame.TextRange; $r.Text = $text; $r.Font.Name = $FONT_BS; $r.Font.Size = $size; $r.Font.Bold = -1; $r.Font.Color.RGB = (C $color)
    $r.ParagraphFormat.Alignment = 2; $sh.TextFrame.VerticalAnchor = 3
    $sh.TextFrame.MarginLeft = 0; $sh.TextFrame.MarginRight = 0; $sh.TextFrame.MarginTop = 0; $sh.TextFrame.MarginBottom = 0
    $sh
}

function Pic($s, [string]$file, $l, $t, $w, $h, [bool]$frame = $false) {
    $sh = $s.Shapes.AddPicture((Join-Path $img $file), 0, -1, $l, $t, $w, $h)
    if ($frame) { $sh.Line.Visible = -1; $sh.Line.ForeColor.RGB = (C $LINE_D); $sh.Line.Weight = 1 }
    Name $sh
}

function Grp($s, $shapes) { Name ($s.Shapes.Range([object[]]@($shapes | ForEach-Object { $_.Name })).Group()) }

function Anim($s, $sh, [int]$fx = $FADE, [int]$trigger = $AUTO, [double]$delay = 0, [double]$dur = 0.5, [int]$dir = 0) {
    $e = $s.TimeLine.MainSequence.AddEffect($sh, $fx, 0, $trigger)
    if ($dir) { $e.EffectParameters.Direction = $dir }
    $e.Timing.Duration = $dur; $e.Timing.TriggerDelayTime = $delay
}

function Head($s, [string]$eyebrow, [string]$title, [bool]$dark) {
    $eb = Txt $s $eyebrow 64 50 832 18 12 $(if ($dark) { $LIME } else { $OLIVE }) $FONT_BS $true
    $eb.TextFrame2.TextRange.Font.Spacing = 2
    $tt = Txt $s $title 64 70 832 90 38 $(if ($dark) { $WHITE } else { $INK }) $FONT_H
    $tt.TextFrame.TextRange.ParagraphFormat.SpaceWithin = 0.9
    Anim $s $tt $ASCEND $AUTO 0 0.6
    $tt
}

function NewSlide([string]$bg, [string]$id) {
    $s = $pres.Slides.Add($pres.Slides.Count + 1, 12)
    $s.FollowMasterBackground = 0; $s.Background.Fill.Solid(); $s.Background.Fill.ForeColor.RGB = (C $bg)
    $s.SlideShowTransition.EntryEffect = 3849; $s.SlideShowTransition.Duration = 0.6
    $num = $pres.Slides.Count
    $file = Join-Path $notesDir "$id.html"
    if ($script:discours.ContainsKey($num)) {
        $s.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text = $script:discours[$num]
    }
    elseif (Test-Path $file) {
        $html = [IO.File]::ReadAllText($file, [Text.Encoding]::UTF8)
        $m = [regex]::Match($html, '<aside>(.*?)</aside>', 'Singleline')
        if ($m.Success) { $s.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text = [Net.WebUtility]::HtmlDecode($m.Groups[1].Value) }
    }
    $s
}

# --- Notes du présentateur : le discours du livrable 6, clic par clic --------------------------
# Pour chaque « ## Diapositive N », on garde les répliques (lignes « > ») et les repères
# « **▶ CLIC** » / « **◆ ACTION** », sans la mise en forme Markdown.
$script:discours = @{}
$md = Join-Path $root '06_Discours_soutenance_MITRUN.md'
if (Test-Path $md) {
    $text = [IO.File]::ReadAllText($md, [Text.Encoding]::UTF8) -replace "`r", ''
    foreach ($m in [regex]::Matches($text, '(?ms)^## Diapositive (\d+)[^\n]*\n(.*?)(?=^#{1,2} |\z)')) {
        $lines = foreach ($l in ($m.Groups[2].Value -split "`n")) {
            $l = $l.Trim()
            if ($l.StartsWith('> ')) { $l.Substring(2) }
            elseif ($l -match '^\*\*([▶◆][^*]*)\*\*(.*)$') { '[' + $Matches[1].Trim() + ']' + $Matches[2] }
        }
        $script:discours[[int]$m.Groups[1].Value] = ($lines -join "`r")
    }
}

$ppt = New-Object -ComObject PowerPoint.Application
try {
    $pres = $ppt.Presentations.Add(0)
    $pres.PageSetup.SlideWidth = 960; $pres.PageSetup.SlideHeight = 540

    # 1 · Couverture -----------------------------------------------------------------------
    $s = NewSlide $INK 'cover'
    Pic $s 'cover.jpg' 0 0 960 540 | Out-Null
    $logo = Pic $s 'logo.png' 64 46 32 28
    $word = Txt $s 'MITRUN.' 104 46 200 30 20 $WHITE 'Segoe UI Black'; $word.TextFrame.TextRange.Font.Italic = -1; Dot $word
    $brand = Grp $s @($logo, $word)
    $eb = Txt $s '[ SOUTENANCE DE FIN DE FORMATION ]' 64 168 600 18 12 $LIME $FONT_BS $true; $eb.TextFrame2.TextRange.Font.Spacing = 2
    $title = Txt $s "CREATIVE`rSPORT`rECOSYSTEM." 64 190 640 210 66 $WHITE $FONT_H; $title.TextFrame.TextRange.ParagraphFormat.SpaceWithin = 0.85; Dot $title
    $lead = Txt $s 'La plateforme qui réunit tout le sport camerounais' 64 400 640 24 17 $MUTED_D
    $sep = Box $s 64 440 832 1 '3A3D38' $null 0 1
    $cols = @(@(64, 200, 'Présenté par', 'GOUDJO Arsène Pavel'), @(272, 240, 'Formation', 'Fullstack Python · LocalHost Academy'), @(528, 180, 'Encadreur', 'Ngamaleu Donard'), @(716, 180, 'Soutenance', 'Décembre 2026'))
    $infos = @($sep)
    foreach ($c in $cols) {
        $infos += Txt $s $c[2].ToUpper() $c[0] 454 $c[1] 14 10 $LIME $FONT_BS $true
        $infos += Txt $s $c[3] $c[0] 470 $c[1] 36 13 $WHITE $FONT_BS
    }
    $info = Grp $s $infos
    Anim $s $brand $FADE $AUTO 0 0.5; Anim $s $eb $FADE $AUTO 0.15; Anim $s $title $ASCEND $AUTO 0.25 0.7; Anim $s $lead $FADE $AUTO 0.6; Anim $s $info $FADE $AUTO 0.8

    # 2 · Le constat (4 clics) -------------------------------------------------------------
    $s = NewSlide $PAPER 'probleme'
    Head $s '[ LE CONSTAT ]' "LE SPORT EST PARTOUT.`rSON ORGANISATION, NULLE PART." $false | Out-Null
    $items = @(@('Trouver', 'Coachs et terrains se cherchent sur WhatsApp et Facebook'), @('Réserver', "Par téléphone, sans confirmation ni règle d’annulation"), @('Payer', 'En espèces ou Mobile Money, sans aucun reçu'), @('Gérer', 'Aucun outil pour suivre ses revenus et ses clients'))
    for ($i = 0; $i -lt 4; $i++) {
        $x = 64 + $i * 212; $y = 190
        $card = Box $s $x $y 196 230 $WHITE $LINE_L 0.1
        $num = Badge $s ($x + 20) ($y + 20) 30 $INK ('0' + ($i + 1)) $LIME 11
        $h3 = Txt $s $items[$i][0].ToUpper() ($x + 20) ($y + 66) 156 28 22 $INK $FONT_H
        $tx = Txt $s $items[$i][1] ($x + 20) ($y + 102) 156 110 14 $MUTED_L
        Anim $s (Grp $s @($card, $num, $h3, $tx)) $ASCEND $CLICK 0 0.5
    }

    # 3 · Problématique ------------------------------------------------------------------------
    $s = NewSlide $LIME 'problematique'
    $eb = Txt $s '[ PROBLÉMATIQUE ]' 64 140 832 18 12 $INK $FONT_BS $true; $eb.TextFrame2.TextRange.Font.Spacing = 2
    $st = Txt $s 'COMMENT OFFRIR AUX ACTEURS DU SPORT CAMEROUNAIS UNE PLATEFORME UNIQUE, FIABLE ET ADAPTÉE AUX USAGES LOCAUX ?' 64 166 832 210 40 $INK $FONT_H
    $st.TextFrame.TextRange.ParagraphFormat.SpaceWithin = 0.95
    $ld = Txt $s 'Français · francs CFA · Mobile Money · confiance dans chaque échange' 64 392 832 28 18 $INK
    Anim $s $eb $FADE $AUTO 0; Anim $s $st $ASCEND $AUTO 0.15 0.7; Anim $s $ld $FADE $AUTO 0.6

    # 4 · La solution -------------------------------------------------------------------------
    $s = NewSlide $INK 'solution'
    Head $s '[ LA SOLUTION ]' "MITRUN RÉUNIT TOUT L’ÉCOSYSTÈME" $true | Out-Null
    $big = Txt $s "UN COMPTE.`rPLUSIEURS`rCASQUETTES." 64 140 270 120 34 $WHITE $FONT_H; $big.TextFrame.TextRange.ParagraphFormat.SpaceWithin = 0.95; Dot $big
    $t1 = Txt $s 'Un sélecteur de mode pour passer de son compte personnel à son compte pro, sans se reconnecter.' 64 270 270 64 14 $MUTED_D
    $t2 = Txt $s "+ l’équipe MITRUN, qui pilote tout depuis le back-office." 64 344 270 44 14 $WHITE
    Anim $s $big $ASCEND $AUTO 0.1 0.6; Anim $s $t1 $FADE $AUTO 0.3; Anim $s $t2 $FADE $AUTO 0.4
    $roles = @(@('Sportif', 'publie, réserve, achète'), @('Coach', 'vend ses séances et forfaits'), @('Gestionnaire', 'loue ses terrains et ses salles'), @('Vendeur', 'tient sa boutique'), @('Organisateur', 'remplit ses événements'))
    for ($i = 0; $i -lt 5; $i++) {
        $y = 140 + $i * 56
        $b = Box $s 370 $y 526 46 $INK2 $LINE_D 0.25
        $rn = Txt $s $roles[$i][0].ToUpper() 388 ($y + 11) 150 26 19 $LIME $FONT_H
        $rt = Txt $s $roles[$i][1] 548 ($y + 13) 330 22 14 $WHITE
        Anim $s (Grp $s @($b, $rn, $rt)) $FLY $AUTO (0.2 + 0.1 * $i) 0.5 4
    }

    # 5 · Étude comparative ---------------------------------------------------------------------
    $s = NewSlide $PAPER 'comparatif'
    Head $s '[ ÉTUDE COMPARATIVE ]' 'CE QUE LES AUTRES FONT À MOITIÉ' $false | Out-Null
    $rows = @(@('Fonction', 'Strava', 'Playtomic', 'Eventbrite', 'MITRUN'), @('Réseau social sportif', 'Oui', 'Partiel', 'Non', 'Oui'), @('Coachs et terrains', 'Non', 'Partiel', 'Non', 'Oui'), @('Boutique', 'Non', 'Non', 'Non', 'Oui'), @('Événements', 'Partiel', 'Partiel', 'Oui', 'Oui'), @('Mobile Money (MTN, Orange)', 'Non', 'Non', 'Non', 'Oui'), @('Pensé pour le Cameroun', 'Non', 'Non', 'Non', 'Oui'))
    $tsh = $s.Shapes.AddTable(7, 5, 64, 140, 832, 245); $tsh = Name $tsh; $tb = $tsh.Table
    $tb.ApplyStyle('{2D5ABB26-0587-4C30-8999-92F81FD0307C}')
    $widths = @(300, 133, 133, 133, 133); for ($c = 1; $c -le 5; $c++) { $tb.Columns.Item($c).Width = $widths[$c - 1] }
    for ($r = 1; $r -le 7; $r++) {
        for ($c = 1; $c -le 5; $c++) {
            $cell = $tb.Cell($r, $c); $shp = $cell.Shape
            $shp.Fill.Visible = -1; $shp.Fill.Solid()
            $shp.Fill.ForeColor.RGB = (C $(if ($r -eq 1) { $INK } elseif ($r % 2 -eq 0) { $WHITE } else { 'F5F6F1' }))
            $tr = $shp.TextFrame.TextRange; $tr.Text = $rows[$r - 1][$c - 1]; $tr.Font.Name = $(if ($r -eq 1) { $FONT_BS } else { $FONT_B })
            $tr.Font.Size = $(if ($r -eq 1) { 12 } else { 14 })
            $tr.Font.Color.RGB = (C $(if ($r -eq 1) { $(if ($c -eq 5) { $LIME } else { $WHITE }) } elseif ($c -eq 5) { $OLIVE } else { $INK }))
            if ($c -eq 5 -or $r -eq 1) { $tr.Font.Bold = -1 }
            $shp.TextFrame.MarginLeft = 10; $shp.TextFrame.VerticalAnchor = 3
            $bd = $cell.Borders.Item(3); $bd.Visible = -1; $bd.ForeColor.RGB = (C $LINE_L); $bd.Weight = 1
        }
        $tb.Rows.Item($r).Height = 34
    }
    $note = Txt $s "Fonctions publiques principales de chaque service au moment de l’étude." 64 410 832 20 11 $MUTED_L; $note.TextFrame.TextRange.Font.Italic = -1
    Anim $s $tsh $FADE $AUTO 0.2 0.6; Anim $s $note $FADE $AUTO 0.6

    # 6 · Méthode ------------------------------------------------------------------------------
    $s = NewSlide $INK 'methode'
    Head $s '[ MÉTHODE AGILE ]' '14 PHASES, CHACUNE LIVRÉE, TESTÉE, DÉMONTRÉE' $true | Out-Null
    $tw = (832 - 13 * 4) / 14
    for ($i = 0; $i -lt 14; $i++) {
        $fill = $(if ($i -le 3) { $LIME } elseif ($i -le 9) { 'E8F7CF' } else { $PAPER })
        $tile = Box $s (64 + $i * ($tw + 4)) 140 $tw 32 $fill $null 0.2
        $r = $tile.TextFrame.TextRange; $r.Text = "$i"; $r.Font.Name = $FONT_H; $r.Font.Size = 16; $r.Font.Color.RGB = (C $INK); $r.ParagraphFormat.Alignment = 2
        $tile.TextFrame.VerticalAnchor = 3
        Anim $s $tile $FADE $AUTO (0.15 + 0.05 * $i) 0.3
    }
    $groups = @(@('Phases 0 à 3', 'Fondations', 'Socle sécurisé, comptes, activités pro, paiements'), @('Phases 4 à 9', 'Fonctions', 'Réservations, offres, boutique, réseau social, messagerie, événements'), @('Phases 10 à 13', 'Pilotage', 'Accueil, espaces pro, back-office, recette'))
    for ($i = 0; $i -lt 3; $i++) {
        $x = 64 + $i * 282.67; $y = 192
        $b = Box $s $x $y 266.67 150 $INK2 $LINE_D 0.1
        $tg = Txt $s $groups[$i][0].ToUpper() ($x + 20) ($y + 18) 226 16 11 $LIME $FONT_BS $true
        $h3 = Txt $s $groups[$i][1].ToUpper() ($x + 20) ($y + 40) 226 30 24 $WHITE $FONT_H
        $tx = Txt $s $groups[$i][2] ($x + 20) ($y + 76) 226 64 13 $MUTED_D
        Anim $s (Grp $s @($b, $tg, $h3, $tx)) $ASCEND $AUTO (0.9 + 0.12 * $i) 0.5
    }
    $bt = Txt $s 'Terminé = règles respectées · tests au vert · aucune erreur au contrôle Django · vérifié sur smartphone' 64 368 832 40 13 $MUTED_D
    Anim $s $bt $FADE $AUTO 1.4

    # 7 · Architecture -------------------------------------------------------------------------
    $s = NewSlide $PAPER 'architecture'
    Head $s '[ ARCHITECTURE ]' 'DJANGO, MYSQL ET UNE COUCHE DE SERVICES' $false | Out-Null
    $layers = @(@('Navigateur', ' · HTML, CSS et JavaScript natifs'), @('Sécurité', ' · HTTPS, CSP, CSRF, sessions'), @('Vues et formulaires', ' · droits, validation, limitation'), @('Services métier', ' · les 21 règles de gestion, à un seul endroit'), @('Base de données', " · MySQL 8.4 (InnoDB), via l’ORM Django"))
    for ($i = 0; $i -lt 5; $i++) {
        $key = ($i -eq 3)
        $bar = Box $s 64 (140 + $i * 50) 460 40 $(if ($key) { $LIME } else { $WHITE }) $(if ($key) { $null } else { $LINE_L }) 0.2
        $tf = $bar.TextFrame; $tf.MarginLeft = 16; $tf.VerticalAnchor = 3
        $r = $tf.TextRange; $r.Text = $layers[$i][0] + $layers[$i][1]; $r.Font.Name = $FONT_B; $r.Font.Size = 14; $r.Font.Color.RGB = (C $INK); $r.ParagraphFormat.Alignment = 1
        $r.Characters(1, $layers[$i][0].Length).Font.Bold = -1
        Anim $s $bar $FLY $AUTO (0.15 + 0.1 * $i) 0.5 4
    }
    $nums = @(@('19', 'applications'), @('60', 'tables'), @('196', 'routes'), @('3', 'dépendances : Django, Pillow, mysqlclient'))
    for ($i = 0; $i -lt 4; $i++) {
        $x = 552 + ($i % 2) * 176; $y = 140 + [math]::Floor($i / 2) * 124
        $b = Box $s $x $y 164 112 $WHITE $LINE_L 0.1
        $nb = Txt $s $nums[$i][0] ($x + 18) ($y + 12) 130 50 44 $OLIVE $FONT_H
        $lb = Txt $s $nums[$i][1] ($x + 18) ($y + 66) 132 36 13 $MUTED_L
        Anim $s (Grp $s @($b, $nb, $lb)) $ASCEND $AUTO (0.4 + 0.1 * $i) 0.5
    }

    # 8 · Parcours du sportif ------------------------------------------------------------------
    $s = NewSlide $INK 'sportif'
    Head $s '[ LE PARCOURS DU SPORTIF ]' 'UN RÉSEAU SOCIAL POUR LE SPORT' $true | Out-Null
    $p1 = Pic $s '06-fil.jpg' 64 140 410 256 $true; $c1 = Txt $s 'Le fil : publications, stories, commentaires, quatre onglets' 64 406 410 40 13 $MUTED_D
    $p2 = Pic $s '04-mon-espace.jpg' 486 140 410 256 $true; $c2 = Txt $s 'Mon espace : rendez-vous, forfaits, commandes, communautés' 486 406 410 40 13 $MUTED_D
    Anim $s $p1 $ASCEND $AUTO 0.15 0.6; Anim $s $c1 $FADE $AUTO 0.4; Anim $s $p2 $ASCEND $AUTO 0.35 0.6; Anim $s $c2 $FADE $AUTO 0.6

    # 9 · Réservation --------------------------------------------------------------------------
    $s = NewSlide $PAPER 'reservation'
    Head $s '[ RÉSERVATION ET PAIEMENT ]' 'RÉSERVER, PAYER, RECEVOIR UN REÇU' $false | Out-Null
    $pic = Name ($s.Shapes.AddPicture((Join-Path $img '13-espace-reservation.jpg'), 0, -1, 64, 140, -1, -1))
    $pic.PictureFormat.CropTop = $pic.Height * 16 / 1000   # masque le titre coupé en haut de la capture
    $pic.LockAspectRatio = -1; $pic.Width = 480; $pic.Left = 64; $pic.Top = 140
    $pic.Line.Visible = -1; $pic.Line.ForeColor.RGB = (C $LINE_L)
    Anim $s $pic $FADE $AUTO 0.1 0.6
    $steps = @("Choisir le jour, l’heure et la durée", 'Payer par MTN, Orange ou carte', 'Recevoir un reçu numéroté')
    for ($i = 0; $i -lt 3; $i++) {
        $y = 148 + $i * 46
        $bd = Badge $s 572 $y 26 $INK ('' + ($i + 1)) $LIME 12
        $tx = Txt $s $steps[$i] 608 ($y + 4) 288 36 14 $INK
        Anim $s (Grp $s @($bd, $tx)) $FLY $AUTO (0.3 + 0.12 * $i) 0.5 4
    }
    $pn = Box $s 572 296 324 80 $INK $null 0.15
    $pt = Txt $s 'MIT-2026-000004' 592 308 290 30 26 $LIME $FONT_H
    $ps = Txt $s 'Vérifiable par QR code, même sans compte' 592 344 290 20 12 $WHITE
    Anim $s (Grp $s @($pn, $pt, $ps)) $ASCEND $AUTO 0.75 0.5
    $nt = Txt $s "Annulation gratuite jusqu’à 24 h · remboursement automatique" 572 392 324 40 12 $MUTED_L
    Anim $s $nt $FADE $AUTO 0.95

    # 10 · Espace pro --------------------------------------------------------------------------
    $s = NewSlide $INK 'espace-pro'
    $eb = Txt $s '[ ESPACE PROFESSIONNEL ]' 64 96 280 18 12 $LIME $FONT_BS $true; $eb.TextFrame2.TextRange.Font.Spacing = 2
    $tt = Txt $s "LE PRO PILOTE`rSON ACTIVITÉ" 64 116 280 90 38 $WHITE $FONT_H; $tt.TextFrame.TextRange.ParagraphFormat.SpaceWithin = 0.9
    Anim $s (Grp $s @($eb, $tt)) $ASCEND $AUTO 0 0.6
    $pic = Pic $s '20-espace-pro.jpg' 360 105 536 335 $true
    Anim $s $pic $FADE $AUTO 0.15 0.6
    $pts = @(@('Revenus nets, commission, transactions', 'ce mois-ci et sur 30 jours'), @('En direct, toutes les 10 secondes', 'sans recharger la page'), @("Santé de l’activité notée sur 100", '30 derniers jours contre les 30 précédents'))
    for ($i = 0; $i -lt 3; $i++) {
        $y = 226 + $i * 64
        $a = Txt $s $pts[$i][0] 64 $y 270 22 15 $WHITE $FONT_BS
        $b = Txt $s $pts[$i][1] 64 ($y + 22) 270 34 12 $MUTED_D
        Anim $s (Grp $s @($a, $b)) $FLY $AUTO (0.35 + 0.12 * $i) 0.5 4
    }

    # 11 · Back-office -------------------------------------------------------------------------
    $s = NewSlide $INK2 'backoffice'
    Head $s '[ BACK-OFFICE ]' "L’ÉQUIPE PILOTE TOUT, SANS CODER" $true | Out-Null
    $pic = Pic $s '27-backoffice.jpg' 64 140 480 300 $true
    $lst = Txt $s "Vue à 360° en direct`r32 sections, statistiques par rubrique`rValidation des pros et des badges`rModération des signalements`rCommission et prix réglables`rMédiathèque : historique, couleur ou N&B`rJournal d’audit de chaque action" 572 150 324 300 15 $WHITE
    $pf = $lst.TextFrame.TextRange.ParagraphFormat; $pf.Bullet.Visible = -1; $pf.Bullet.Character = 8226; $pf.Bullet.Font.Color.RGB = (C $LIME); $pf.SpaceAfter = 8
    $lst.TextFrame.Ruler.Levels.Item(1).FirstMargin = 0; $lst.TextFrame.Ruler.Levels.Item(1).LeftMargin = 16
    Anim $s $pic $FADE $AUTO 0.1 0.6; Anim $s $lst $FLY $AUTO 0.35 0.6 4

    # 12 · Modèle économique -------------------------------------------------------------------
    $s = NewSlide $PAPER 'economie'
    Head $s '[ MODÈLE ÉCONOMIQUE ]' 'MITRUN GAGNE QUAND SES PROS GAGNENT' $false | Out-Null
    $eco = @(@('5 %', '', 'de commission, après le démarrage offert'), @('2 500', 'FCFA', 'le Booster : 30 jours de visibilité'), @('1 250', 'FCFA', "le badge Vérifié, contrôlé par l’équipe"), @('2 %', '', 'de parrainage, plafonné à 50 000 FCFA'))
    for ($i = 0; $i -lt 4; $i++) {
        $x = 64 + $i * 212; $y = 140; $first = ($i -eq 0)
        $b = Box $s $x $y 196 210 $(if ($first) { $LIME } else { $WHITE }) $(if ($first) { $null } else { $LINE_L }) 0.1
        $bg = Txt $s $eco[$i][0] ($x + 20) ($y + 18) 160 56 48 $(if ($first) { $INK } else { $OLIVE }) $FONT_H
        $parts = @($b, $bg)
        if ($eco[$i][1]) { $parts += Txt $s $eco[$i][1] ($x + 20) ($y + 78) 160 18 12 $INK $FONT_BS $true }
        $parts += Txt $s $eco[$i][2] ($x + 20) ($y + 104) 160 90 14 $(if ($first) { $INK } else { $MUTED_L })
        Anim $s (Grp $s $parts) $ASCEND $AUTO (0.15 + 0.12 * $i) 0.5
    }
    $nt = Txt $s 'Démarrage offert : 10 ventes ou 7 visites sans commission. Tout se règle depuis le back-office.' 64 378 832 40 14 $MUTED_L
    Anim $s $nt $FADE $AUTO 0.8

    # 13 · Sécurité (6 clics) ------------------------------------------------------------------
    $s = NewSlide $INK 'securite'
    Head $s '[ SÉCURITÉ ]' 'SÉCURISÉ DÈS LA PHASE 0' $true | Out-Null
    $sec = @(@('CSP stricte', "Aucun script injecté ne s’exécute"), @('CSRF', 'Chaque action est signée par un jeton'), @('Verrouillage', '5 échecs : compte bloqué 15 minutes'), @('Fichiers contrôlés', 'La vraie nature de chaque fichier est vérifiée'), @('Paiement unique', 'Un double clic ne débite jamais deux fois'), @("Journal d’audit", "Chaque décision de l’équipe est tracée"))
    for ($i = 0; $i -lt 6; $i++) {
        $x = 64 + ($i % 3) * 282.67; $y = 140 + [math]::Floor($i / 3) * 141
        $b = Box $s $x $y 266.67 125 $INK2 $LINE_D 0.12
        $d = Box $s ($x + 20) ($y + 24) 12 12 $LIME $null 0 9
        $h3 = Txt $s $sec[$i][0].ToUpper() ($x + 42) ($y + 16) 210 28 22 $WHITE $FONT_H
        $tx = Txt $s $sec[$i][1] ($x + 20) ($y + 56) 226 56 14 $MUTED_D
        Anim $s (Grp $s @($b, $d, $h3, $tx)) $ASCEND $CLICK 0 0.5
    }

    # 14 · Qualité ----------------------------------------------------------------------------
    $s = NewSlide $INK2 'qualite'
    $eb = Txt $s '[ QUALITÉ ]' 64 60 400 18 12 $LIME $FONT_BS $true; $eb.TextFrame2.TextRange.Font.Spacing = 2
    $giant = Txt $s '587' 64 96 440 210 190 $LIME $FONT_H
    $cap = Txt $s 'tests automatiques, tous au vert' 64 318 440 30 20 $WHITE
    Anim $s $eb $FADE $AUTO 0; Anim $s $giant $ZOOM $AUTO 0.1 0.8; Anim $s $cap $FADE $AUTO 0.7
    $stats = @(@('3 ×', "l’exigence du cahier des charges (190 tests)"), @('≈ 0,2 s', 'pour générer une page (médiane, sous MySQL)'), @('0', 'erreur au contrôle de Django'))
    for ($i = 0; $i -lt 3; $i++) {
        $y = 120 + $i * 96
        $a = Txt $s $stats[$i][0] 540 $y 356 48 42 $WHITE $FONT_H
        $b = Txt $s $stats[$i][1] 540 ($y + 48) 356 36 14 $MUTED_D
        Anim $s (Grp $s @($a, $b)) $ASCEND $AUTO (0.4 + 0.15 * $i) 0.5
    }

    # 15 · Démonstration (4 clics) -------------------------------------------------------------
    $s = NewSlide $INK 'demo'
    $eb = Txt $s '[ EN DIRECT ]' 64 206 380 18 12 $LIME $FONT_BS $true; $eb.TextFrame2.TextRange.Font.Spacing = 2
    $tt = Txt $s 'DÉMONSTRATION.' 64 228 400 70 56 $WHITE $FONT_H; Dot $tt
    Anim $s (Grp $s @($eb, $tt)) $ASCEND $AUTO 0 0.6
    $demo = @(@('Réserver un terrain', 'awa_ngono'), @('Vérifier le reçu', 'visiteur, sans compte'), @('Voir la réservation arriver et la confirmer', 'five_arena'), @('Piloter et modérer', 'equipe'))
    for ($i = 0; $i -lt 4; $i++) {
        $y = 140 + $i * 76
        $bd = Badge $s 480 $y 32 $LIME ('' + ($i + 1)) $INK 14
        $a = Txt $s $demo[$i][0] 526 ($y + 2) 370 24 17 $WHITE $FONT_BS
        $b = Txt $s $demo[$i][1] 526 ($y + 28) 370 20 13 $LIME
        Anim $s (Grp $s @($bd, $a, $b)) $ASCEND $CLICK 0 0.5
    }

    # 16 · Bilan --------------------------------------------------------------------------------
    $s = NewSlide $PAPER 'bilan'
    Head $s '[ BILAN ]' '7 OBJECTIFS, 7 ATTEINTS' $false | Out-Null
    $goals = @("Centraliser l’écosystème", 'Fiabiliser les transactions', 'Outiller les professionnels', 'Animer une communauté', 'Piloter sans coder', 'Garantir qualité et sécurité', 'Offrir une expérience moderne')
    for ($i = 0; $i -lt 7; $i++) {
        $x = $(if ($i -lt 4) { 64 } else { 496 }); $y = 140 + ($i % 4) * 50
        $ck = Badge $s $x ($y + 10) 24 $OLIVE ([string][char]0x2713) $WHITE 12
        $ck.TextFrame.TextRange.Font.Name = 'Segoe UI Symbol'
        $tx = Txt $s $goals[$i] ($x + 36) ($y + 11) 360 24 16 $INK $FONT_BS
        $ln = Box $s $x ($y + 46) 400 1 $LINE_L $null 0 1
        Anim $s (Grp $s @($ck, $tx, $ln)) $FLY $AUTO (0.15 + 0.08 * $i) 0.45 4
    }
    $ls = Txt $s "Ce que j’en retiens : les fondations décident de tout · les tests sont un filet de sécurité · les détails font la confiance." 64 362 832 50 15 $MUTED_L
    Anim $s $ls $FADE $CLICK 0 0.5

    # 17 · Perspectives -------------------------------------------------------------------------
    $s = NewSlide $INK 'perspectives'
    Head $s '[ PERSPECTIVES ]' 'ET MAINTENANT ?' $true | Out-Null
    $persp = @(@('Court terme', "Mise en ligne sécurisée`rBase MySQL hébergée et sauvegardée`rIntégration continue"), @('Moyen terme', "Vraies API MTN et Orange Money`rNotifications SMS et e-mail`rTemps réel par WebSocket"), @('Long terme', "Application mobile native`rGéolocalisation`rOuverture à la zone CEMAC"))
    for ($i = 0; $i -lt 3; $i++) {
        $x = 64 + $i * 282.67; $y = 140
        $b = Box $s $x $y 266.67 230 $INK2 $LINE_D 0.1
        $tg = Txt $s $persp[$i][0].ToUpper() ($x + 20) ($y + 20) 226 16 12 $LIME $FONT_BS $true
        $ls = Txt $s $persp[$i][1] ($x + 20) ($y + 52) 226 160 15 $WHITE
        $pf = $ls.TextFrame.TextRange.ParagraphFormat; $pf.Bullet.Visible = -1; $pf.Bullet.Character = 8226; $pf.Bullet.Font.Color.RGB = (C $LIME); $pf.SpaceAfter = 10
        $ls.TextFrame.Ruler.Levels.Item(1).FirstMargin = 0; $ls.TextFrame.Ruler.Levels.Item(1).LeftMargin = 16
        Anim $s (Grp $s @($b, $tg, $ls)) $ASCEND $AUTO (0.2 + 0.15 * $i) 0.5
    }

    # 18 · Merci --------------------------------------------------------------------------------
    $s = NewSlide $INK 'merci'
    Pic $s 'merci.jpg' 0 0 960 540 | Out-Null
    $logo = Pic $s 'logo.png' 64 46 32 28
    $word = Txt $s 'MITRUN.' 104 46 200 30 20 $WHITE 'Segoe UI Black'; $word.TextFrame.TextRange.Font.Italic = -1; Dot $word
    $brand = Grp $s @($logo, $word)
    $tt = Txt $s 'MERCI.' 64 190 600 130 116 $WHITE $FONT_H; Dot $tt
    $ld = Txt $s 'Vos questions sont les bienvenues.' 64 330 600 30 20 $WHITE
    $ft = Txt $s 'MITRUN · Creative Sport Ecosystem · GOUDJO Arsène Pavel · LocalHost Academy' 64 470 832 20 12 $MUTED_D
    Anim $s $brand $FADE $AUTO 0; Anim $s $tt $ZOOM $AUTO 0.15 0.7; Anim $s $ld $FADE $AUTO 0.6; Anim $s $ft $FADE $AUTO 0.8

    # --- Enregistrement et aperçus ----------------------------------------------------------------
    $pres.SaveAs($out, 24)
    for ($i = 1; $i -le $pres.Slides.Count; $i++) {
        $pres.Slides.Item($i).Export((Join-Path $preview ('diapo-{0:D2}.png' -f $i)), 'PNG', 1600, 900)
    }
    $count = 0; foreach ($sl in $pres.Slides) { $count += $sl.TimeLine.MainSequence.Count }
    "Diaporama : $out"
    "$($pres.Slides.Count) diapositives · $count animations"
    $pres.Close()
}
finally {
    $ppt.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($ppt)
}
