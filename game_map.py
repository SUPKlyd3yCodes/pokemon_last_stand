# game_map.py -- GameMap(seed): a randomly generated town with a road
# network.
#
# How a map is made (every random number comes from the seed, so the
# same seed always gives the same map):
#   1. Houses: random points, each at least houseMinSepPx from the others.
#   2. Voronoi: every tile gets the index of its closest house.
#   3. Roads: a tile is a road if its right or lower neighbor belongs to
#      a different house. These are the borders between Voronoi cells,
#      which are halfway between two houses, so roads never touch houses.
#   4. Start and end: the two road tiles on the map's edge that are
#      farthest apart.
#   5. Routes: breadth-first search (BFS) over road tiles from start to
#      end. For another route we block the middle tile of the last
#      route and run BFS again, so it must go around (2 or 3 routes).
#   6. Checkpoints: we keep only the tiles where a route turns. These
#      are the checkpoints the enemies walk to (Algorithm 2).
#   7. Road network (TP2 Algorithm 1): junctions are tiles where the
#      routes split or join (plus start and end). The route pieces
#      between two junctions are roads. BFS from the end gives every
#      junction its "hops" (roads to the exit), and a repeat-until-
#      nothing-changes loop gives distToEnd (px to the exit).
#   8. Decorations: a pond, flowers, fences and trees in open grass.
# If a seed does not give a good map, we try seed+1, seed+2, ...

from cmu_graphics import *
from data import mapWidth, canvasHeight
from PIL import Image, ImageDraw   # draws the map once into one image
import random     # last, so cmu_graphics' random() doesn't replace it

tileSize = 25                       # px
gridCols = mapWidth // tileSize     # 40
gridRows = canvasHeight // tileSize # 30
housesMin, housesMax = 8, 12
houseMinSepPx = 175                 # houses are at least 7 tiles apart
houseMarginPx = 75                  # house centers stay inside the edges
housePlaceTries = 300               # random spots tried for houses
houseBoxPx = 75                     # a house blocks a 75 x 75 px square
roadHalfWidth = 22                  # the road is drawn 44 px wide
maxRoutes = 3                       # most different routes per map
maxGenRetries = 40

# decorations: kind -> (how many, half width, half height, blocks placing?)
decorationKinds = {
    'pond':    (1, 42, 28, True),     # 84 x 56 px
    'flowers': (3, 15, 15, False),    # flowers don't block Pokémon
    'fence':   (2, 36, 6, True),      # 72 x 12 px
    'tree':    (4, 12, 12, True),     # radius 12 px
}
decorationTries = 60                  # random spots tried per decoration
decorationGap = 8                     # px kept free around a decoration

# colors as (r, g, b) so both cmu_graphics (rgb(*color)) and PIL can use
# them
grassRGB = (136, 208, 160)
pathRGB = (200, 236, 200)
pathEdgeRGB = (168, 216, 176)
grassColor = rgb(*grassRGB)
pathColor = rgb(*pathRGB)
pathEdgeColor = rgb(*pathEdgeRGB)

# the 8 neighbors of a tile: 4 straight ones first, then the diagonals
neighborSteps = [(1, 0), (-1, 0), (0, 1), (0, -1),
                 (1, 1), (1, -1), (-1, 1), (-1, -1)]

# ===================================================================
# Small geometry helpers
# ===================================================================

def distance(x1, y1, x2, y2):
    """-> straight-line distance between (x1, y1) and (x2, y2)."""
    return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5

def pointSegmentDistance(point, segStart, segEnd):
    """-> the shortest distance from point to the segment segStart-segEnd.
    t is how far along the segment the closest point is (0..1)."""
    dx = segEnd[0] - segStart[0]
    dy = segEnd[1] - segStart[1]
    lengthSquared = dx * dx + dy * dy
    if lengthSquared == 0:
        return distance(point[0], point[1], segStart[0], segStart[1])
    t = ((point[0] - segStart[0]) * dx +
         (point[1] - segStart[1]) * dy) / lengthSquared
    t = max(0, min(1, t))
    return distance(point[0], point[1],
                    segStart[0] + t * dx, segStart[1] + t * dy)

def tileCenter(tile):
    """(col, row) -> the (x, y) px center of that tile."""
    col, row = tile
    return ((col + 0.5) * tileSize, (row + 0.5) * tileSize)

