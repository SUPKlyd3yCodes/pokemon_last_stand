# effects_draw.py -- how projectiles and hit bursts look (TP2).
#
# Every move type has its own projectile shape (about 20 px), drawn in
# the type's color and pointing the way it flies. One-piece shapes
# (stars, polygons, ovals, squares) just use rotateAngle. Shapes made
# of several pieces use at(): a point `forward` px along the flight
# direction and `side` px to its right, so all the pieces turn together
# (rotateAngle would turn each piece around its own center instead).
# All sizes below are for a 14 px shape; they are multiplied by
# projectileScale (1.5) so the shapes are drawn about 20 px.
# Nothing in this file changes app; it only draws.

from cmu_graphics import *
from data import typeColors, projectileScale
import math

S = projectileScale     # short name, used in every size below
edge = 2                # white outline width

def at(projectile, forward, side):
    """-> the point `forward` px ahead of the projectile (along its
    flight) and `side` px to its right, both times the scale S.
    (ux, uy) points forward, so (-uy, ux) points to the right on screen
    (y goes down)."""
    ux, uy = projectile.ux, projectile.uy
    forward, side = forward * S, side * S
    return (projectile.x + ux * forward - uy * side,
            projectile.y + uy * forward + ux * side)

def drawPolygonAt(projectile, points, color):
    """A polygon whose points are given as (forward, side) pairs."""
    coords = []
    for (forward, side) in points:
        coords.extend(at(projectile, forward, side))
    drawPolygon(*coords, fill=color, border='white', borderWidth=edge)

def drawLineAt(projectile, start, end, color, width=3):
    """A line between two (forward, side) points."""
    x1, y1 = at(projectile, start[0], start[1])
    x2, y2 = at(projectile, end[0], end[1])
    drawLine(x1, y1, x2, y2, fill=color, lineWidth=width * S)

def drawPolylineAt(projectile, points, color):
    """Lines joining (forward, side) points one after another."""
    for i in range(len(points) - 1):
        drawLineAt(projectile, points[i], points[i + 1], color)

def drawCircleAt(projectile, forward, side, radius, color):
    """A small circle at a (forward, side) point."""
    x, y = at(projectile, forward, side)
    drawCircle(x, y, radius * S, fill=color, border='white',
               borderWidth=edge)

# ===================================================================
# One function per type (shapes from the TP2 table)
# ===================================================================

def drawNormal(p, color):
    """5-point star."""
    drawStar(p.x, p.y, 8 * S, 5, fill=color, border='white',
             borderWidth=edge, rotateAngle=p.angle)

def drawFire(p, color):
    """Flame: a diamond pointing forward with a round tail behind."""
    drawCircleAt(p, -4, 0, 5, color)
    drawPolygonAt(p, [(9, 0), (2, 5), (-4, 0), (2, -5)], color)

def drawWater(p, color):
    """Drop: a circle with a point at the front."""
    drawPolygonAt(p, [(9, 0), (-2, 5), (-2, -5)], color)
    drawCircleAt(p, -3, 0, 5, color)

def drawGrass(p, color):
    """Leaf: a thin oval along the flight with a vein down the middle."""
    drawOval(p.x, p.y, 7 * S, 16 * S, fill=color, border='white',
             borderWidth=edge, rotateAngle=p.angle)
    drawLineAt(p, (-8, 0), (8, 0), 'darkGreen', 1)

def drawElectric(p, color):
    """Zigzag: 3 lines."""
    drawPolylineAt(p, [(-8, -3), (-3, 3), (3, -3), (8, 3)], color)

def drawIce(p, color):
    """Diamond (a 4-sided regular polygon standing on a corner)."""
    drawRegularPolygon(p.x, p.y, 8 * S, 4, fill=color, border='white',
                       borderWidth=edge, rotateAngle=p.angle)

def drawFighting(p, color):
    """Square "fist"."""
    drawRect(p.x, p.y, 12 * S, 12 * S, fill=color, border='white',
             borderWidth=edge, align='center', rotateAngle=p.angle)

def drawPoison(p, color):
    """3 small bubbles."""
    for (forward, side) in [(4, 0), (-2, -4), (-3, 4)]:
        drawCircleAt(p, forward, side, 3.5, color)

