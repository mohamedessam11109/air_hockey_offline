"""BoxBatch: draws hundreds of coloured boxes in ONE draw call.

Python is slow at many small draw calls, so scoreboard digits, banner letters,
confetti, etc. are collected each frame, transformed with numpy, uploaded to a
dynamic VBO and drawn at once.
"""
import ctypes
import numpy as np
from OpenGL.GL import (
    GL_ARRAY_BUFFER, GL_DYNAMIC_DRAW, GL_FLOAT, GL_FALSE, GL_TRIANGLES,
    glGenVertexArrays, glBindVertexArray, glGenBuffers, glBindBuffer,
    glBufferData, glBufferSubData, glEnableVertexAttribArray,
    glVertexAttribPointer, glDrawArrays, glDeleteVertexArrays, glDeleteBuffers,
)
from mesh import cube_vertices

FLOATS_PER_VERTEX = 9          # position(3) + normal(3) + colour(3)


def build_vertices(rows, unit_pos, unit_nrm):
    """rows: (n, 11) float32 = cx,cy,cz, sx,sy,sz, r,g,b, pitch, yaw -> (n, 36, 9) vertices."""
    a = np.asarray(rows, dtype=np.float32)
    n = len(a)
    c, s, col = a[:, 0:3], np.maximum(a[:, 3:6], 1e-4), a[:, 6:9]
    cp, sp = np.cos(a[:, 9]), np.sin(a[:, 9])
    cy, sy = np.cos(a[:, 10]), np.sin(a[:, 10])

    R = np.zeros((n, 3, 3), dtype=np.float32)      # R = Rx(pitch) @ Ry(yaw)
    R[:, 0, 0], R[:, 0, 2] = cy, sy
    R[:, 1, 0], R[:, 1, 1], R[:, 1, 2] = sp * sy, cp, -sp * cy
    R[:, 2, 0], R[:, 2, 1], R[:, 2, 2] = -cp * sy, sp, cp * cy

    scaled = unit_pos[None, :, :] * s[:, None, :]                    # (n,36,3)
    pos = np.einsum("nij,nvj->nvi", R, scaled) + c[:, None, :]
    nrm = np.einsum("nij,vj->nvi", R, unit_nrm)

    out = np.empty((n, 36, FLOATS_PER_VERTEX), dtype=np.float32)
    out[:, :, 0:3] = pos
    out[:, :, 3:6] = nrm
    out[:, :, 6:9] = col[:, None, :]
    return out


class BoxBatch:
    def __init__(self, capacity=2400):
        self.capacity = capacity
        self.rows = []
        v = cube_vertices().reshape(-1, 6)
        self.unit_pos = np.ascontiguousarray(v[:, :3], dtype=np.float32)
        self.unit_nrm = np.ascontiguousarray(v[:, 3:], dtype=np.float32)

        self.vao = glGenVertexArrays(1)
        self.vbo = glGenBuffers(1)
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, capacity * 36 * FLOATS_PER_VERTEX * 4, None, GL_DYNAMIC_DRAW)
        stride = FLOATS_PER_VERTEX * 4
        for loc, off in ((0, 0), (1, 12), (2, 24)):
            glEnableVertexAttribArray(loc)
            glVertexAttribPointer(loc, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(off))
        glBindVertexArray(0)

    def begin(self):
        self.rows = []

    def add(self, center, size, color, pitch=0.0, yaw=0.0):
        if len(self.rows) < self.capacity:
            self.rows.append((center[0], center[1], center[2], size[0], size[1], size[2],
                              color[0], color[1], color[2], pitch, yaw))

    def draw(self):
        if not self.rows:
            return
        data = np.ascontiguousarray(build_vertices(self.rows, self.unit_pos, self.unit_nrm))
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferSubData(GL_ARRAY_BUFFER, 0, data.nbytes, data)
        glDrawArrays(GL_TRIANGLES, 0, len(self.rows) * 36)
        glBindVertexArray(0)

    def delete(self):
        glDeleteVertexArrays(1, [self.vao])
        glDeleteBuffers(1, [self.vbo])