# ===================================================================
# Steps 1 - 6: making the map
# ===================================================================

def placeHouses(rng):
    """Step 1: -> a list of (x, y) house centers in px. A random spot is
    kept only if it is far enough from every house already placed."""
    numHouses = rng.randint(housesMin, housesMax)
    houses = []
    for i in range(housePlaceTries):
        if len(houses) == numHouses:
            break
        x = rng.uniform(houseMarginPx, mapWidth - houseMarginPx)
        y = rng.uniform(houseMarginPx, canvasHeight - houseMarginPx)
        farEnough = True
        for (houseX, houseY) in houses:
            if distance(x, y, houseX, houseY) < houseMinSepPx:
                farEnough = False
        if farEnough:
            houses.append((x, y))
    return houses

def closestHouse(x, y, houses):
    """-> the index of the house closest to (x, y)."""
    best = 0
    for i in range(len(houses)):
        if (distance(x, y, houses[i][0], houses[i][1]) <
            distance(x, y, houses[best][0], houses[best][1])):
            best = i
    return best

def makeLabels(houses):
    """Step 2 (Voronoi): -> label[row][col] = index of the closest house
    to the center of that tile."""
    label = []
    for row in range(gridRows):
        labelRow = []
        for col in range(gridCols):
            x, y = tileCenter((col, row))
            labelRow.append(closestHouse(x, y, houses))
        label.append(labelRow)
    return label

def findRoadTiles(label):
    """Step 3: -> set of (col, row) tiles on a border between two
    Voronoi cells (the right or lower neighbor has another label)."""
    roads = set()
    for row in range(gridRows):
        for col in range(gridCols):
            if col + 1 < gridCols and label[row][col] != label[row][col + 1]:
                roads.add((col, row))
            if row + 1 < gridRows and label[row][col] != label[row + 1][col]:
                roads.add((col, row))
    return roads

def isOnEdge(tile):
    """-> True if the tile is in the outer ring of the map."""
    col, row = tile
    return col == 0 or row == 0 or col == gridCols - 1 or row == gridRows - 1

def pickStartEnd(roads):
    """Step 4: -> (start, end), the two edge road tiles that are
    farthest apart, or None if there are fewer than two."""
    # sorted, so the same seed always picks the same pair
    edgeTiles = sorted([tile for tile in roads if isOnEdge(tile)])
    best = None
    bestDistance = -1
    for i in range(len(edgeTiles)):
        for j in range(i + 1, len(edgeTiles)):
            a, b = edgeTiles[i], edgeTiles[j]
            d = distance(a[0], a[1], b[0], b[1])
            if d > bestDistance:
                best = (a, b)
                bestDistance = d
    return best

def findPath(roads, start, end):
    """Step 5 (BFS): -> list of tiles from start to end using only road
    tiles, or None if there is no way. The list plus index i acts as a
    queue, and cameFrom remembers how we reached each tile."""
    cameFrom = {start: None}
    queue = [start]
    i = 0
    while i < len(queue):
        tile = queue[i]
        i += 1
        if tile == end:
            break
        for (dCol, dRow) in neighborSteps:
            neighbor = (tile[0] + dCol, tile[1] + dRow)
            if neighbor in roads and neighbor not in cameFrom:
                cameFrom[neighbor] = tile
                queue.append(neighbor)
    if end not in cameFrom:
        return None
    # follow cameFrom back from the end, then flip the list
    path = []
    tile = end
    while tile != None:
        path.append(tile)
        tile = cameFrom[tile]
    path.reverse()
    return path

