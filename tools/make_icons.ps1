# Draws every BAD Tools button icon (96x96 PNG, light and dark ribbon themes), in one style.
# Run from the BADTools.extension folder:  powershell -ExecutionPolicy Bypass -File tools\make_icons.ps1
#
# Style: isometric (axo) blocks with a thick outline, green roofs with a visible depth edge, and a blue
# accent badge cut out of the corner. Kept simple so each still reads at the ribbon's 32px and 16px sizes.
#   Transmittal:       a stepped building (tower on podium) with a send arrow
#   Shared Parameters: a flat tablet with three ticked lines (a list of parameters)
#   Add to Families:   a family box with a + badge
#   Export:            two stacked drawing sheets with an out arrow
#   About:             a cube with a bold B on its face (the BAD Tools mark)
#
# Model units: x runs down-right, y runs down-left, z runs up.
Add-Type -AssemblyName System.Drawing

$S = 10                     # pixels per model unit
$script:OX = 31; $script:OY = 56   # screen position of model point (0,0,0); set per icon
$COS30 = 0.8660254; $SIN30 = 0.5
$ROOF = 0.4                 # depth of the green roof build-up, in model units

function C($hex) { [System.Drawing.ColorTranslator]::FromHtml($hex) }
function Brush($hex) { New-Object System.Drawing.SolidBrush (C $hex) }
function Iso($x, $y, $z) {
    New-Object System.Drawing.PointF ([single]($script:OX + ($x - $y) * $COS30 * $S)), ([single]($script:OY + ($x + $y) * $SIN30 * $S - $z * $S))
}
function Face($g, $pen, $fill, $corners) {
    $pts = [System.Drawing.PointF[]]($corners | ForEach-Object { Iso $_[0] $_[1] $_[2] })
    $g.FillPolygon((Brush $fill), $pts)
    if ($pen) { $g.DrawPolygon($pen, $pts) }
}

# One box: two visible walls, a window band per level, and a green roof edge along the top.
function Box($g, $pen, $t, $x0, $x1, $y0, $y1, $z0, $z1, $levels) {
    Face $g $null $t.left  @(@($x0, $y1, $z0), @($x1, $y1, $z0), @($x1, $y1, $z1), @($x0, $y1, $z1))
    Face $g $null $t.right @(@($x1, $y0, $z0), @($x1, $y1, $z0), @($x1, $y1, $z1), @($x1, $y0, $z1))
    foreach ($z in $levels) {
        $a = $z; $b = $z + 0.55
        Face $g $null $t.window @(@(($x0 + 0.35), $y1, $a), @(($x1 - 0.35), $y1, $a), @(($x1 - 0.35), $y1, $b), @(($x0 + 0.35), $y1, $b))
        Face $g $null $t.windowDark @(@($x1, ($y0 + 0.35), $a), @($x1, ($y1 - 0.35), $a), @($x1, ($y1 - 0.35), $b), @($x1, ($y0 + 0.35), $b))
    }
    $top = $z1 - $ROOF
    Face $g $null $t.greenEdge @(@($x0, $y1, $top), @($x1, $y1, $top), @($x1, $y1, $z1), @($x0, $y1, $z1))
    Face $g $null $t.greenDark @(@($x1, $y0, $top), @($x1, $y1, $top), @($x1, $y1, $z1), @($x1, $y0, $z1))
    # Outline the whole box last, so edges stay crisp over the fills
    Face $g $pen ([System.Drawing.Color]::Transparent.Name) @(@($x0, $y1, $z0), @($x1, $y1, $z0), @($x1, $y1, $z1), @($x0, $y1, $z1))
    Face $g $pen ([System.Drawing.Color]::Transparent.Name) @(@($x1, $y0, $z0), @($x1, $y1, $z0), @($x1, $y1, $z1), @($x1, $y0, $z1))
}

