"""Pure-numpy mesh generators for the titration apparatus.

Every generator returns a :class:`MeshData` with explicit vertex normals so the
renderer never has to guess smoothing.  Lathed glassware is built from closed
wall profiles (outside up, rim, inside down) so refraction sees a physically
thick shell instead of a single transparent sheet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class MeshData:
    points: np.ndarray
    counts: np.ndarray
    indices: np.ndarray
    normals: np.ndarray
    uvs: np.ndarray | None = None

    def transformed(self, matrix: np.ndarray) -> "MeshData":
        """Apply a 4x4 column-vector transform."""

        homogeneous = np.c_[self.points, np.ones(len(self.points))]
        points = (matrix @ homogeneous.T).T[:, :3]
        normal_matrix = np.linalg.inv(matrix[:3, :3]).T
        normals = (normal_matrix @ self.normals.T).T
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        return MeshData(points, self.counts.copy(), self.indices.copy(), normals, None if self.uvs is None else self.uvs.copy())


def merge(*meshes: MeshData) -> MeshData:
    """Merge compatible meshes; never silently discard a partial UV set."""
    if not meshes:
        raise ValueError("merge requires at least one mesh")
    points, counts, indices, normals, uvs = [], [], [], [], []
    offset = 0
    with_uv = all(mesh.uvs is not None for mesh in meshes)
    if not with_uv and any(mesh.uvs is not None for mesh in meshes):
        raise ValueError("cannot merge meshes with and without UVs; unwrap all parts or keep them separate")
    for mesh in meshes:
        points.append(mesh.points)
        counts.append(mesh.counts)
        indices.append(mesh.indices + offset)
        normals.append(mesh.normals)
        if with_uv:
            uvs.append(mesh.uvs)
        offset += len(mesh.points)
    return MeshData(
        np.vstack(points),
        np.concatenate(counts),
        np.concatenate(indices),
        np.vstack(normals),
        np.vstack(uvs) if with_uv else None,
    )


def translate(x: float, y: float, z: float) -> np.ndarray:
    matrix = np.eye(4)
    matrix[:3, 3] = (x, y, z)
    return matrix


def rotate(axis: str, degrees: float) -> np.ndarray:
    angle = math.radians(degrees)
    c, s = math.cos(angle), math.sin(angle)
    matrix = np.eye(4)
    if axis == "x":
        matrix[1:3, 1:3] = [[c, -s], [s, c]]
    elif axis == "y":
        matrix[0, 0], matrix[0, 2], matrix[2, 0], matrix[2, 2] = c, s, -s, c
    else:
        matrix[0:2, 0:2] = [[c, -s], [s, c]]
    return matrix


def _vertex_normals(points: np.ndarray, counts: np.ndarray, indices: np.ndarray) -> np.ndarray:
    normals = np.zeros_like(points)
    if len(counts) and np.all(counts == 4):
        quads = indices.reshape(-1, 4)
        corners = points[quads]
        face_normals = np.cross(corners[:, 2] - corners[:, 0], corners[:, 3] - corners[:, 1])
        for column in range(4):
            np.add.at(normals, quads[:, column], face_normals)
        lengths = np.linalg.norm(normals, axis=1, keepdims=True)
        fallback = lengths[:, 0] < 1e-18
        normals = normals / np.maximum(lengths, 1e-18)
        normals[fallback] = (0.0, 0.0, 1.0)
        return normals
    cursor = 0
    for count in counts:
        face = indices[cursor:cursor + count]
        cursor += count
        polygon = points[face]
        # Newell's method is robust for slightly non-planar quads.
        normal = np.zeros(3)
        for i in range(count):
            current, following = polygon[i], polygon[(i + 1) % count]
            normal += np.array([
                (current[1] - following[1]) * (current[2] + following[2]),
                (current[2] - following[2]) * (current[0] + following[0]),
                (current[0] - following[0]) * (current[1] + following[1]),
            ])
        normals[face] += normal
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    fallback = lengths[:, 0] < 1e-18
    normals = normals / np.maximum(lengths, 1e-18)
    normals[fallback] = (0.0, 0.0, 1.0)
    return normals


def lathe(
    profile,
    *,
    segments: int = 72,
    theta_start: float = 0.0,
    theta_end: float = 2.0 * math.pi,
    closed_profile: bool = False,
    uv: bool = False,
) -> MeshData:
    """Revolve an (r, z) profile around +Z.

    A full revolution shares its seam vertices, giving seamless smooth normals.
    Partial arcs (decals) duplicate the last column and emit UVs where ``u``
    follows the arc and ``v`` follows the profile arc length.
    """

    profile = np.asarray(profile, dtype=float)
    full = abs((theta_end - theta_start) - 2.0 * math.pi) < 1e-9 and not uv
    columns = segments if full else segments + 1
    thetas = theta_start + (theta_end - theta_start) * np.arange(columns) / segments
    rows = len(profile)
    points = np.zeros((rows * columns, 3))
    for row, (radius, z) in enumerate(profile):
        points[row * columns:(row + 1) * columns, 0] = radius * np.cos(thetas)
        points[row * columns:(row + 1) * columns, 1] = radius * np.sin(thetas)
        points[row * columns:(row + 1) * columns, 2] = z
    faces = []
    row_pairs = [(row, row + 1) for row in range(rows - 1)]
    if closed_profile:
        row_pairs.append((rows - 1, 0))
    for lower, upper in row_pairs:
        for column in range(segments):
            following = (column + 1) % columns if full else column + 1
            # Outward-facing when the profile runs upward on the outside.
            faces.append((lower * columns + column, lower * columns + following, upper * columns + following, upper * columns + column))
    faces_array = np.asarray(faces, dtype=np.int64)
    counts = np.full(len(faces_array), 4, dtype=np.int32)
    indices = faces_array.reshape(-1)
    normals = _vertex_normals(points, counts, indices)
    uvs = None
    if uv:
        lengths = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(profile, axis=0), axis=1))]
        v_values = lengths / max(lengths[-1], 1e-12)
        u_values = np.arange(columns) / segments
        uvs = np.array([(u, v) for v in v_values for u in u_values])
    return MeshData(points, counts, indices, normals, uvs)


def glass_wall_profile(outer, thickness: float, *, rim_segments: int = 6):
    """Close an open outer (r, z) profile into a thick wall with a rounded rim.

    ``outer`` must start on the axis or at the bottom and run upward.  The inner
    surface is offset inward by ``thickness`` and walks back down.
    """

    outer = [tuple(map(float, point)) for point in outer]
    closed_base = outer[0][0] <= 1e-9
    floor = outer[0][1] + thickness
    inner = []
    for radius, z in reversed(outer):
        # A closed base keeps its thickness: no inner point may dip below it.
        inner.append((max(0.0, radius - thickness), max(z, floor) if closed_base else z))
    if closed_base:
        inner[-1] = (0.0, floor)
    top_radius, top_z = outer[-1]
    rim = []
    for step in range(1, rim_segments):
        angle = math.pi * step / rim_segments
        rim.append((top_radius - thickness / 2.0 + (thickness / 2.0) * math.cos(angle), top_z + (thickness / 2.0) * math.sin(angle)))
    return outer + rim + inner


def rounded_box(size, radius: float, *, corner_segments: int = 5, flat_segments: int = 1,
                uv: bool = False, uv_tile_size: float = 0.05) -> MeshData:
    """Rounded box with optional per-face metric UVs for repeating surface maps.

    One UV unit spans ``uv_tile_size`` metres on each face before placement.
    Face borders are seams, suitable for subtle isotropic surface grain, not
    unique artwork. Rounded edges use planar projection with mild compression.
    Geometry, topology and normals are identical with UVs enabled or disabled.
    """
    if uv and (not np.isfinite(uv_tile_size) or uv_tile_size <= 0):
        raise ValueError("uv_tile_size must be a positive finite length")

    half = np.asarray(size, dtype=float) / 2.0
    radius = float(min(radius, *(half * 0.999)))
    core = half - radius

    def axis_values(h: float) -> np.ndarray:
        c = h - radius
        arc = [-(c + radius * math.cos(math.pi / 2.0 * t / corner_segments)) for t in range(corner_segments + 1)]
        middle = list(np.linspace(-c, c, flat_segments + 1))[1:-1]
        return np.asarray(arc + middle + [-value for value in reversed(arc)])

    meshes = []
    for axis in range(3):
        for sign in (-1.0, 1.0):
            others = [index for index in range(3) if index != axis]
            a_values = axis_values(half[others[0]])
            b_values = axis_values(half[others[1]])
            points, normals = [], []
            for b in b_values:
                for a in a_values:
                    position = np.zeros(3)
                    position[axis] = sign * half[axis]
                    position[others[0]] = a
                    position[others[1]] = b
                    inner = np.clip(position, -core, core)
                    direction = position - inner
                    length = np.linalg.norm(direction)
                    if length < 1e-12:
                        direction = np.zeros(3)
                        direction[axis] = sign
                    else:
                        direction /= length
                    points.append(inner + radius * direction)
                    normals.append(direction)
            columns = len(a_values)
            faces = []
            for row in range(len(b_values) - 1):
                for column in range(columns - 1):
                    quad = [row * columns + column, row * columns + column + 1, (row + 1) * columns + column + 1, (row + 1) * columns + column]
                    # Orientation depends on the handedness of (others, axis).
                    handed = np.cross(np.eye(3)[others[0]], np.eye(3)[others[1]])[axis] * sign
                    faces.append(quad if handed > 0 else quad[::-1])
            faces_array = np.asarray(faces, dtype=np.int64)
            meshes.append(
                MeshData(
                    np.asarray(points),
                    np.full(len(faces_array), 4, dtype=np.int32),
                    faces_array.reshape(-1),
                    np.asarray(normals),
                    np.asarray(points)[:, others] / uv_tile_size if uv else None,
                )
            )
    return merge(*meshes)


def rectangular_vessel(size, wall: float) -> MeshData:
    """Closed glass solid around an open rectangular cavity, centred on its bounds.

    Flat face vertices preserve the sharp optical edges of a square cuvette.
    The rim joins inner and outer walls without overlapping box faces or cracks.
    """
    width, depth, height = map(float, size)
    if wall <= 0 or min(width, depth) <= 2 * wall or height <= wall:
        raise ValueError("vessel wall must leave a positive cavity")
    rings = []
    for x, y, z in ((width/2, depth/2, -height/2),
                    (width/2, depth/2, height/2),
                    (width/2-wall, depth/2-wall, height/2),
                    (width/2-wall, depth/2-wall, -height/2+wall)):
        rings.append(np.array([(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]))
    faces = []
    for lower, upper in zip(rings, rings[1:]):
        for i in range(4):
            j = (i+1) % 4
            faces.append([lower[i], lower[j], upper[j], upper[i]])
    faces.extend([rings[0][::-1], rings[-1]])
    points = np.asarray(faces).reshape(-1, 3)
    normals = []
    for face in faces:
        normal = np.cross(face[1]-face[0], face[2]-face[0])
        normals.extend([normal / np.linalg.norm(normal)] * 4)
    return MeshData(points, np.full(len(faces), 4, dtype=np.int32),
                    np.arange(len(points), dtype=np.int32), np.asarray(normals))


def tube(path, radius: float, *, segments: int = 16, caps: bool = True) -> MeshData:
    """Sweep a circle along a polyline using parallel-transport frames."""

    path = np.asarray(path, dtype=float)
    tangents = np.gradient(path, axis=0)
    tangents /= np.maximum(np.linalg.norm(tangents, axis=1, keepdims=True), 1e-12)
    reference = np.array([0.0, 0.0, 1.0]) if abs(tangents[0][2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    normal = np.cross(tangents[0], reference)
    normal /= np.linalg.norm(normal)
    points, normals = [], []
    thetas = 2.0 * math.pi * np.arange(segments) / segments
    for index, center in enumerate(path):
        tangent = tangents[index]
        normal = normal - tangent * np.dot(normal, tangent)
        normal /= max(np.linalg.norm(normal), 1e-12)
        binormal = np.cross(tangent, normal)
        for theta in thetas:
            direction = math.cos(theta) * normal + math.sin(theta) * binormal
            points.append(center + radius * direction)
            normals.append(direction)
    faces = []
    for row in range(len(path) - 1):
        for column in range(segments):
            following = (column + 1) % segments
            faces.append((row * segments + column, row * segments + following, (row + 1) * segments + following, (row + 1) * segments + column))
    counts = [4] * len(faces)
    indices = [index for face in faces for index in face]
    points_array = np.asarray(points)
    normals_array = np.asarray(normals)
    if caps:
        for end, sign in ((0, -1.0), (len(path) - 1, 1.0)):
            ring = list(range(end * segments, end * segments + segments))
            start = len(points_array)
            points_array = np.vstack([points_array, points_array[ring]])
            normals_array = np.vstack([normals_array, np.tile(sign * tangents[end], (segments, 1))])
            cap = list(range(start, start + segments))
            counts.append(segments)
            indices.extend(cap[::-1] if sign < 0 else cap)
    return MeshData(points_array, np.asarray(counts, dtype=np.int32), np.asarray(indices, dtype=np.int64), normals_array)


def bezier(p0, p1, p2, p3, samples: int = 32) -> np.ndarray:
    t = np.linspace(0.0, 1.0, samples)[:, None]
    p0, p1, p2, p3 = (np.asarray(point, dtype=float) for point in (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def quad(width: float, height: float) -> MeshData:
    """A +Z-facing rectangle in the XY plane with UVs."""

    w, h = width / 2.0, height / 2.0
    points = np.array([(-w, -h, 0.0), (w, -h, 0.0), (w, h, 0.0), (-w, h, 0.0)])
    return MeshData(
        points,
        np.array([4], dtype=np.int32),
        np.array([0, 1, 2, 3], dtype=np.int64),
        np.tile((0.0, 0.0, 1.0), (4, 1)),
        np.array([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]),
    )


def capsule_profile(length: float, radius: float, *, cap_segments: int = 8):
    half = length / 2.0 - radius
    profile = []
    for step in range(cap_segments + 1):
        angle = -math.pi / 2.0 + (math.pi / 2.0) * step / cap_segments
        profile.append((radius * math.cos(angle), -half + radius * math.sin(angle)))
    for step in range(cap_segments + 1):
        angle = (math.pi / 2.0) * step / cap_segments
        profile.append((radius * math.cos(angle), half + radius * math.sin(angle)))
    return profile


def optical_breadboard(size=(.444, .444, .0066), *, pitch=.025,
                       hole_radius=.003, hole_depth=.004, segments=16):
    """Plate with physical blind mounting bores; SI units, no painted dots.

    Nominal M6 diameter and 25 mm spacing; thread helices are omitted.
    Top is tiled around open bores, with inner walls and recessed floors.
    """
    width, depth, height = map(float, size)
    if not (0 < hole_radius < pitch/2 and 0 < hole_depth < height
            and min(width,depth) >= pitch and segments >= 8 and segments % 4 == 0):
        raise ValueError("Invalid breadboard or mounting bore dimensions")
    points, counts, normals = [], [], []
    def face(vertices):
        vertices=np.asarray(vertices,dtype=float)
        normal=np.cross(vertices[1]-vertices[0],vertices[2]-vertices[0])
        normal /= max(np.linalg.norm(normal),1e-15)
        points.extend(vertices); counts.append(len(vertices))
        normals.extend([normal]*len(vertices))
    nx,ny=int(width//pitch),int(depth//pitch)
    top,bottom=height/2,-height/2
    xs=(np.arange(nx)-(nx-1)/2)*pitch
    ys=(np.arange(ny)-(ny-1)/2)*pitch
    angles=np.arange(segments)*2*np.pi/segments
    for ix,x in enumerate(xs):
        left=-width/2 if ix==0 else x-pitch/2
        right=width/2 if ix==nx-1 else x+pitch/2
        for iy,y in enumerate(ys):
            front=-depth/2 if iy==0 else y-pitch/2
            back=depth/2 if iy==ny-1 else y+pitch/2
            inner=[]; outer=[]
            cell_angles = sorted(set(round(float(a) % (2*np.pi), 12) for a in
                [*angles, *(np.arctan2(b-y,a-x) for a,b in
                           ((left,front),(right,front),(right,back),(left,back)))]))
            for angle in cell_angles:
                dx,dy=np.cos(angle),np.sin(angle)
                tx=((right-x) if dx>=0 else (left-x))/dx if abs(dx)>1e-10 else np.inf
                ty=((back-y) if dy>=0 else (front-y))/dy if abs(dy)>1e-10 else np.inf
                t=min(tx,ty)
                inner.append((x+hole_radius*dx,y+hole_radius*dy,top))
                outer.append((x+t*dx,y+t*dy,top))
            low=[(a,b,top-hole_depth) for a,b,_ in inner]
            for i in range(len(inner)):
                j=(i+1)%len(inner)
                face([inner[i],outer[i],outer[j],inner[j]])
                face([inner[i],inner[j],low[j],low[i]])
            face(low)
    corners=[(-width/2,-depth/2),(width/2,-depth/2),
             (width/2,depth/2),(-width/2,depth/2)]
    face([(x,y,bottom) for x,y in reversed(corners)])
    for i in range(4):
        a,b=corners[i],corners[(i+1)%4]
        face([(*a,bottom),(*b,bottom),(*b,top),(*a,top)])
    return MeshData(np.asarray(points),np.asarray(counts,dtype=np.int32),
                    np.arange(len(points),dtype=np.int32),np.asarray(normals))