def middleTiles(path):
    """-> set of the middle tile of a path plus its 8 neighbors. Roads
    are one tile thick, so blocking these closes that whole road and
    the next BFS can't just slip around them."""
    col, row = path[len(path) // 2]
    middle = {(col, row)}
    for (dCol, dRow) in neighborSteps:
        middle.add((col + dCol, row + dRow))
    return middle

def findRoutes(roads, start, end):
    """Step 5: -> list of up to maxRoutes different tile paths from
    start to end. After each BFS, the middle of that route is blocked,
    so the next BFS has to take a different road there."""
    routes = []
    openRoads = set(roads)
    for i in range(maxRoutes):
        path = findPath(openRoads, start, end)
        if path == None:
            break                     # no other way around: stop here
        routes.append(path)
        openRoads = openRoads - middleTiles(path)
    return routes

def pathLength(points):
    """-> total px length walking from point to point."""
    total = 0
    for i in range(len(points) - 1):
        total += distance(points[i][0], points[i][1],
                          points[i + 1][0], points[i + 1][1])
    return total

def edgePoint(tile):
    """-> the point on the map's border next to an edge tile (so enemies
    walk in from, and out of, the edge of the screen)."""
    col, row = tile
    x, y = tileCenter(tile)
    if col == 0:
        x = 0
    elif col == gridCols - 1:
        x = mapWidth
    elif row == 0:
        y = 0
    else:
        y = canvasHeight
    return (x, y)

def makeCheckpoints(path):
    """Step 6: -> list of (x, y) checkpoints: the start edge, every tile
    where the path changes direction, and the end edge."""
    checkpoints = [edgePoint(path[0])]
    for i in range(1, len(path) - 1):
        before = (path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1])
        after = (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1])
        if before != after:                  # the path turns here
            checkpoints.append(tileCenter(path[i]))
    checkpoints.append(edgePoint(path[-1]))
    return checkpoints

# ===================================================================
# Step 7: the road network (TP2 Algorithm 1)
# ===================================================================

class Road:
    """One road from junction `start` to junction `end` (one direction;
    every road is stored once each way)."""

    def __init__(self, start, end, checkpoints):
        self.start = start               # junction tile it leaves from
        self.end = end                   # junction tile it arrives at
        self.checkpoints = checkpoints   # (x, y) points, start to end
        self.length = pathLength(checkpoints)

def findJunctions(routes):
    """Steps i-ii: -> set of junction tiles. A tile is a junction if it
    is the start or end, or if the routes using it don't all agree on
    the tile after it (they split) or the tile before it (they join)."""
    nextTiles = dict()      # tile -> set of tiles that come right after
    prevTiles = dict()      # tile -> set of tiles that come right before
    for route in routes:
        for i in range(len(route)):
            tile = route[i]
            if tile not in nextTiles:
                nextTiles[tile] = set()
                prevTiles[tile] = set()
            if i + 1 < len(route):
                nextTiles[tile].add(route[i + 1])
            if i > 0:
                prevTiles[tile].add(route[i - 1])
    start, end = routes[0][0], routes[0][-1]
    junctions = {start, end}
    for tile in nextTiles:
        if len(nextTiles[tile]) > 1 or len(prevTiles[tile]) > 1:
            junctions.add(tile)
    return junctions

def splitIntoPieces(routes, junctions):
    """Step iii: walks each route from the start. The tiles from one
    junction to the next are one piece of road. A piece is skipped only
    if it has exactly the same tiles as one already found (two routes
    sharing it), so two different roads between the same two junctions
    are both kept."""
    pieces = []
    for route in routes:
        piece = [route[0]]
        for tile in route[1:]:
            piece.append(tile)
            if tile in junctions:
                if piece not in pieces:
                    pieces.append(piece)
                piece = [tile]           # the next piece starts here
    return pieces

def countHops(roads, end):
    """Step v (BFS from the END): -> {junction: number of roads to the
    exit}. Same list-plus-index queue as findPath."""
    hops = {end: 0}
    queue = [end]
    i = 0
    while i < len(queue):
        here = queue[i]
        i += 1
        for road in roads[here]:
            if road.end not in hops:
                hops[road.end] = hops[here] + 1
                queue.append(road.end)
    return hops

def findDistToEnd(roads, end):
    """Step vi: -> {junction: px to the exit along the roads}. Starts at
    infinity everywhere except the end, then loops over every road
    a -> b: if going through b is shorter, a gets the new distance.
    Repeats until a whole pass changes nothing."""
    distToEnd = dict()
    for junction in roads:
        distToEnd[junction] = float('inf')
    distToEnd[end] = 0
    changed = True
    while changed:
        changed = False
        for here in roads:
            for road in roads[here]:
                throughEnd = distToEnd[road.end] + road.length
                if throughEnd < distToEnd[here]:
                    distToEnd[here] = throughEnd
                    changed = True
    return distToEnd

# ===================================================================
# Step 8: decorations
# ===================================================================

