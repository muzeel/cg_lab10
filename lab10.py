import sys
import ctypes

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QSurfaceFormat
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QSlider, QPushButton, QOpenGLWidget
)

from OpenGL.GL import *


VERTEX_SHADER = """
#version 330 core
layout(location = 0) in vec2 aPos;
void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330 core

out vec4 FragColor;

uniform vec2 uA;
uniform vec2 uB;
uniform vec2 uC;
uniform vec2 uResolution;

// Edge-функция: знак показывает, с какой стороны от прямой AB лежит точка P
float edge(vec2 a, vec2 b, vec2 p) {
    return (p.x - a.x) * (b.y - a.y) - (p.y - a.y) * (b.x - a.x);
}

void main() {
    // gl_FragCoord.xy — координаты текущего пикселя
    vec2 p = gl_FragCoord.xy;

    // Переводим нормированные координаты вершин в пиксельные
    vec2 a = uA * uResolution;
    vec2 b = uB * uResolution;
    vec2 c = uC * uResolution;

    // Для каждого ребра считаем edge-функцию
    float w0 = edge(b, c, p);
    float w1 = edge(c, a, p);
    float w2 = edge(a, b, p);

    // Точка внутри треугольника, если все три значения одного знака
    bool inside =
        (w0 >= 0.0 && w1 >= 0.0 && w2 >= 0.0) ||
        (w0 <= 0.0 && w1 <= 0.0 && w2 <= 0.0);

    FragColor = inside
        ? vec4(0.0, 1.0, 0.0, 1.0)   // зелёный
        : vec4(0.0, 0.0, 0.0, 1.0);  // чёрный
}
"""


