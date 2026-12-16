import sys
import ctypes

from PyQt5.QtGui import QSurfaceFormat
from PyQt5.QtWidgets import QApplication, QOpenGLWidget
from OpenGL.GL import *

VERTEX_SHADER = """
#version 330 core
in vec2 coord;
void main() {
    gl_Position = vec4(coord.x, coord.y, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330 core
out vec4 color;
void main() {
    color = vec4(0.0, 1.0, 0.0, 1.0);
}
"""

class GLWidget(QOpenGLWidget):
    def initializeGL(self):
        glClearColor(0.0, 0.0, 0.0, 1.0)

        vs = glCreateShader(GL_VERTEX_SHADER)
        glShaderSource(vs, VERTEX_SHADER)
        glCompileShader(vs)

        fs = glCreateShader(GL_FRAGMENT_SHADER)
        glShaderSource(fs, FRAGMENT_SHADER)
        glCompileShader(fs)

        self.program = glCreateProgram()
        glAttachShader(self.program, vs)
        glAttachShader(self.program, fs)
        glLinkProgram(self.program)
        glDeleteShader(vs)
        glDeleteShader(fs)

        self.attr_coord = glGetAttribLocation(self.program, "coord")
        if self.attr_coord == -1:
            raise RuntimeError("Атрибут coord не найден")

        triangle = [
             0.0,  0.8,
            -0.8, -0.8,
             0.8, -0.8,
        ]
        data = (ctypes.c_float * len(triangle))(*triangle)

        self.vao = glGenVertexArrays(1)
        glBindVertexArray(self.vao)

        self.vbo = glGenBuffers(1)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, ctypes.sizeof(data), data, GL_STATIC_DRAW)

        glEnableVertexAttribArray(self.attr_coord)
        glVertexAttribPointer(self.attr_coord, 2, GL_FLOAT, GL_FALSE, 0, None)

        glBindBuffer(GL_ARRAY_BUFFER, 0)
        glBindVertexArray(0)

    def paintGL(self):
        glClear(GL_COLOR_BUFFER_BIT)
        glUseProgram(self.program)
        glBindVertexArray(self.vao)
        glDrawArrays(GL_TRIANGLES, 0, 3)
        glBindVertexArray(0)
        glUseProgram(0)

    def closeEvent(self, event):
        self.makeCurrent()
        glDeleteProgram(self.program)
        glDeleteBuffers(1, [self.vbo])
        glDeleteVertexArrays(1, [self.vao])
        self.doneCurrent()
        super().closeEvent(event)

def main():
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.CoreProfile)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)
    w = GLWidget()
    w.resize(500, 500)
    w.setWindowTitle("Лаба 10: зелёный треугольник")
    w.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()