class Decoration:
    """A pond, flower patch, fence or tree: a box of halfW x halfH
    around (x, y). Everything but flowers blocks placing Pokémon."""

    def __init__(self, kind, x, y, halfW, halfH, blocks):
        self.kind = kind
        self.x = x
        self.y = y
        self.halfW = halfW
        self.halfH = halfH
        self.blocks = blocks

    def overlapsBox(self, x, y, halfW, halfH):
        """-> True if the box of half sizes halfW x halfH around (x, y)
        overlaps this decoration's box."""
        return (abs(x - self.x) < halfW + self.halfW and
                abs(y - self.y) < halfH + self.halfH)

# ===================================================================
# The map
# ===================================================================

class GameMap:
    """A generated town: houses, decorations, up to 3 routes (each a
    list of checkpoints) from the same start to the same end, and the
    road network built from those routes."""

    def __init__(self, seed):
        """Generates the map for seed, or for the first of seed+1,
        seed+2, ... that works."""
        for attempt in range(maxGenRetries):
            if self.generate(seed + attempt):
                return
        raise Exception('Map generation failed')

    def generate(self, seed):
        """Runs steps 1 - 6. -> True if the map is good, else False."""
        self.seed = seed
        rng = random.Random(seed)
        self.houses = placeHouses(rng)
        roads = findRoadTiles(makeLabels(self.houses))
        startEnd = pickStartEnd(roads)
        if startEnd == None:
            return False
        routes = findRoutes(roads, startEnd[0], startEnd[1])
        if len(routes) < 2:              # we want at least 2 routes
            return False
        self.paths = [makeCheckpoints(route) for route in routes]
        if self.isPathNearHouse():
            return False
        self.buildRoadNetwork(routes)
        self.placeDecorations(rng)
        return True

    def buildRoadNetwork(self, routes):
        """Step 7 (TP2 Algorithm 1): makes self.junctions {tile: (x, y)},
        self.roads {tile: list of Roads leaving it}, self.hops and
        self.distToEnd. Junction tiles are the ids."""
        self.startTile, self.endTile = routes[0][0], routes[0][-1]
        self.junctions = dict()
        self.roads = dict()
        for tile in findJunctions(routes):
            # start and end sit on the map's edge, like the routes do
            if tile == self.startTile or tile == self.endTile:
                self.junctions[tile] = edgePoint(tile)
            else:
                self.junctions[tile] = tileCenter(tile)
            self.roads[tile] = []
        # step iv: checkpoints (only the turns), stored both ways.
        # roadPieces keeps each road once, for drawing (drawing the full
        # routes would draw the shared parts 2-3 times every frame).
        self.roadPieces = []
        for piece in splitIntoPieces(routes, self.junctions):
            a, b = piece[0], piece[-1]
            checkpoints = makeCheckpoints(piece)
            # makeCheckpoints puts the ends on the map's edge; a road
            # starts and ends exactly on its junctions instead
            checkpoints[0] = self.junctions[a]
            checkpoints[-1] = self.junctions[b]
            self.roadPieces.append(checkpoints)
            self.roads[a].append(Road(a, b, checkpoints))
            self.roads[b].append(Road(b, a, checkpoints[::-1]))
        self.hops = countHops(self.roads, self.endTile)
        self.distToEnd = findDistToEnd(self.roads, self.endTile)

    def placeDecorations(self, rng):
        """Step 8: each decoration tries up to decorationTries random
        spots and keeps the first one that is not near a road, a house
        or an earlier decoration. If none works, it is skipped."""
        self.decorations = []
        for kind in decorationKinds:
            count, halfW, halfH, blocks = decorationKinds[kind]
            for i in range(count):
                for attempt in range(decorationTries):
                    x = rng.uniform(halfW, mapWidth - halfW)
                    y = rng.uniform(halfH, canvasHeight - halfH)
                    if self.isFreeSpot(x, y, halfW, halfH):
                        self.decorations.append(
                            Decoration(kind, x, y, halfW, halfH, blocks))
                        break

    def isFreeSpot(self, x, y, halfW, halfH):
        """-> True if a decoration of this size fits at (x, y): not near
        a road (road half-width + its size + gap), a house or another
        decoration."""
        size = max(halfW, halfH)
        if self.isNearPath(x, y, roadHalfWidth + size + decorationGap):
            return False
        gapW = halfW + decorationGap
        gapH = halfH + decorationGap
        for (houseX, houseY) in self.houses:
            if (abs(x - houseX) < gapW + houseBoxPx / 2 and
                abs(y - houseY) < gapH + houseBoxPx / 2):
                return False
        for decoration in self.decorations:
            if decoration.overlapsBox(x, y, gapW, gapH):
                return False
        return True

    def isPathNearHouse(self):
        """-> True if the drawn road would overlap a house."""
        for house in self.houses:
            if self.isNearPath(house[0], house[1],
                               roadHalfWidth + houseBoxPx / 2):
                return True
        return False

    def isNearPath(self, x, y, margin):
        """-> True if (x, y) is closer than margin to the center line of
        any route."""
        for checkpoints in self.paths:
            for i in range(len(checkpoints) - 1):
                if pointSegmentDistance((x, y), checkpoints[i],
                                        checkpoints[i + 1]) < margin:
                    return True
        return False

    def isPlaceable(self, x, y, radius):
        """-> False if a circle at (x, y) leaves the map, touches the
        road, overlaps a house or a pond / fence / tree; else True."""
        if (x - radius < 0 or x + radius > mapWidth or
            y - radius < 0 or y + radius > canvasHeight):
            return False
        if self.isNearPath(x, y, roadHalfWidth + radius):
            return False
        for (houseX, houseY) in self.houses:
            # circle vs. square: are they closer than radius + half box?
            if (abs(x - houseX) < radius + houseBoxPx / 2 and
                abs(y - houseY) < radius + houseBoxPx / 2):
                return False
        for decoration in self.decorations:
            # same circle vs. box test as the houses; flowers don't block
            if decoration.blocks and decoration.overlapsBox(x, y, radius,
                                                            radius):
                return False
        return True