function New-HandoverIcon($path, $t) {
    $bmp = New-Object System.Drawing.Bitmap 96, 96
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::Transparent)
    $pen = New-Object System.Drawing.Pen (C $t.outline), 3
    $pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round

    # Podium, then its green roof (the part not under the tower)
    Box $g $pen $t 0 4 0 3 0 2 @(0.55)
    Face $g $pen $t.green @(@(2, 0, 2), @(4, 0, 2), @(4, 3, 2), @(2, 3, 2))

    # Tower on top, with a fully green roof
    Box $g $pen $t 0 2 0 3 2 5 @(2.5, 3.45)
    Face $g $pen $t.green @(@(0, 0, 5), @(2, 0, 5), @(2, 3, 5), @(0, 3, 5))

    # Send arrow (no circle). First cut a transparent gap around it, so it reads
    # as a badge on any ribbon colour, then draw it.
    $shaft = @((New-Object System.Drawing.PointF 62, 80), (New-Object System.Drawing.PointF 89, 80))
    $head = [System.Drawing.PointF[]]@((New-Object System.Drawing.PointF 79, 69), (New-Object System.Drawing.PointF 90, 80), (New-Object System.Drawing.PointF 79, 91))
    $g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
    $gap = New-Object System.Drawing.Pen ([System.Drawing.Color]::Transparent), 17
    $gap.StartCap = $gap.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $gap.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $g.DrawLine($gap, $shaft[0], $shaft[1]); $g.DrawLines($gap, $head)
    $g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
    $arrow = New-Object System.Drawing.Pen (C $t.arrow), 7
    $arrow.StartCap = $arrow.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $arrow.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $g.DrawLine($arrow, $shaft[0], $shaft[1]); $g.DrawLines($arrow, $head)

    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
}

# --- shared by the other icons -------------------------------------------------------------

function New-Canvas {
    $bmp = New-Object System.Drawing.Bitmap 96, 96
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.Clear([System.Drawing.Color]::Transparent)
    return @($bmp, $g)
}
function New-Pen($hex, $width) {
    $p = New-Object System.Drawing.Pen (C $hex), $width
    $p.StartCap = $p.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $p.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    return $p
}
# Plain box: two walls, a green roof edge, a green top, thick outline (Box above, without window bands).
function Block($g, $pen, $t, $x0, $x1, $y0, $y1, $z0, $z1) {
    Box $g $pen $t $x0 $x1 $y0 $y1 $z0 $z1 @()
    Face $g $pen $t.green @(@($x0, $y0, $z1), @($x1, $y0, $z1), @($x1, $y1, $z1), @($x0, $y1, $z1))
}
# Blue badge in the bottom-right corner, cut out of whatever is behind it (like Transmittal's arrow).
function Badge($g, $t, $strokes) {
    $g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
    $gap = New-Pen ([System.Drawing.Color]::Transparent.Name) 17
    $gap.Color = [System.Drawing.Color]::Transparent
    foreach ($s in $strokes) { $g.DrawLines($gap, [System.Drawing.PointF[]]$s) }
    $g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
    $pen = New-Pen $t.arrow 7
    foreach ($s in $strokes) { $g.DrawLines($pen, [System.Drawing.PointF[]]$s) }
}
function P($x, $y) { New-Object System.Drawing.PointF $x, $y }

# Shared Parameters: a flat tablet with three ticked lines.
function New-ParamsIcon($path, $t) {
    $bmp, $g = New-Canvas
    $script:OX = 40; $script:OY = 30
    $pen = New-Pen $t.outline 3
    $top = 1.6
    Box $g $pen $t 0 6 0 4 0 $top @()
    Face $g $pen $t.left @(@(0, 0, $top), @(6, 0, $top), @(6, 4, $top), @(0, 4, $top))
    # Three rows: a solid green checkbox and a bold line, like Param's ticked list.
    $line = New-Pen $t.outline 5
    foreach ($y in 0.9, 2.0, 3.1) {
        Face $g $null $t.greenDark @(@(0.6, ($y - 0.4), $top), @(1.4, ($y - 0.4), $top), @(1.4, ($y + 0.4), $top), @(0.6, ($y + 0.4), $top))
        $g.DrawLine($line, (Iso 2.1 $y $top), (Iso 5.3 $y $top))
    }
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
}

# Add to Families: a family box with a + badge.
function New-FamiliesIcon($path, $t) {
    $bmp, $g = New-Canvas
    $script:OX = 42; $script:OY = 50
    $pen = New-Pen $t.outline 3
    Box $g $pen $t 0 3.2 0 3.2 0 3.4 @(1.3)
    Face $g $pen $t.green @(@(0, 0, 3.4), @(3.2, 0, 3.4), @(3.2, 3.2, 3.4), @(0, 3.2, 3.4))
    Badge $g $t @(@((P 78 66), (P 78 90)), @((P 66 78), (P 90 78)))
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
}

