"""Ортогональная трассировка связей UML-диаграмм с обходом препятствий.

Модуль используется при сборке статических диаграмм ЛР №6: связи должны быть
строго горизонтальными/вертикальными, не пересекать фигуры классов, примечаний и
подписи пакетов, а также по возможности не иметь лишних изломов.

Алгоритм: A* по разреженной сетке, координаты которой образованы краями
препятствий (с отступом) и точками подключения. Стоимость пути = длина + штраф за
излом, поэтому из нескольких допустимых маршрутов выбирается самый «спокойный».
"""

from __future__ import annotations

import heapq
import math

Point = tuple[float, float]
Rect = tuple[float, float, float, float]  # x, y, w, h

ROUND = 3          # округление координат сетки (доли дюйма)
BEND_COST = 0.55   # «цена» излома в дюймах эквивалентной длины
CROSS_COST = 2.5   # «цена» пересечения уже проложенной связи (пересечений избегаем)
OVERLAP_COST = 3.0 # «цена» наложения на уже проложенную связь
SHORT_COST = 1.4   # штраф за микро-излом (участок короче MIN_SEG)
MIN_SEG = 0.16


def _inflate(rect: Rect, pad: float) -> Rect:
    x, y, w, h = rect
    return (x - pad, y - pad, w + 2 * pad, h + 2 * pad)


def _inside(point: Point, rect: Rect, eps: float = 1e-6) -> bool:
    x, y = point
    rx, ry, rw, rh = rect
    return rx + eps < x < rx + rw - eps and ry + eps < y < ry + rh - eps


def _segment_hits(p: Point, q: Point, rect: Rect) -> bool:
    """Пересекает ли горизонтальный/вертикальный отрезок внутренность прямоугольника."""
    eps = 1e-6
    rx, ry, rw, rh = rect
    x1, x2 = sorted((p[0], q[0]))
    y1, y2 = sorted((p[1], q[1]))
    if x1 == x2:  # вертикаль
        return rx + eps < x1 < rx + rw - eps and y1 < ry + rh - eps and y2 > ry + eps
    return ry + eps < y1 < ry + rh - eps and x1 < rx + rw - eps and x2 > rx + eps


def _simplify(points: list[Point]) -> list[Point]:
    """Убирает повторы, микро-изломы и сливает коллинеарные отрезки."""
    result: list[Point] = []
    for point in points:
        if result and abs(result[-1][0] - point[0]) < 1e-4 and abs(result[-1][1] - point[1]) < 1e-4:
            continue
        result.append(point)
    changed = True
    while changed and len(result) > 2:
        changed = False
        for i in range(1, len(result) - 1):
            a, b, c = result[i - 1], result[i], result[i + 1]
            if (abs(a[0] - b[0]) < 1e-4 and abs(b[0] - c[0]) < 1e-4) or \
               (abs(a[1] - b[1]) < 1e-4 and abs(b[1] - c[1]) < 1e-4):
                result.pop(i)
                changed = True
                break

    return result


def _candidates(values: list[float], minimum: float, maximum: float) -> list[float]:
    good = {round(v, ROUND) for v in values if minimum <= v <= maximum}
    return sorted(good)


LAST_REASON = ""


def route(
    start: Point,
    start_dir: str,
    end: Point,
    end_dir: str,
    obstacles: list[Rect],
    *,
    pad: float = 0.07,
    bounds: tuple[float, float, float, float] = (0.06, 0.06, 16.4, 11.6),
    stub: float = 0.16,
    x_lanes: tuple[float, ...] = (),
    y_lanes: tuple[float, ...] = (),
    existing: list[list[Point]] | None = None,
    cross_cost: float = 0.0,
    x_bands: tuple[tuple[float, float, float], ...] = (),
    y_bands: tuple[tuple[float, float, float], ...] = (),
) -> list[Point]:
    """Строит ортогональный маршрут start → end.

    start_dir / end_dir — сторона выхода: 'left' | 'right' | 'top' | 'bottom'.
    Возвращает точки ломаной: первая — на грани исходной фигуры, последняя — на грани
    целевой. Все участки строго горизонтальны или вертикальны.
    """
    global LAST_REASON
    for attempt in (stub, 0.14, 0.10, 0.06):
        result = _route_once(start, start_dir, end, end_dir, obstacles, pad=pad, bounds=bounds,
                             stub=attempt, x_lanes=x_lanes, y_lanes=y_lanes,
                             existing=existing, cross_cost=cross_cost,
                             x_bands=x_bands, y_bands=y_bands)
        if result is not None:
            LAST_REASON = ""
            return result
    return _fallback(start, start_dir, end, end_dir)


