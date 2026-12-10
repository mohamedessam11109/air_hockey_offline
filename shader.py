"""Shader helper (Python equivalent of the classic C++ Shader.h)."""
import numpy as np
from OpenGL.GL import (
    GL_VERTEX_SHADER, GL_FRAGMENT_SHADER, GL_COMPILE_STATUS, GL_LINK_STATUS,
    GL_TRUE, glCreateShader, glShaderSource, glCompileShader, glGetShaderiv,
    glGetShaderInfoLog, glDeleteShader, glCreateProgram, glAttachShader,
    glLinkProgram, glGetProgramiv, glGetProgramInfoLog, glUseProgram,
    glGetUniformLocation, glUniform1i, glUniform1f, glUniform3f,
    glUniformMatrix4fv, glDeleteProgram,
)


class Shader:
    def __init__(self, vertex_path: str, fragment_path: str):
        with open(vertex_path, "r", encoding="utf-8") as f:
            vsrc = f.read()
        with open(fragment_path, "r", encoding="utf-8") as f:
            fsrc = f.read()

        vs = self._compile(vsrc, GL_VERTEX_SHADER, "VERTEX")
        fs = self._compile(fsrc, GL_FRAGMENT_SHADER, "FRAGMENT")

        self.id = glCreateProgram()
        glAttachShader(self.id, vs)
        glAttachShader(self.id, fs)
        glLinkProgram(self.id)
        if glGetProgramiv(self.id, GL_LINK_STATUS) != GL_TRUE:
            log = glGetProgramInfoLog(self.id).decode()
            raise RuntimeError(f"Shader program link error:\n{log}")

        glDeleteShader(vs)
        glDeleteShader(fs)
        self._cache = {}

    @staticmethod
    def _compile(source: str, kind, label: str):
        shader = glCreateShader(kind)
        glShaderSource(shader, source)
        glCompileShader(shader)
        if glGetShaderiv(shader, GL_COMPILE_STATUS) != GL_TRUE:
            log = glGetShaderInfoLog(shader).decode()
            raise RuntimeError(f"{label} shader compile error:\n{log}")
        return shader

    def use(self):
        glUseProgram(self.id)

    def delete(self):
        glDeleteProgram(self.id)

    def _loc(self, name: str) -> int:
        if name not in self._cache:
            self._cache[name] = glGetUniformLocation(self.id, name)
        return self._cache[name]

    def set_int(self, name, v):
        glUniform1i(self._loc(name), int(v))

    def set_float(self, name, v):
        glUniform1f(self._loc(name), float(v))

    def set_vec3(self, name, v):
        glUniform3f(self._loc(name), float(v[0]), float(v[1]), float(v[2]))

    def set_mat4(self, name, m):
        # Matrices are row-major numpy arrays -> transpose flag = True
        glUniformMatrix4fv(self._loc(name), 1, True,
                           np.ascontiguousarray(m, dtype=np.float32))
