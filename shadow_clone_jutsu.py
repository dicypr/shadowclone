"""
╔══════════════════════════════════════════════════════════╗
║          🍥  SHADOW CLONE JUTSU  🍥                      ║
║     Real-time multi-clone camera effect in Python        ║
║                                                          ║
║  Controls:                                               ║
║    1-6  →  Set number of clones (1–6)                   ║
║    S    →  Cycle shadow/ghost styles                    ║
║    T    →  Toggle chakra trail effect                   ║
║    F    →  Toggle flip mirror mode                      ║
║    H    →  Show/hide HUD                                ║
║    R    →  Record 5-second clip (saves to MP4)          ║
║    ESC  →  Quit                                         ║
╚══════════════════════════════════════════════════════════╝

Requirements: pip install opencv-python numpy
"""

import cv2
import numpy as np
import time
import sys
from collections import deque

# ── CONFIGURATION ────────────────────────────────────────
WIN_TITLE   = "🍥 Shadow Clone Jutsu"
NUM_CLONES  = 3       # starting clone count
FRAME_DELAY = 6       # trail ghost: frames to lag behind
MAX_TRAIL   = 25      # max frames in buffer

# Naruto orange/black palette
ORANGE  = (0, 140, 255)   # BGR
YELLOW  = (0, 220, 255)
CYAN    = (255, 220, 0)
WHITE   = (255, 255, 255)
BLACK   = (0, 0, 0)
RED     = (0, 0, 220)

STYLES = ["ghost", "tinted_orange", "tinted_blue", "edges", "inverted"]


def blend_clone(base, clone_img, x_off, y_off, alpha, style, flip_mode):
    """Paste one clone onto the canvas at an offset with an effect style."""
    h, w = base.shape[:2]
    ch, cw = clone_img.shape[:2]

    src = clone_img.copy()

    if flip_mode:
        src = cv2.flip(src, 1)

    if style == "tinted_orange":
        tint = np.zeros_like(src)
        tint[:, :] = (0, 80, 200)
        src = cv2.addWeighted(src, 0.7, tint, 0.3, 0)
    elif style == "tinted_blue":
        tint = np.zeros_like(src)
        tint[:, :] = (200, 50, 0)
        src = cv2.addWeighted(src, 0.7, tint, 0.3, 0)
    elif style == "edges":
        gray = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 60, 150)
        edges_col = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
        src = cv2.addWeighted(src, 0.4, edges_col, 0.6, 0)
    elif style == "inverted":
        src = cv2.bitwise_not(src)

    # Resize clone to fit canvas quadrant if needed
    scale = min(h / ch, w / cw)
    nsrc  = cv2.resize(src, (int(cw * scale), int(ch * scale)))
    nch, ncw = nsrc.shape[:2]

    # Clamp offsets
    x1 = max(0, min(x_off, w - ncw))
    y1 = max(0, min(y_off, h - nch))
    x2, y2 = x1 + ncw, y1 + nch

    roi  = base[y1:y2, x1:x2]
    cv2.addWeighted(nsrc, alpha, roi, 1 - alpha, 0, roi)
    base[y1:y2, x1:x2] = roi


def layout_positions(num_clones, canvas_w, canvas_h, clone_w, clone_h):
    """Compute (x, y) grid positions for each clone on the canvas."""
    cols = int(np.ceil(np.sqrt(num_clones + 1)))
    rows = int(np.ceil((num_clones + 1) / cols))
    cell_w = canvas_w // cols
    cell_h = canvas_h // rows
    positions = []
    for i in range(num_clones + 1):
        col = i % cols
        row = i // cols
        x = col * cell_w + (cell_w - clone_w) // 2
        y = row * cell_h + (cell_h - clone_h) // 2
        positions.append((x, y))
    return positions