def _route_once(
    start: Point,
    start_dir: str,
    end: Point,
    end_dir: str,
    obstacles: list[Rect],
    *,
    pad: float,
    bounds: tuple[float, float, float, float],
    stub: float,
    x_lanes: tuple[float, ...],
    y_lanes: tuple[float, ...],
    existing: list[list[Point]] | None = None,
    cross_cost: float = 0.0,
    x_bands: tuple[tuple[float, float, float], ...] = (),
    y_bands: tuple[tuple[float, float, float], ...] = (),
) -> list[Point] | None:
    start = (round(start[0], ROUND), round(start[1], ROUND))
    end = (round(end[0], ROUND), round(end[1], ROUND))
    dirs = {"left": (-1, 0), "right": (1, 0), "top": (0, -1), "bottom": (0, 1),
            "up": (0, -1), "down": (0, 1)}
    va, vb = dirs[start_dir], dirs[end_dir]
    a = (round(start[0] + va[0] * stub, ROUND), round(start[1] + va[1] * stub, ROUND))
    b = (round(end[0] + vb[0] * stub, ROUND), round(end[1] + vb[1] * stub, ROUND))

    inflated = [_inflate(r, pad) for r in obstacles]
    xmin, ymin, bw, bh = bounds
    xmax, ymax = xmin + bw, ymin + bh

    def inside(point: Point) -> bool:
        return any(_inside(point, r) for r in inflated)

    if inside(a) or inside(b):
        LAST_REASON = "точка отвода внутри препятствия"
        return None

    # равномерная сетка + координаты отвода + «коридоры» между колонками/полосами
    step = 0.10
    xs_set: set[float] = {a[0], b[0], start[0], end[0]}
    ys_set: set[float] = {a[1], b[1], start[1], end[1]}
    xs_set.update(round(v, ROUND) for v in x_lanes if xmin <= v <= xmax)
    ys_set.update(round(v, ROUND) for v in y_lanes if ymin <= v <= ymax)
    n_x = int((xmax - xmin) / step) + 1
    n_y = int((ymax - ymin) / step) + 1
    xs_set.update(round(xmin + i * step, ROUND) for i in range(n_x + 1))
    ys_set.update(round(ymin + i * step, ROUND) for i in range(n_y + 1))
    # «полосы» между ярлыками пакетов: внутри такой полосы горизонтальный участок
    # не задевает подпись пакета, поэтому он дешевле обычного
    for lo, hi, y in y_bands:
        if hi - lo > 0.25:
            mid = round((lo + hi) / 2, ROUND)
            quarter = round(lo + (hi - lo) * 0.25, ROUND)
            three = round(lo + (hi - lo) * 0.75, ROUND)
            ys_set.update((mid, quarter, three))
    for lo, hi, x in x_bands:
        if hi - lo > 0.25:
            xs_set.update((round((lo + hi) / 2, ROUND),))
    xs = sorted(v for v in xs_set if xmin - 1e-9 <= v <= xmax + 1e-9)
    ys = sorted(v for v in ys_set if ymin - 1e-9 <= v <= ymax + 1e-9)

    ix = {v: i for i, v in enumerate(xs)}
    iy = {v: i for i, v in enumerate(ys)}
    if a[0] not in ix or a[1] not in iy or b[0] not in ix or b[1] not in iy:
        LAST_REASON = "координата вне сетки"
        return None

    def blocked(p: Point, q: Point) -> bool:
        return any(_segment_hits(p, q, r) for r in inflated)

    arrive_dir = (-vb[0], -vb[1])
    start_node = (ix[a[0]], iy[a[1]], _dir_code(va))
    need = _dir_code(arrive_dir)
    goal_xy = (b[0], b[1])

    def h(node) -> float:
        return abs(xs[node[0]] - b[0]) + abs(ys[node[1]] - b[1])

    moves = [(1, 0, 1), (-1, 0, 1), (0, 1, 2), (0, -1, 2)]
    best = {start_node: 0.0}
    prev: dict = {start_node: None}
    heap = [(h(start_node), 0.0, start_node)]
    goal = None
    while heap:
        _, g, node = heapq.heappop(heap)
        if g > best.get(node, math.inf) + 1e-9:
            continue
        xi, yi, direction = node
        if (xs[xi], ys[yi]) == goal_xy and direction == need:
            goal = node
            break
        for dx, dy, code in moves:
            nx, ny = xi + dx, yi + dy
            if not (0 <= nx < len(xs) and 0 <= ny < len(ys)):
                continue
            p, q = (xs[xi], ys[yi]), (xs[nx], ys[ny])
            if blocked(p, q):
                continue
            step_len = abs(xs[nx] - xs[xi]) + abs(ys[ny] - ys[yi])
            ng = g + step_len + (BEND_COST if direction != code else 0.0)
            if existing:
                hits = _crossings(p, q, existing)
                if hits:
                    # штраф за пересечение уже проложенной связи (настраивается маршрутом)
                    ng += (cross_cost if cross_cost > 0 else 0.12) * hits
                ng += OVERLAP_COST * _overlaps(p, q, existing)
            key = (nx, ny, code)
            if ng + 1e-9 < best.get(key, math.inf):
                best[key] = ng
                prev[key] = node
                heapq.heappush(heap, (ng + h(key), ng, key))

    if goal is None:
        LAST_REASON = "путь не найден"
        return None

    path: list[Point] = []
    node = goal
    while node is not None:
        path.append((xs[node[0]], ys[node[1]]))
        node = prev[node]
    path.reverse()
    return _simplify([start] + path + [end])


