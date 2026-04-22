import os
import queue
import threading
import time
import tkinter as tk

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision as mp_vision
import numpy as np

from attention_scorer import AttentionScorer
from eye_detector import EyeDetector
from payments import charge as stripe_charge
from pose_estimation import HeadPoseEstimator
from session import SessionConfig, SessionState
from utils import get_landmarks

_DIR      = os.path.dirname(__file__)
_SND_WARN = "/System/Library/Sounds/Basso.aiff"
_SND_CHRG = "/System/Library/Sounds/Funk.aiff"
_CHRG_SEC = 3.0


def _play(path: str):
    import subprocess
    subprocess.Popen(["afplay", path],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _scare():
    import subprocess
    subprocess.Popen(["say", "-v", "Fred", "Stay focused or pay the price"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ── Overlay window ────────────────────────────────────────────────────────────

class Overlay:
    def __init__(self, root: tk.Tk, config: SessionConfig, stop_event: threading.Event):
        self.config     = config
        self.stop_event = stop_event
        self._q         = queue.Queue()

        win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)

        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        win.geometry(f"{sw}x{sh}+0+0")
        win.configure(bg="#aa0000")

        canvas = tk.Canvas(win, bg="#aa0000", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        self._build(canvas, sw, sh)

        win.bind("<Escape>", lambda _: self._quit())
        win.bind("q",        lambda _: self._quit())
        win.bind("Q",        lambda _: self._quit())

        self._root   = root
        self._win    = win
        self._canvas = canvas

    def _build(self, c: tk.Canvas, w: int, h: int):
        cx, cy, r = w // 2, h // 3, int(min(w, h) * 0.10)

        # cranium
        c.create_oval(cx-r, cy-r-r//6, cx+r, cy+r-r//6,
                      fill="#e0e0e0", outline="")
        # jaw
        c.create_oval(cx-int(r*.7), cy+int(r*.15),
                      cx+int(r*.7), cy+int(r*.95),
                      fill="#e0e0e0", outline="")
        # eyes
        ey = cy - r // 4
        for dx in (-r // 3, r // 3):
            c.create_oval(cx+dx-r//5, ey-r//4,
                          cx+dx+r//5, ey+r//4,
                          fill="#1a0000", outline="")
        # nose
        c.create_polygon(cx, cy+r//6,
                         cx-r//8, cy+r//2,
                         cx+r//8, cy+r//2,
                         fill="#1a0000", outline="")
        # teeth
        tw = r // 5
        for i in range(4):
            tx = cx - r//2 + i*(tw+4) + 8
            c.create_rectangle(tx, cy+int(r*.5),
                                tx+tw, cy+int(r*.8),
                                fill="#1a0000", outline="")

        c.create_text(w//2, h//2 + 24,
                      text="STAY FOCUSED!",
                      font=("Helvetica", int(h * 0.07), "bold"),
                      fill="white")

        self._stats_id  = c.create_text(w//2, h - 36, text="",
                                        font=("Helvetica", 15), fill="#ffbbbb")
        self._charge_id = c.create_text(w//2, 52, text="",
                                        font=("Helvetica", 24, "bold"),
                                        fill="white")

    # called from detection thread — thread-safe
    def send(self, msg):
        self._q.put(msg)

    # called on main thread by after()
    def _poll(self):
        try:
            while True:
                msg  = self._q.get_nowait()
                kind = msg[0]
                if kind == "show":
                    self._update_stats(msg[1])
                    self._win.deiconify()
                    self._win.attributes("-topmost", True)
                    self._win.lift()
                    self._win.focus_force()
                elif kind == "hide":
                    self._win.withdraw()
                elif kind == "stats":
                    self._update_stats(msg[1])
                elif kind == "charge":
                    self._show_charge(msg[1])
                elif kind == "charge_ok":
                    self._show_charge_confirmed(msg[1])
                elif kind == "charge_fail":
                    self._show_charge_error(msg[1])
                elif kind == "stop":
                    self._root.quit()
                    return
        except queue.Empty:
            pass
        self._root.after(40, self._poll)

    def _update_stats(self, state: SessionState):
        free = max(0, state.config.free_limit - state.distraction_count)
        self._canvas.itemconfig(
            self._stats_id,
            text=(f"{state.config.name}   |   "
                  f"Distractions: {state.distraction_count}   |   "
                  f"Free left: {free}   |   "
                  f"Charged: ${state.total_charged:.2f}"))

    def _show_charge(self, amount: float):
        self._canvas.itemconfig(
            self._charge_id,
            text=f"CARD ****{self.config.card_last4}   CHARGED:  -${amount:.2f}")
        self._root.after(
            int(_CHRG_SEC * 1000),
            lambda: self._canvas.itemconfig(self._charge_id, text=""))

    def _show_charge_confirmed(self, amount: float):
        self._canvas.itemconfig(
            self._charge_id,
            text=f"✓ STRIPE CONFIRMED   CARD ****{self.config.card_last4}   -${amount:.2f}")
        self._root.after(
            int(_CHRG_SEC * 1000),
            lambda: self._canvas.itemconfig(self._charge_id, text=""))

    def _show_charge_error(self, err: str):
        self._canvas.itemconfig(
            self._charge_id,
            text=f"⚠ STRIPE ERROR: {err[:50]}")
        self._root.after(
            5000,
            lambda: self._canvas.itemconfig(self._charge_id, text=""))

    def _quit(self):
        self.stop_event.set()
        self._root.quit()

    def start_polling(self):
        self._poll()


# ── Stripe ────────────────────────────────────────────────────────────────────

def _do_stripe_charge(amount: float, name: str, overlay: "Overlay"):
    err = stripe_charge("", amount, name)
    if err:
        overlay.send(("charge_fail", err))
    else:
        overlay.send(("charge_ok", amount))


# ── Detection thread ──────────────────────────────────────────────────────────

def _detection_loop(config: SessionConfig,
                    overlay: Overlay,
                    stop: threading.Event,
                    result: list,
                    state: SessionState):
    model_path = os.path.join(_DIR, "face_landmarker.task")
    options = mp_vision.FaceLandmarkerOptions(
        base_options=mp_tasks.BaseOptions(model_asset_path=model_path),
        running_mode=mp_vision.RunningMode.VIDEO,
        num_faces=1,
        min_face_detection_confidence=0.5,
        min_face_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    detector  = mp_vision.FaceLandmarker.create_from_options(options)
    t0        = time.perf_counter()
    eye_det   = EyeDetector(show_processing=False)
    head_pose = HeadPoseEstimator(show_axis=False)
    t_now     = time.perf_counter()
    scorer    = AttentionScorer(
        t_now=t_now,
        ear_thresh=config.ear_thresh,
        gaze_thresh=config.gaze_thresh,
        roll_thresh=config.roll_thresh,
        pitch_thresh=config.pitch_thresh,
        yaw_thresh=config.yaw_thresh,
        ear_time_thresh=config.ear_time_thresh,
        gaze_time_thresh=config.gaze_time_thresh,
        pose_time_thresh=config.pose_time_thresh,
    )
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Cannot open camera. "
              "System Settings → Privacy & Security → Camera → enable Terminal")
        overlay.send(("stop",))
        detector.close()
        return

    print(f"FocusGuard active for {config.name}. Press Esc on the overlay to stop.\n")
    was_distracted = False
    no_face_frames = 0
    _NO_FACE_TOLERANCE = 10

    while not stop.is_set():
        t_now = time.perf_counter()
        ret, frame = cap.read()
        if not ret:
            break

        frame      = cv2.flip(frame, 2)
        frame_size = frame.shape[1], frame.shape[0]
        gray       = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray3      = np.concatenate([gray[:, :, np.newaxis]] * 3, axis=2)

        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=gray3)
        ts_ms  = int((t_now - t0) * 1000)
        det    = detector.detect_for_video(mp_img, ts_ms)
        lms    = det.face_landmarks if det.face_landmarks else None

        is_distracted = False
        if lms:
            no_face_frames = 0
            landmarks = get_landmarks(lms)
            ear  = eye_det.get_EAR(landmarks=landmarks)
            gaze = eye_det.get_Gaze_Score(
                frame=gray3, landmarks=landmarks, frame_size=frame_size)
            _, roll, pitch, yaw = head_pose.get_pose(
                frame=frame, landmarks=landmarks, frame_size=frame_size)
            asleep, looking_away, distracted = scorer.eval_scores(
                t_now=t_now, ear_score=ear, gaze_score=gaze,
                head_roll=roll, head_pitch=pitch, head_yaw=yaw)
            is_distracted = asleep or looking_away or distracted
        else:
            no_face_frames += 1
            if no_face_frames <= _NO_FACE_TOLERANCE:
                is_distracted = was_distracted  # keep state during brief face loss

        charged, new_event = state.update(is_distracted)
        if new_event:
            _play(_SND_WARN)
        if charged is not None:
            _play(_SND_CHRG)
            overlay.send(("charge", charged))
            threading.Thread(
                target=_do_stripe_charge,
                args=(charged, config.name, overlay),
                daemon=True,
            ).start()

        # Send show/hide only on state change to avoid queue flood
        if is_distracted and not was_distracted:
            _scare()
            overlay.send(("show", state))
        elif not is_distracted and was_distracted:
            overlay.send(("hide",))
        elif is_distracted:
            overlay.send(("stats", state))

        was_distracted = is_distracted

    cap.release()
    detector.close()
    result.append(state)
    overlay.send(("stop",))


# ── Control panel ─────────────────────────────────────────────────────────────

class ControlPanel:
    def __init__(self, root: tk.Tk, config: SessionConfig,
                 stop_event: threading.Event,
                 state: SessionState, start_time: float):
        self._stop       = stop_event
        self._root       = root
        self._state      = state
        self._start_time = start_time

        win = tk.Toplevel(root)
        win.title("FocusGuard")
        win.configure(bg="#0d0d0d")
        win.resizable(False, False)
        win.attributes("-topmost", True)
        win.protocol("WM_DELETE_WINDOW", self._quit)
        self._win = win

        tk.Label(win, text=f"💀  {config.name}",
                 bg="#0d0d0d", fg="#cc2200",
                 font=("Helvetica", 13, "bold")).pack(padx=24, pady=(14, 6))

        sep = tk.Frame(win, bg="#2a2a2a", height=1)
        sep.pack(fill="x", padx=16)

        stats = tk.Frame(win, bg="#0d0d0d")
        stats.pack(padx=24, pady=12, fill="x")

        def stat_row(label):
            row = tk.Frame(stats, bg="#0d0d0d")
            row.pack(fill="x", pady=2)
            tk.Label(row, text=label, bg="#0d0d0d", fg="#666666",
                     font=("Helvetica", 10), anchor="w").pack(side="left")
            val = tk.Label(row, text="—", bg="#0d0d0d", fg="#ffffff",
                           font=("Helvetica", 10, "bold"), anchor="e")
            val.pack(side="right")
            return val

        self._lbl_time    = stat_row("Time")
        self._lbl_distr   = stat_row("Distractions")
        self._lbl_charged = stat_row("Charged")

        sep2 = tk.Frame(win, bg="#2a2a2a", height=1)
        sep2.pack(fill="x", padx=16)

        tk.Button(
            win, text="■  Stop Session", command=self._quit,
            bg="#cc2200", fg="white", font=("Helvetica", 11, "bold"),
            relief="flat", padx=16, pady=8, cursor="hand2",
            activebackground="#ff3300", activeforeground="white",
        ).pack(padx=20, pady=14)

        self._poll()

    def _poll(self):
        elapsed = int(time.perf_counter() - self._start_time)
        m, s = divmod(elapsed, 60)
        self._lbl_time.config(text=f"{m:02d}:{s:02d}")

        count = self._state.distraction_count
        free  = self._state.config.free_limit
        self._lbl_distr.config(
            text=f"{count}",
            fg="#cc2200" if count > free else "#ffffff",
        )

        charged = self._state.total_charged
        self._lbl_charged.config(
            text=f"${charged:.2f}",
            fg="#cc2200" if charged > 0 else "#44cc88",
        )

        if not self._stop.is_set():
            self._win.after(500, self._poll)

    def _quit(self):
        self._stop.set()
        self._root.quit()


# ── Entry point ───────────────────────────────────────────────────────────────

def run_monitor(config: SessionConfig):
    stop       = threading.Event()
    result     = []
    state      = SessionState(config=config)
    start_time = time.perf_counter()

    root = tk.Tk()
    root.withdraw()

    ov    = Overlay(root, config, stop)
    panel = ControlPanel(root, config, stop, state, start_time)

    det_thread = threading.Thread(
        target=_detection_loop, args=(config, ov, stop, result, state), daemon=True
    )
    det_thread.start()

    ov.start_polling()
    root.mainloop()

    stop.set()
    det_thread.join(timeout=3.0)
    root.destroy()
    return result[0] if result else None