def draw_hud(canvas, num_clones, style, trail, flip, fps, recording, rec_time):
    h, w = canvas.shape[:2]
    # Semi-transparent dark bar at bottom
    overlay = canvas.copy()
    cv2.rectangle(overlay, (0, h - 70), (w, h), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.65, canvas, 0.35, 0, canvas)

    # Naruto orange divider line
    cv2.line(canvas, (0, h - 70), (w, h - 70), ORANGE, 2)

    info = (f"  CLONES: {num_clones}   STYLE: {style.upper()}"
            f"   TRAIL: {'ON' if trail else 'OFF'}"
            f"   FLIP: {'ON' if flip else 'OFF'}"
            f"   FPS: {fps:.0f}")
    cv2.putText(canvas, info, (10, h - 44), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, ORANGE, 1, cv2.LINE_AA)
    cv2.putText(canvas, "1-6:clones  S:style  T:trail  F:flip  R:rec  H:hud  ESC:quit",
                (10, h - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1, cv2.LINE_AA)

    # Title
    overlay2 = canvas.copy()
    cv2.rectangle(overlay2, (0, 0), (340, 40), (0, 0, 0), -1)
    cv2.addWeighted(overlay2, 0.55, canvas, 0.45, 0, canvas)
    cv2.putText(canvas, "KAGE BUNSHIN NO JUTSU", (10, 28),
                cv2.FONT_HERSHEY_TRIPLEX, 0.7, ORANGE, 1, cv2.LINE_AA)

    # Recording indicator
    if recording:
        elapsed = time.time() - rec_time
        remaining = max(0, 5 - elapsed)
        cv2.circle(canvas, (w - 30, 25), 10, RED, -1)
        cv2.putText(canvas, f"REC {remaining:.1f}s", (w - 100, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, RED, 2, cv2.LINE_AA)


def chakra_aura(canvas):
    """Draw a pulsing orange chakra glow border."""
    h, w = canvas.shape[:2]
    t = (time.time() * 3) % (2 * np.pi)
    alpha = 0.3 + 0.2 * np.sin(t)
    thickness = int(8 + 4 * np.sin(t))
    overlay = canvas.copy()
    cv2.rectangle(overlay, (0, 0), (w - 1, h - 1), ORANGE, thickness)
    cv2.addWeighted(overlay, alpha, canvas, 1 - alpha, 0, canvas)


def main():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌  Could not open webcam. Make sure a camera is connected.")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    frame_buffer = deque(maxlen=MAX_TRAIL)

    num_clones  = NUM_CLONES
    style_idx   = 0
    trail_on    = True
    flip_mode   = False
    hud_on      = True
    recording   = False
    rec_start   = 0
    video_writer = None
    out_path    = "shadow_clone_capture.mp4"

    prev_time   = time.time()
    fps         = 30.0

    cv2.namedWindow(WIN_TITLE, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WIN_TITLE, 960, 540)

    print("\n🍥 Shadow Clone Jutsu is ACTIVE! Focus the window, then press keys.\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("❌  Lost camera feed.")
            break

        frame = cv2.flip(frame, 1)   # mirror selfie view
        fh, fw = frame.shape[:2]
        frame_buffer.append(frame.copy())

        # Canvas = 2× wider (or larger to fit all clones)
        cols = int(np.ceil(np.sqrt(num_clones + 1)))
        rows = int(np.ceil((num_clones + 1) / cols))
        canvas_w = fw * cols
        canvas_h = fh * rows

        canvas = np.zeros((canvas_h, canvas_w, 3), dtype=np.uint8)

        # Build positions
        positions = layout_positions(num_clones, canvas_w, canvas_h, fw, fh)

        # Draw ORIGINAL at position 0
        ox, oy = positions[0]
        canvas[oy:oy + fh, ox:ox + fw] = frame

        # Draw CLONES
        current_style = STYLES[style_idx]
        for i in range(num_clones):
            # Pick a lagged ghost frame for the trail effect
            if trail_on:
                lag = min((i + 1) * FRAME_DELAY, len(frame_buffer) - 1)
                clone_src = frame_buffer[-(lag + 1)]
            else:
                clone_src = frame.copy()

            # Alpha fades with clone distance
            alpha = 0.75 - i * (0.45 / max(num_clones, 1))
            alpha = max(0.25, alpha)

            cx, cy = positions[i + 1]
            blend_clone(canvas, clone_src, cx, cy, alpha, current_style, flip_mode and (i % 2 == 0))

        # Separator lines between grid cells
        for c in range(1, cols):
            cv2.line(canvas, (c * fw, 0), (c * fw, canvas_h), (40, 40, 40), 1)
        for r in range(1, rows):
            cv2.line(canvas, (0, r * fh), (canvas_w, r * fh), (40, 40, 40), 1)

        # Chakra aura border
        chakra_aura(canvas)

        # FPS
        now = time.time()
        fps = 0.9 * fps + 0.1 * (1.0 / max(now - prev_time, 1e-6))
        prev_time = now

        # HUD
        if hud_on:
            draw_hud(canvas, num_clones, current_style, trail_on, flip_mode,
                     fps, recording, rec_start)

        # Recording
        if recording:
            if video_writer is None:
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                video_writer = cv2.VideoWriter(out_path, fourcc, 20,
                                               (canvas_w, canvas_h))
            video_writer.write(canvas)
            if time.time() - rec_start >= 5:
                recording = False
                video_writer.release()
                video_writer = None
                print(f"✅  Saved clip → {out_path}")

        # Display
        display = cv2.resize(canvas, (min(1280, canvas_w), min(720, canvas_h)))
        cv2.imshow(WIN_TITLE, display)

        # ── KEY HANDLING ─────────────────────────────
        key = cv2.waitKey(1) & 0xFF
        if key == 27:                        # ESC → quit
            break
        elif ord('1') <= key <= ord('6'):
            num_clones = key - ord('0')
            print(f"🍥  Clones: {num_clones}")
        elif key == ord('s') or key == ord('S'):
            style_idx = (style_idx + 1) % len(STYLES)
            print(f"🎨  Style: {STYLES[style_idx]}")
        elif key == ord('t') or key == ord('T'):
            trail_on = not trail_on
            print(f"👻  Trail: {'ON' if trail_on else 'OFF'}")
        elif key == ord('f') or key == ord('F'):
            flip_mode = not flip_mode
            print(f"↔️  Flip: {'ON' if flip_mode else 'OFF'}")
        elif key == ord('h') or key == ord('H'):
            hud_on = not hud_on
        elif key == ord('r') or key == ord('R'):
            if not recording:
                recording = True
                rec_start = time.time()
                video_writer = None
                print(f"🔴  Recording 5s → {out_path}")

    cap.release()
    if video_writer:
        video_writer.release()
    cv2.destroyAllWindows()
    print("\nBye! 🍥\n")


if __name__ == "__main__":
    main()