def _crossings(p: Point, q: Point, existing: list[list[Point]]) -> int:
    count = 0
    for path in existing:
        for i in range(len(path) - 1):
            if _cross(p, q, path[i], path[i + 1]):
                count += 1
    return count


def _overlaps(p: Point, q: Point, existing: list[list[Point]]) -> int:
    """Наложение отрезка на уже нарисованные (частично совпадающие по линии)."""
    count = 0
    for path in existing:
        for i in range(len(path) - 1):
            r, t = path[i], path[i + 1]
            if abs(p[1] - q[1]) < 1e-6 and abs(r[1] - t[1]) < 1e-6 and abs(p[1] - r[1]) < 1e-3:
                a, b = sorted((p[0], q[0]))
                c, d = sorted((r[0], t[0]))
                if min(b, d) - max(a, c) > 0.03:
                    count += 1
            elif abs(p[0] - q[0]) < 1e-6 and abs(r[0] - t[0]) < 1e-6 and abs(p[0] - r[0]) < 1e-3:
                a, b = sorted((p[1], q[1]))
                c, d = sorted((r[1], t[1]))
                if min(b, d) - max(a, c) > 0.03:
                    count += 1
    return count


def _dir_code(vector: tuple[int, int]) -> int:
    return 1 if vector[1] == 0 else 2


def _perp(anchor: Point, neighbour: Point, direction: str) -> bool:
    """Первый/последний участок должен идти в заданную сторону."""
    direction = {"top": "up", "bottom": "down"}.get(direction, direction)
    dx = neighbour[0] - anchor[0]
    dy = neighbour[1] - anchor[1]
    if direction == "left":
        return dx < 0 and abs(dy) < 1e-4
    if direction == "right":
        return dx > 0 and abs(dy) < 1e-4
    if direction == "up":
        return dy < 0 and abs(dx) < 1e-4
    return dy > 0 and abs(dx) < 1e-4


def _fallback(start: Point, start_dir: str, end: Point, end_dir: str) -> list[Point]:
    """Простой Г/Z-образный обход, если трассировка не удалась."""
    dirs = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1),
            "top": (0, -1), "bottom": (0, 1)}
    va = dirs[start_dir]
    vb = dirs[end_dir]
    a = (start[0] + va[0] * 0.11, start[1] + va[1] * 0.11)
    b = (end[0] + vb[0] * 0.11, end[1] + vb[1] * 0.11)
    if abs(va[0]) == 1 and abs(vb[0]) == 1:
        mid = (a[0] + b[0]) / 2
        return _simplify([start, a, (mid, a[1]), (mid, b[1]), b, end])
    if abs(va[1]) == 1 and abs(vb[1]) == 1:
        mid = (a[1] + b[1]) / 2
        return _simplify([start, a, (a[0], mid), (b[0], mid), b, end])
    if abs(va[1]) == 1:  # выходим по вертикали, входим по горизонтали
        return _simplify([start, a, (a[0], b[1]), b, end])
    return _simplify([start, a, (b[0], a[1]), b, end])


# --------------------------------------------------------------- контроль качества