# ===================================================================
# Drawing the map
# ===================================================================

def drawRoad(points, color, halfWidth):
    """A thick line through the points, with round corners."""
    for i in range(len(points)):
        drawCircle(points[i][0], points[i][1], halfWidth, fill=color)
        if i > 0:
            drawLine(points[i - 1][0], points[i - 1][1], points[i][0],
                     points[i][1], fill=color, lineWidth=2 * halfWidth)

# --- The map image (PIL) ---------------------------------------------
# Everything on the map that never moves (grass, decorations, roads,
# junction circles, houses) is drawn ONCE per map into one image with
# PIL (makeMapImage). Each frame then draws that one image instead of
# ~290 shapes, which was most of the drawing work.

mapImageScale = 2    # drawn 2x bigger, then shrunk: smooth edges, like
                     # cmu_graphics' shapes
pondShineRGB = (140, 189, 231)   # white at 30% over the pond's blue

def scaled(*values):
    """-> the values times mapImageScale, as a list (PIL coordinates)."""
    return [v * mapImageScale for v in values]

def penOval(pen, cx, cy, halfW, halfH, fill, border=None, borderWidth=0):
    """An oval centered at (cx, cy). Like cmu_graphics, the border is
    centered on the edge: a bigger oval in the border color first, then
    the fill on top, shrunk by half the border width."""
    b = borderWidth / 2
    if border != None:
        pen.ellipse(scaled(cx - halfW - b, cy - halfH - b,
                           cx + halfW + b, cy + halfH + b), fill=border)
    pen.ellipse(scaled(cx - halfW + b, cy - halfH + b,
                       cx + halfW - b, cy + halfH - b), fill=fill)

def penRect(pen, left, top, width, height, fill, border=None,
            borderWidth=0):
    """A rectangle from its top-left corner, border centered on the
    edge (same idea as penOval)."""
    b = borderWidth / 2
    if border != None:
        pen.rectangle(scaled(left - b, top - b, left + width + b,
                             top + height + b), fill=border)
    pen.rectangle(scaled(left + b, top + b, left + width - b,
                         top + height - b), fill=fill)

def penRoad(pen, points, color, halfWidth):
    """Same as drawRoad: a thick line through the points, with a circle
    at every point so the corners are round."""
    for i in range(len(points)):
        x, y = points[i]
        penOval(pen, x, y, halfWidth, halfWidth, color)
        if i > 0:
            pen.line(scaled(points[i - 1][0], points[i - 1][1], x, y),
                     fill=color, width=int(2 * halfWidth * mapImageScale))

