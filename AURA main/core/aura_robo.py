import sys
import math
import random
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QTextEdit, QPushButton
from PyQt6.QtCore import Qt, QTimer, QPointF, QRectF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QRadialGradient, QPainterPath

class PerfectProportionAuraAvatar(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(500, 500)
        self.phase = 0.0
        self.is_speaking = False
        
        # Lip-sync variables
        self.speech_text = ""
        self.speech_index = 0
        self.current_viseme = 0.0
        self.viseme_timer = QTimer(self)
        self.viseme_timer.timeout.connect(self.advance_lip_sync)

        # Blinking and gaze
        self.blink_progress = 1.0
        self.is_blinking = False
        self.eye_offset_x = 0.0
        self.eye_offset_y = 0.0
        self.target_eye_x = 0.0
        self.target_eye_y = 0.0

        # Twinkling space background stars
        random.seed(303)
        self.stars = []
        for _ in range(65):
            self.stars.append({
                'x': random.uniform(0, 1.0),
                'y': random.uniform(0, 1.0),
                'size': random.uniform(1.2, 2.8),
                'alpha': random.uniform(0.3, 0.9),
                'speed': random.uniform(0.03, 0.08)
            })

        # Main 60 FPS render loop
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_animation)
        self.timer.start(16)

        # Natural blink timer
        self.blink_timer = QTimer(self)
        self.blink_timer.timeout.connect(self.trigger_blink)
        self.blink_timer.start(3300)

    def trigger_blink(self):
        self.is_blinking = True
        self.target_eye_x = random.uniform(-3, 3)
        self.target_eye_y = random.uniform(-2, 2)

    def speak_text(self, text: str):
        self.speech_text = text.strip()
        self.speech_index = 0
        if self.speech_text:
            self.is_speaking = True
            self.viseme_timer.start(75)
        else:
            self.stop_speaking()

    def stop_speaking(self):
        self.is_speaking = False
        self.viseme_timer.stop()
        self.speech_text = ""

    def advance_lip_sync(self):
        if not self.speech_text or self.speech_index >= len(self.speech_text):
            self.stop_speaking()
            return

        char = self.speech_text[self.speech_index].lower()
        self.speech_index += 1

        if char in "aoh":
            target = 1.0
        elif char in "eiuy":
            target = 0.7
        elif char in "bmp":
            target = 0.05
        elif char in " ,.!?":
            target = 0.0
        else:
            target = random.uniform(0.35, 0.75)

        self.current_viseme += (target - self.current_viseme) * 0.65

    def update_animation(self):
        self.phase += 0.085 if self.is_speaking else 0.035

        self.eye_offset_x += (self.target_eye_x - self.eye_offset_x) * 0.1
        self.eye_offset_y += (self.target_eye_y - self.eye_offset_y) * 0.1

        if self.is_blinking:
            self.blink_progress -= 0.3
            if self.blink_progress <= 0.05:
                self.blink_progress = 0.05
                self.is_blinking = False
        elif self.blink_progress < 1.0:
            self.blink_progress = min(1.0, self.blink_progress + 0.2)

        if not self.is_speaking:
            self.current_viseme += (0.0 - self.current_viseme) * 0.2

        for star in self.stars:
            star['alpha'] += math.sin(self.phase * star['speed'] * 10) * 0.012
            star['alpha'] = max(0.2, min(1.0, star['alpha']))

        self.update()

    def draw_radiant_plasma_ring(self, painter, cx, cy, base_radius, amp, freq, phase_shift, color, width):
        path = QPainterPath()
        points = 140
        for i in range(points + 1):
            angle = (i / points) * 2 * math.pi
            wave = (math.sin(angle * freq + self.phase + phase_shift) * amp +
                    math.cos(angle * (freq - 1) - self.phase * 0.7) * (amp * 0.55) +
                    math.sin(angle * 2 + self.phase * 1.4) * (amp * 0.25))
            r = base_radius + wave
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
        
        # Radiant blooming layers for full glowing effect
        for glow_w, alpha in [(width * 3.8, 25), (width * 2.2, 65), (width, color.alpha())]:
            glow_color = QColor(color.red(), color.green(), color.blue(), alpha)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            pen = QPen(glow_color, glow_w)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.drawPath(path)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        w = self.width()
        h = self.height()
        cx = w / 2
        cy = h / 2

        # 1. Deep Space Background with Central Glow
        painter.fillRect(self.rect(), QColor(2, 2, 8))

        space_bg = QRadialGradient(QPointF(cx, cy), max(w, h) * 0.8)
        space_bg.setColorAt(0.0, QColor(45, 18, 110, 180))
        space_bg.setColorAt(0.5, QColor(15, 6, 50, 100))
        space_bg.setColorAt(1.0, QColor(2, 2, 8, 0))
        painter.setBrush(QBrush(space_bg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRect(self.rect())

        # 2. Twinkling Stars
        for star in self.stars:
            sx = star['x'] * w
            sy = star['y'] * h
            alpha_val = int(star['alpha'] * 255)
            painter.setBrush(QBrush(QColor(255, 255, 255, alpha_val)))
            painter.drawEllipse(QPointF(sx, sy), star['size'], star['size'])

        base_r = min(cx, cy) * 0.48

        # 3. Full Radiant Ambient Bloom
        ambient_bloom = QRadialGradient(QPointF(cx, cy), base_r * 2.4)
        ambient_bloom.setColorAt(0.0, QColor(100, 50, 240, 130))
        ambient_bloom.setColorAt(0.4, QColor(60, 25, 160, 90))
        ambient_bloom.setColorAt(0.8, QColor(20, 8, 80, 40))
        ambient_bloom.setColorAt(1.0, QColor(2, 2, 8, 0))
        painter.setBrush(QBrush(ambient_bloom))
        painter.drawEllipse(QPointF(cx, cy), base_r * 2.4, base_r * 2.4)

        # 4. Swirling Plasma Rings (Exact matching proportions to your reference image)
        boost = 6 if self.is_speaking else 0
        self.draw_radiant_plasma_ring(painter, cx, cy, base_r * 1.25, 8 + boost, 3, 0.0, QColor(80, 120, 255, 210), 7)
        self.draw_radiant_plasma_ring(painter, cx, cy, base_r * 1.15, 6 + boost, 4, 1.3, QColor(180, 80, 255, 220), 5)
        self.draw_radiant_plasma_ring(painter, cx, cy, base_r * 1.07, 5 + boost, 5, 2.6, QColor(110, 220, 255, 230), 4)
        self.draw_radiant_plasma_ring(painter, cx, cy, base_r * 1.00, 4 + boost, 3, 4.0, QColor(255, 220, 255, 245), 3)

        # 5. Inner Dark Core Sphere (Matched exact face size ratio)
        core_r = base_r * 0.88
        core_grad = QRadialGradient(QPointF(cx - core_r * 0.12, cy - core_r * 0.12), core_r * 1.2)
        core_grad.setColorAt(0.0, QColor(14, 8, 38))
        core_grad.setColorAt(0.75, QColor(5, 3, 16))
        core_grad.setColorAt(1.0, QColor(1, 1, 6))
        
        painter.setBrush(QBrush(core_grad))
        painter.setPen(QPen(QColor(150, 100, 255, 140), 2))
        painter.drawEllipse(QPointF(cx, cy), core_r, core_r)

        # 6. Perfectly Matched Eye Size & Spacing (Exact proportion to reference)
        eye_spacing = core_r * 0.32
        eye_r = core_r * 0.135
        eye_y = cy - core_r * 0.05 + self.eye_offset_y
        eye_h = max(2.0, eye_r * self.blink_progress)

        # Eye Soft Glow
        painter.setBrush(QBrush(QColor(200, 210, 255, 100)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx - eye_spacing + self.eye_offset_x, eye_y), eye_r * 1.4, eye_h * 1.4)
        painter.drawEllipse(QPointF(cx + eye_spacing + self.eye_offset_x, eye_y), eye_r * 1.4, eye_h * 1.4)

        # Solid White Eyes
        painter.setBrush(QBrush(QColor(255, 255, 255)))
        painter.drawEllipse(QPointF(cx - eye_spacing + self.eye_offset_x, eye_y), eye_r, eye_h)
        painter.drawEllipse(QPointF(cx + eye_spacing + self.eye_offset_x, eye_y), eye_r, eye_h)

        # 7. Perfectly Matched Cute Lips / Mouth Size & Lip-Sync
        mouth_x = cx + self.eye_offset_x * 0.5
        mouth_y = cy + core_r * 0.32 + self.eye_offset_y * 0.5
        mouth_w = core_r * 0.135

        if self.current_viseme < 0.15:
            # Cute compact smile arc
            painter.setPen(QPen(QColor(255, 255, 255), 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            smile_rect = QRectF(mouth_x - mouth_w / 2, mouth_y - mouth_w * 0.3, mouth_w, mouth_w * 0.55)
            painter.drawArc(smile_rect, 195 * 16, 150 * 16)
        else:
            # Active glowing mouth for lip-sync
            open_h = mouth_w * (0.25 + self.current_viseme * 0.5)
            painter.setBrush(QBrush(QColor(255, 150, 215, 220)))
            painter.setPen(QPen(QColor(255, 255, 255), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawEllipse(QPointF(mouth_x, mouth_y), mouth_w * (0.35 + self.current_viseme * 0.1), open_h * 0.5)

class PerfectAppWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AURA - Proportional Full Glow Edition")
        self.resize(520, 640)
        self.setStyleSheet("background-color: #020208;")

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 20)

        self.avatar = PerfectProportionAuraAvatar()
        layout.addWidget(self.avatar, stretch=1)

        self.text_input = QTextEdit()
        self.text_input.setFixedHeight(60)
        self.text_input.setText("AURA interface fully synchronized and glowing.")
        self.text_input.setStyleSheet("""
            background-color: #0d0a26;
            color: #e5deff;
            border: 1px solid #7545ff;
            border-radius: 8px;
            padding: 8px;
            font-size: 13px;
        """)
        layout.addWidget(self.text_input)

        self.btn = QPushButton("✨ Speak with Exact Proportions & Full Glow")
        self.btn.setStyleSheet("""
            QPushButton {
                background-color: #6338ff; 
                color: #ffffff; 
                border: 1px solid #a282ff; 
                border-radius: 10px;
                padding: 11px; 
                font-size: 14px; 
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7347ff;
            }
        """)
        self.btn.clicked.connect(self.trigger_speech)
        layout.addWidget(self.btn)

        self.setCentralWidget(central)

    def trigger_speech(self):
        text = self.text_input.toPlainText()
        self.avatar.speak_text(text)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = PerfectAppWindow()
    win.show()
    sys.exit(app.exec())