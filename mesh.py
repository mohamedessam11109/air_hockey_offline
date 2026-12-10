"""Cube and cylinder meshes (position + normal) in a VAO/VBO."""
import ctypes
import math
import numpy as np
from OpenGL.GL import (
    GL_ARRAY_BUFFER, GL_STATIC_DRAW, GL_FLOAT, GL_FALSE, GL_TRIANGLES,
    glGenVertexArrays, glBindVertexArray, glGenBuffers, glBindBuffer,
    glBufferData, glEnableVertexAttribArray, glVertexAttribPointer,
    glDrawArrays, glDeleteVertexArrays, glDeleteBuffers,
)


def cube_vertices() -> np.ndarray:
    """Unit cube centred at the origin."""
    p, m = 0.5, -0.5
    faces = [
        ((0, 0, 1),  [(m, m, p), (p, m, p), (p, p, p), (m, p, p)]),
        ((0, 0, -1), [(p, m, m), (m, m, m), (m, p, m), (p, p, m)]),
        ((1, 0, 0),  [(p, m, p), (p, m, m), (p, p, m), (p, p, p)]),
        ((-1, 0, 0), [(m, m, m), (m, m, p), (m, p, p), (m, p, m)]),
        ((0, 1, 0),  [(m, p, p), (p, p, p), (p, p, m), (m, p, m)]),
        ((0, -1, 0), [(m, m, m), (p, m, m), (p, m, p), (m, m, p)]),
    ]
    data = []
    for normal, c in faces:
        for i in (0, 1, 2, 0, 2, 3):
            data.extend(c[i])
            data.extend(normal)
    return np.array(data, dtype=np.float32)


def cylinder_vertices(segments: int = 48) -> np.ndarray:
    """Unit cylinder: radius 1, height 1, centred at the origin (Y axis)."""
    data = []

    def v(p, n):
        data.extend(p)
        data.extend(n)

    up, down = (0, 1, 0), (0, -1, 0)
    for i in range(segments):
        a0 = 2 * math.pi * i / segments
        a1 = 2 * math.pi * (i + 1) / segments
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        b0, b1 = (c0, -0.5, s0), (c1, -0.5, s1)
        t0, t1 = (c0, 0.5, s0), (c1, 0.5, s1)
        n0, n1 = (c0, 0, s0), (c1, 0, s1)
        # side
        for p, n in ((b1, n1), (b0, n0), (t0, n0), (b1, n1), (t0, n0), (t1, n1)):
            v(p, n)
        # top cap
        for p, n in (((0, 0.5, 0), up), (t1, up), (t0, up)):
            v(p, n)
        # bottom cap
        for p, n in (((0, -0.5, 0), down), (b0, down), (b1, down)):
            v(p, n)
    return np.array(data, dtype=np.float32)


class Mesh:
    def __init__(self, vertices: np.ndarray):
        self.count = len(vertices) // 6
        self.vao = glGenVertexArrays(1)
        self.vbo = glGenBuffers(1)

        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL_STATIC_DRAW)

        stride = 6 * 4
        glEnableVertexAttribArray(0)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(0))
        glEnableVertexAttribArray(1)
        glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(12))
        glBindVertexArray(0)

    def draw(self):
        glBindVertexArray(self.vao)
        glDrawArrays(GL_TRIANGLES, 0, self.count)
        glBindVertexArray(0)

    def delete(self):
        glDeleteVertexArrays(1, [self.vao])
        glDeleteBuffers(1, [self.vbo])


def CubeMesh():
    return Mesh(cube_vertices())


def CylinderMesh(segments=48):
    return Mesh(cylinder_vertices(segments))