def penHouse(pen, x, y):
    """A small house centered at (x, y): roof, walls, windows, door."""
    pen.polygon(scaled(x - 26, y - 28, x + 26, y - 28, x + 35, y - 6,
                       x - 35, y - 6),
                fill=(232, 104, 72), outline=(144, 48, 40),
                width=2 * mapImageScale)
    penRect(pen, x - 30, y - 6, 60, 34, (200, 208, 224),
            border=(72, 80, 104), borderWidth=2)
    for dx in [-24, -14, 6, 16]:
        penRect(pen, x + dx, y + 2, 8, 8, (88, 136, 216))
    penRect(pen, x - 4, y + 12, 8, 16, (216, 104, 64))

def penDecoration(pen, decoration):
    """A pond, flower patch, fence or tree at the decoration's spot."""
    x, y = decoration.x, decoration.y
    w, h = decoration.halfW, decoration.halfH
    if decoration.kind == 'pond':
        penOval(pen, x, y, w, h, (90, 160, 220), border=(60, 120, 180),
                borderWidth=3)
        penOval(pen, x - 10, y - 6, w / 2, h / 4, pondShineRGB)
    elif decoration.kind == 'flowers':
        # 3 small flowers: a colored circle with a yellow middle
        for (dx, dy, color) in [(-7, -5, 'hotPink'), (6, -6, 'white'),
                                (0, 6, 'orchid')]:
            penOval(pen, x + dx, y + dy, 5, 5, color)
            penOval(pen, x + dx, y + dy, 2, 2, 'gold')
    elif decoration.kind == 'fence':
        # two rails and four posts
        penRect(pen, x - w, y - 3, 2 * w, 3, (150, 100, 60))
        penRect(pen, x - w, y + 2, 2 * w, 3, (150, 100, 60))
        for i in range(4):
            postX = x - w + i * (2 * w - 6) / 3
            penRect(pen, postX, y - h, 6, 2 * h, (120, 75, 40))
    else:   # tree: a trunk and a round top
        penRect(pen, x - 3, y, 6, 10, (120, 75, 40))
        penOval(pen, x, y - 2, w, w, (40, 140, 70), border=(25, 100, 50),
                borderWidth=2)

def makeMapImage(gameMap):
    """-> one CMUImage of everything on the map that never moves, in
    the same order the shapes used to be drawn: grass, decorations, the
    roads (all dark edges first, so where roads meet they look joined),
    the white junction circles, and the houses. Made once per map."""
    image = Image.new('RGB', (mapWidth * mapImageScale,
                              canvasHeight * mapImageScale), grassRGB)
    pen = ImageDraw.Draw(image)
    for decoration in gameMap.decorations:
        penDecoration(pen, decoration)
    for checkpoints in gameMap.roadPieces:
        penRoad(pen, checkpoints, pathEdgeRGB, roadHalfWidth + 2)
    for checkpoints in gameMap.roadPieces:
        penRoad(pen, checkpoints, pathRGB, roadHalfWidth)
    for tile in gameMap.junctions:   # start/end get markers instead
        if tile != gameMap.startTile and tile != gameMap.endTile:
            x, y = gameMap.junctions[tile]
            penOval(pen, x, y, 7, 7, 'white', border=pathEdgeRGB,
                    borderWidth=2)
    for (x, y) in gameMap.houses:
        penHouse(pen, x, y)
    # shrink back to the map's size; LANCZOS blends the extra pixels,
    # which smooths the edges
    image = image.resize((mapWidth, canvasHeight), Image.LANCZOS)
    return CMUImage(image)

def markerPosition(point):
    """A point on the border -> the same point pulled 16 px inside."""
    return (min(max(point[0], 16), mapWidth - 16),
            min(max(point[1], 16), canvasHeight - 16))

def drawMap(gameMap, mapImage):
    """The map image (made once by makeMapImage), then the start/end
    markers on top (kept as shapes so their text stays sharp)."""
    drawImage(mapImage, 0, 0)
    start = gameMap.paths[0][0]           # every route shares start/end
    end = gameMap.paths[0][-1]
    for (point, text, color) in [(start, 'START', 'green'),
                                 (end, 'END', 'red')]:
        x, y = markerPosition(point)
        drawCircle(x, y, 14, fill=color, border='white', borderWidth=3)
        drawLabel(text, x, y + 26 if y < canvasHeight / 2 else y - 26,
                  fill='white', bold=True, size=13, border='black',
                  borderWidth=0.5)