def audit(page, *, ignore: tuple[str, ...] = ()) -> list[str]:
    """Проверяет готовую страницу: связи не должны пересекать фигуры и друг друга.

    Возвращает список замечаний. Пустой список — геометрия связей корректна.
    """
    problems: list[str] = []
    shapes = [(name, box) for name, box in page.nodes.items() if name not in ignore]

    def hits(p: Point, q: Point, rect: Rect, shrink: float = 0.012) -> bool:
        x, y, w, h = rect
        return _segment_hits(p, q, (x + shrink, y + shrink, w - 2 * shrink, h - 2 * shrink))

    for name_a, name_b, points in page.links:
        for i in range(len(points) - 1):
            p, q = points[i], points[i + 1]
            if abs(p[0] - q[0]) > 1e-4 and abs(p[1] - q[1]) > 1e-4:
                problems.append(f"{name_a}->{name_b}: диагональный участок {p}..{q}")
            for name, box in shapes:
                if name in (name_a, name_b):
                    continue
                if hits(p, q, (box.x, box.y, box.w, box.h)):
                    problems.append(f"{name_a}->{name_b}: пересекает фигуру {name}")
            for rect in page.obstacles:
                if hits(p, q, rect, shrink=0.0):
                    problems.append(f"{name_a}->{name_b}: пересекает подпись/примечание")
    # концы связей должны лежать на гранях своих фигур: иначе стрелка «повисает» в воздухе
    by_tag = {name: (box.x, box.y, box.w, box.h) for name, box in page.nodes.items()}
    for name_a, name_b, points in page.links:
        for tag, point, where in ((name_a, points[0], "начало"), (name_b, points[-1], "конец")):
            box = by_tag.get(tag)
            if box is None:
                continue
            x, y, w, h = box
            on_face = (abs(point[0] - x) < 0.02 or abs(point[0] - (x + w)) < 0.02) and \
                      (y - 0.02 <= point[1] <= y + h + 0.02) or \
                      (abs(point[1] - y) < 0.02 or abs(point[1] - (y + h)) < 0.02) and \
                      (x - 0.02 <= point[0] <= x + w + 0.02)
            if not on_face:
                problems.append(f"{name_a}->{name_b}: {where} связи не на грани фигуры {tag}")

    # короткие «зазубрины» и наложения участков — дефекты формы
    for name_a, name_b, points in page.links:
        for i in range(len(points) - 1):
            length = abs(points[i][0] - points[i + 1][0]) + abs(points[i][1] - points[i + 1][1])
            if 1e-4 < length < 0.07:
                problems.append(f"{name_a}->{name_b}: излом короче 0.07 дюйма")
    segs = []
    for name_a, name_b, points in page.links:
        for i in range(len(points) - 1):
            segs.append((name_a, name_b, points[i], points[i + 1]))
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            na, nb, p1, p2 = segs[i]
            ma, mb, q1, q2 = segs[j]
            if {na, nb} & {ma, mb}:
                continue
            if _overlap(p1, p2, q1, q2):
                problems.append(f"{na}->{nb} накладывается на {ma}->{mb}")
    return problems


def _overlap(p1: Point, p2: Point, q1: Point, q2: Point) -> bool:
    """Совпадают ли два отрезка по одной прямой (наложение линий друг на друга)."""
    if abs(p1[1] - p2[1]) < 1e-6 and abs(q1[1] - q2[1]) < 1e-6 and abs(p1[1] - q1[1]) < 1e-3:
        a, b = sorted((p1[0], p2[0]))
        c, d = sorted((q1[0], q2[0]))
        return min(b, d) - max(a, c) > 0.02
    if abs(p1[0] - p2[0]) < 1e-6 and abs(q1[0] - q2[0]) < 1e-6 and abs(p1[0] - q1[0]) < 1e-3:
        a, b = sorted((p1[1], p2[1]))
        c, d = sorted((q1[1], q2[1]))
        return min(b, d) - max(a, c) > 0.02
    return False


def crossings(page) -> int:
    """Количество взаимных пересечений связей (для оценки качества вёрстки)."""
    segs = []
    for na, nb, points in page.links:
        for i in range(len(points) - 1):
            segs.append((na, nb, points[i], points[i + 1]))
    total = 0
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            na, nb, p1, p2 = segs[i]
            ma, mb, q1, q2 = segs[j]
            if {na, nb} & {ma, mb}:
                continue
            if _cross(p1, p2, q1, q2):
                total += 1
    return total


def _cross(p1: Point, p2: Point, q1: Point, q2: Point) -> bool:
    def orient(a: Point, b: Point, c: Point) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    d1 = orient(q1, q2, p1)
    d2 = orient(q1, q2, p2)
    d3 = orient(p1, p2, q1)
    d4 = orient(p1, p2, q2)
    return ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and \
           ((d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9))