# About: the BAD Tools mark, a cube with a bold B set on its left face.
function New-MarkIcon($path, $t) {
    $bmp, $g = New-Canvas
    $script:OX = 44; $script:OY = 54
    $pen = New-Pen $t.outline 3
    Block $g $pen $t 0 4 0 3 0 4.6
    # Draw the B in the plane of the left face (y = 3): along x = down-right, down = straight down.
    $origin = Iso 0 3 (4.6 - $ROOF)
    $g.Transform = New-Object System.Drawing.Drawing2D.Matrix ([single]$COS30), ([single]$SIN30), 0, 1, $origin.X, $origin.Y
    $font = New-Object System.Drawing.Font "Segoe UI", 46, ([System.Drawing.FontStyle]::Bold), ([System.Drawing.GraphicsUnit]::Pixel)
    $fmt = New-Object System.Drawing.StringFormat
    $fmt.Alignment = $fmt.LineAlignment = [System.Drawing.StringAlignment]::Center
    $face = New-Object System.Drawing.RectangleF 0, 2, (4 * $S), ((4.6 - $ROOF) * $S)
    # Outline colour, not blue: blue on the dark theme's grey face was too faint.
    $g.DrawString("B", $font, (Brush $t.outline), $face, $fmt)
    $g.ResetTransform()
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
}

# U-Value: a wall cut open to show its build-up, outer leaf, green insulation, inner leaf.
function New-FabricIcon($path, $t) {
    $bmp, $g = New-Canvas
    $script:OX = 36; $script:OY = 56
    $pen = New-Pen $t.outline 3
    $h = 4.4
    foreach ($leaf in @(@(0, 1.4, $t.window), @(1.4, 2.6, $t.green), @(2.6, 4.0, $t.left))) {
        Box $g $pen $t $leaf[0] $leaf[1] 0 3.4 0 $h @()
        Face $g $pen $leaf[2] @(@($leaf[0], 0, $h), @($leaf[1], 0, $h), @($leaf[1], 3.4, $h), @($leaf[0], 3.4, $h))
    }
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
}

function New-ExportIcon($path, $t) {
    $bmp, $g = New-Canvas
    $script:OX = 40; $script:OY = 34
    $pen = New-Pen $t.outline 3
    # Two drawing sheets: the lower one peeks out, the top one has a plan (green room, two walls).
    foreach ($z in 0, 0.9) {
        $top = $z + 0.5
        Box $g $pen $t 0 6 0 4.4 $z $top @()
        Face $g $pen $t.left @(@(0, 0, $top), @(6, 0, $top), @(6, 4.4, $top), @(0, 4.4, $top))
    }
    $top = 1.4
    Face $g $null $t.greenDark @(@(0.8, 0.8, $top), @(2.8, 0.8, $top), @(2.8, 2.6, $top), @(0.8, 2.6, $top))
    $line = New-Pen $t.outline 4
    $g.DrawLine($line, (Iso 3.4 0.8 $top), (Iso 5.2 0.8 $top))
    $g.DrawLine($line, (Iso 3.4 2.0 $top), (Iso 5.2 2.0 $top))
    Badge $g $t @(@((P 62 60), (P 82 80)), @((P 70 81), (P 82 80), (P 81 68)))
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
}

# Colours match the dialogs' accent and success greens (lib/bonneytools/theme.py).
$light = @{ outline = "#24323F"; left = "#F3F6F8"; right = "#C5D1DB"; window = "#6E8AA3"; windowDark = "#58748C"
            green = "#4CAF50"; greenEdge = "#3E9443"; greenDark = "#2E7D32"; arrow = "#1F5F99" }
$dark  = @{ outline = "#E3EAF0"; left = "#6A7884"; right = "#505D69"; window = "#C3D2DE"; windowDark = "#A9BBCA"
            green = "#66BB6A"; greenEdge = "#4FA854"; greenDark = "#3D8B41"; arrow = "#4C9BE0" }

$tab = Join-Path (Split-Path -Parent $PSScriptRoot) "BAD Tools.tab"
$icons = @(
    @("Handover.panel\Transmittal.pushbutton", { param($p, $t) $script:OX = 31; $script:OY = 56; New-HandoverIcon $p $t }),
    @("Handover.panel\Export.pushbutton", { param($p, $t) New-ExportIcon $p $t }),
    @("Parameters.panel\SharedParameters.pushbutton", { param($p, $t) New-ParamsIcon $p $t }),
    @("Parameters.panel\AddToFamilies.pushbutton", { param($p, $t) New-FamiliesIcon $p $t }),
    @("Fabric.panel\UValue.pushbutton", { param($p, $t) New-FabricIcon $p $t }),
    @("About.panel\About.pushbutton", { param($p, $t) New-MarkIcon $p $t })
)
foreach ($i in $icons) {
    $dir = Join-Path $tab $i[0]
    & $i[1] (Join-Path $dir "icon.png") $light
    & $i[1] (Join-Path $dir "icon.dark.png") $dark
    "Icons written to $($i[0])"
}