def drawGround(p, color):
    """Lumpy 6-sided clod: 6 corners at uneven distances."""
    radii = [8, 6, 8, 7, 6, 8]
    points = []
    for i in range(6):
        corner = math.radians(60 * i)
        points.append((radii[i] * math.cos(corner),
                       radii[i] * math.sin(corner)))
    drawPolygonAt(p, points, color)

def drawFlying(p, color):
    """Two short feather lines along the flight."""
    drawLineAt(p, (-6, -3), (6, -1), color)
    drawLineAt(p, (-6, 3), (6, 1), color)

def drawPsychic(p, color):
    """Ring (circle outline)."""
    drawCircle(p.x, p.y, 7 * S, fill=None, border=color,
               borderWidth=3 * S)

def drawBug(p, color):
    """Small oval body with 2 wing lines."""
    drawLineAt(p, (0, 0), (-4, -8), color, 2)
    drawLineAt(p, (0, 0), (-4, 8), color, 2)
    drawOval(p.x, p.y, 6 * S, 10 * S, fill=color, border='white',
             borderWidth=edge, rotateAngle=p.angle)

def drawRock(p, color):
    """Hexagon."""
    drawRegularPolygon(p.x, p.y, 8 * S, 6, fill=color, border='white',
                       borderWidth=edge, rotateAngle=p.angle)

def drawGhost(p, color):
    """Circle with a wavy tail behind it."""
    drawPolylineAt(p, [(-2, 0), (-6, 3), (-10, -3), (-13, 2)], color)
    drawCircleAt(p, 3, 0, 6, color)

def drawDragon(p, color):
    """Arrowhead."""
    drawPolygonAt(p, [(9, 0), (-6, -7), (-2, 0), (-6, 7)], color)

def drawDark(p, color):
    """Crescent bulging forward: an outer half circle (radius 8) and a
    flatter inner curve (4 px deep) back to the other tip."""
    points = []
    for degrees in range(-90, 91, 30):          # outer edge, tip to tip
        t = math.radians(degrees)
        points.append((8 * math.cos(t), 8 * math.sin(t)))
    for degrees in range(60, -61, -30):         # inner edge, back again
        t = math.radians(degrees)
        points.append((4 * math.cos(t), 8 * math.sin(t)))
    drawPolygonAt(p, points, color)

def drawSteel(p, color):
    """8-point star."""
    drawStar(p.x, p.y, 8 * S, 8, fill=color, border='white', borderWidth=edge,
             rotateAngle=p.angle)

def drawFairy(p, color):
    """4-point sparkle (a thin 4-point star)."""
    drawStar(p.x, p.y, 9 * S, 4, roundness=30, fill=color, border='white',
             borderWidth=edge, rotateAngle=p.angle)

shapeDrawers = {
    'normal': drawNormal, 'fire': drawFire, 'water': drawWater,
    'grass': drawGrass, 'electric': drawElectric, 'ice': drawIce,
    'fighting': drawFighting, 'poison': drawPoison, 'ground': drawGround,
    'flying': drawFlying, 'psychic': drawPsychic, 'bug': drawBug,
    'rock': drawRock, 'ghost': drawGhost, 'dragon': drawDragon,
    'dark': drawDark, 'steel': drawSteel, 'fairy': drawFairy,
}

def drawProjectile(projectile):
    """Draws a projectile as its move type's shape."""
    color = typeColors[projectile.moveType]
    shapeDrawers[projectile.moveType](projectile, color)

# ===================================================================
# Hit burst
# ===================================================================

def drawImpact(impact):
    """A filled flash in the middle, a thick ring in the move's color
    that grows and fades, and 8 spark lines around it."""
    color = typeColors[impact.moveType]
    radius = impact.radius()
    opacity = impact.opacity()
    drawCircle(impact.x, impact.y, radius / 2, fill=color,
               opacity=opacity * 0.6)                 # flash
    drawCircle(impact.x, impact.y, radius, fill=None, border=color,
               borderWidth=5, opacity=opacity)        # ring
    for i in range(8):                                # sparks
        sparkAngle = math.radians(45 * i)
        dx, dy = math.cos(sparkAngle), math.sin(sparkAngle)
        drawLine(impact.x + dx * (radius + 3), impact.y + dy * (radius + 3),
                 impact.x + dx * (radius + 14), impact.y + dy * (radius + 14),
                 fill=color, lineWidth=3, opacity=opacity)