class GLWidget(QOpenGLWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        # Вершины в нормированных координатах [0..1].
        # y = 0 — низ экрана, y = 1 — верх.
        self.vertices = [
            (0.50, 0.95),  # A — вершина
            (0.05, 0.05),  # B — левый нижний угол
            (0.95, 0.05),  # C — правый нижний угол
        ]

        self.program = 0
        self.vao = 0
        self.vbo = 0

        self.uA = -1
        self.uB = -1
        self.uC = -1
        self.uResolution = -1

        self.setMinimumSize(500, 500)

    def initializeGL(self):
        glClearColor(0.0, 0.0, 0.0, 1.0)
        glDisable(GL_DEPTH_TEST)
        glDisable(GL_BLEND)

        vs = self._compile_shader(GL_VERTEX_SHADER, VERTEX_SHADER)
        fs = self._compile_shader(GL_FRAGMENT_SHADER, FRAGMENT_SHADER)

        self.program = glCreateProgram()
        glAttachShader(self.program, vs)
        glAttachShader(self.program, fs)
        glLinkProgram(self.program)

        if not glGetProgramiv(self.program, GL_LINK_STATUS):
            log = glGetProgramInfoLog(self.program)
            if isinstance(log, bytes):
                log = log.decode("utf-8", "replace")
            raise RuntimeError("Ошибка линковки шейдерной программы:\n" + str(log))

        glDeleteShader(vs)
        glDeleteShader(fs)

        self.uA = glGetUniformLocation(self.program, "uA")
        self.uB = glGetUniformLocation(self.program, "uB")
        self.uC = glGetUniformLocation(self.program, "uC")
        self.uResolution = glGetUniformLocation(self.program, "uResolution")

        if min(self.uA, self.uB, self.uC, self.uResolution) == -1:
            raise RuntimeError("Не удалось получить location одного из uniform-параметров")

        # Полноэкранный quad: два треугольника через GL_TRIANGLE_STRIP.
        # Это НЕ целевой треугольник. Целевой треугольник проверяется
        # попиксельно во фрагментном шейдере.
        quad = [
            -1.0, -1.0,
             1.0, -1.0,
            -1.0,  1.0,
             1.0,  1.0,
        ]

        self.vao = glGenVertexArrays(1)
        glBindVertexArray(self.vao)

        self.vbo = glGenBuffers(1)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)

        data = (ctypes.c_float * len(quad))(*quad)
        glBufferData(GL_ARRAY_BUFFER, ctypes.sizeof(data), data, GL_STATIC_DRAW)

        glEnableVertexAttribArray(0)
        glVertexAttribPointer(
            0,
            2,
            GL_FLOAT,
            GL_FALSE,
            2 * ctypes.sizeof(ctypes.c_float),
            ctypes.c_void_p(0)
        )

        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindVertexArray(0)

        self._check_gl_error("initializeGL")

    def _compile_shader(self, shader_type, source):
        shader = glCreateShader(shader_type)
        if not shader:
            raise RuntimeError("glCreateShader вернул 0")

        glShaderSource(shader, source)
        glCompileShader(shader)

        if not glGetShaderiv(shader, GL_COMPILE_STATUS):
            log = glGetShaderInfoLog(shader)
            if isinstance(log, bytes):
                log = log.decode("utf-8", "replace")
            glDeleteShader(shader)
            raise RuntimeError("Ошибка компиляции шейдера:\n" + str(log))

        self._check_gl_error("compile shader")
        return shader

    @staticmethod
    def _check_gl_error(where):
        err = glGetError()
        if err != GL_NO_ERROR:
            raise RuntimeError(f"OpenGL error 0x{err:04x} в {where}")

    def paintGL(self):
        glClear(GL_COLOR_BUFFER_BIT)

        glUseProgram(self.program)

        # Берём реальный размер viewport в пикселях,
        # чтобы корректно работать с gl_FragCoord и HiDPI.
        vp = glGetIntegerv(GL_VIEWPORT)
        w = max(1, int(vp[2]))
        h = max(1, int(vp[3]))

        glUniform2f(self.uResolution, float(w), float(h))

        glUniform2f(self.uA, float(self.vertices[0][0]), float(self.vertices[0][1]))
        glUniform2f(self.uB, float(self.vertices[1][0]), float(self.vertices[1][1]))
        glUniform2f(self.uC, float(self.vertices[2][0]), float(self.vertices[2][1]))

        glBindVertexArray(self.vao)
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4)
        glBindVertexArray(0)

        glUseProgram(0)
        glFlush()

        self._check_gl_error("paintGL")

    def set_vertex(self, index, x, y):
        x = max(0.0, min(1.0, float(x)))
        y = max(0.0, min(1.0, float(y)))
        self.vertices[index] = (x, y)
        self.update()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "Лабораторная 10: зелёный треугольник — OpenGL + попиксельная проверка"
        )

        central = QWidget()
        root = QHBoxLayout(central)

        self.gl = GLWidget()
        root.addWidget(self.gl, 1)

        panel = QWidget()
        panel.setFixedWidth(320)
        panel_layout = QVBoxLayout(panel)

        title = QLabel("<b>Вершины треугольника</b><br>"
                       "Координаты нормированы: x ∈ [0, 1], y ∈ [0, 1].<br>"
                       "y = 0 — низ, y = 1 — верх.")
        panel_layout.addWidget(title)

        self.sliders = []

        names = [
            "A — вершина",
            "B — левый нижний угол",
            "C — правый нижний угол",
        ]

        for i, name in enumerate(names):
            group = QVBoxLayout()

            group.addWidget(QLabel(f"<b>{name}</b>"))

            hx = QHBoxLayout()
            hx.addWidget(QLabel("x"))
            sx = QSlider(Qt.Horizontal)
            sx.setRange(0, 1000)
            sx.setValue(int(self.gl.vertices[i][0] * 1000))
            hx.addWidget(sx)
            group.addLayout(hx)

            hy = QHBoxLayout()
            hy.addWidget(QLabel("y"))
            sy = QSlider(Qt.Horizontal)
            sy.setRange(0, 1000)
            sy.setValue(int(self.gl.vertices[i][1] * 1000))
            hy.addWidget(sy)
            group.addLayout(hy)

            panel_layout.addLayout(group)

            sx.valueChanged.connect(
                lambda value, idx=i, axis=0: self.on_slider_changed(idx, axis, value)
            )
            sy.valueChanged.connect(
                lambda value, idx=i, axis=1: self.on_slider_changed(idx, axis, value)
            )

            self.sliders.append((sx, sy))

        reset_button = QPushButton("Сбросить вершины")
        reset_button.clicked.connect(self.reset_vertices)
        panel_layout.addWidget(reset_button)

        panel_layout.addStretch(1)

        info = QLabel(
            "Целевой треугольник не рисуется функцией треугольника.\n"
            "Рисуется полноэкранный quad, а каждый фрагмент\n"
            "проверяется вручную через edge-функции."
        )
        info.setWordWrap(True)
        panel_layout.addWidget(info)

        root.addWidget(panel)
        self.setCentralWidget(central)

    def on_slider_changed(self, index, axis, value):
        x, y = self.gl.vertices[index]

        if axis == 0:
            x = value / 1000.0
        else:
            y = value / 1000.0

        self.gl.set_vertex(index, x, y)

    def reset_vertices(self):
        defaults = [
            (0.50, 0.95),
            (0.05, 0.05),
            (0.95, 0.05),
        ]

        for i, (x, y) in enumerate(defaults):
            self.gl.set_vertex(i, x, y)

            sx, sy = self.sliders[i]
            sx.blockSignals(True)
            sy.blockSignals(True)
            sx.setValue(int(x * 1000))
            sy.setValue(int(y * 1000))
            sx.blockSignals(False)
            sy.blockSignals(False)


def main():
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.CoreProfile)
    fmt.setDepthBufferSize(24)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)

    window = MainWindow()
    window.resize(1000, 750)
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()