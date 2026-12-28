import time
from collections import deque

import cv2
from ultralytics import YOLO

# ---------- EDIT THESE ONLY IF YOUR SETUP CHANGES ----------
MODEL_PATH = r"C:\Users\Shaan\OneDrive\Desktop\SMART_PPE\runs\detect\train\weights\best.pt"
PERSON_MODEL_PATH = "yolov8n.pt"   # only used if your model has no person/human class
CAMERA_INDEX = 0
SERIAL_PORT = "COM6"   # ESP32 port in Windows Device Manager
BAUD_RATE = 115200     # must match Serial.begin(115200) on the ESP32
RESEND_SECONDS = 1.0   # re-send current status this often (keeps ESP32 in sync)

STARTUP_WAIT_SECONDS = 4
WINDOW_SECONDS = 6
YOLO_CONF = 0.009       # lets YOLO return weak candidate boxes
CONF_FLOOR = 0.12       # detections below this are ignored
OK_AVG = 0.14           # average of qualifying detections only (same for all items)
CHECK_EVERY_SECONDS = 0.5
MISSING_CONFIRM_SECONDS = 1.2  # quick live removal check after PPE was OK

# Per-item requirements inside the 6-second window
MIN_QUALIFYING_FRAMES_BY_CLASS = {
    "mask": 8,
    "Gloves": 8,
    "Vest": 8,
}
MIN_ACTIVE_SECOND_BINS_BY_CLASS = {
    "mask": 3,
    "Gloves": 3,
    "Vest": 3,
}

PERSON_CONF = 0.40          # confidence needed to count a human as present
HUMAN_LOST_SECONDS = 1.0    # human must be gone this long before NO_HUMAN is sent

REQUIRED_CLASSES = ("mask", "Gloves", "Vest")
ALIASES = {
    "mask": {"mask", "face_mask"},
    "Gloves": {"gloves", "glove", "safety_gloves"},
    "Vest": {"vest", "safety_vest", "reflective_vest", "jacket", "safety_jacket"},
}
PERSON_ALIASES = {"person", "human", "people"}
# ----------------------------------------------------------

_last_send_time = 0.0


def normalize_name(name):
    return str(name).strip().lower().replace("-", "_").replace(" ", "_")


def find_class_ids(names):
    items = names.items() if isinstance(names, dict) else enumerate(names)
    found = {}
    for class_id, class_name in items:
        normalized = normalize_name(class_name)
        for required, aliases in ALIASES.items():
            if normalized in {normalize_name(x) for x in aliases}:
                found[required] = int(class_id)
    missing = [name for name in REQUIRED_CLASSES if name not in found]
    if missing:
        available = names if isinstance(names, dict) else list(names)
        raise RuntimeError(
            f"Model is missing class(es): {missing}. Model classes are: {available}"
        )
    return found


def find_person_id(names):
    items = names.items() if isinstance(names, dict) else enumerate(names)
    for class_id, class_name in items:
        if normalize_name(class_name) in PERSON_ALIASES:
            return int(class_id)
    return None


def open_esp32():
    """Open the serial port without resetting the ESP32. Returns Serial or None."""
    try:
        import serial
        import serial.tools.list_ports
    except ImportError:
        print("=" * 60)
        print("ERROR: pyserial is not installed. Run:  pip install pyserial")
        print("=" * 60)
        return None

    try:
        ser = serial.Serial()
        ser.port = SERIAL_PORT
        ser.baudrate = BAUD_RATE
        ser.timeout = 0.05
        ser.write_timeout = 1
        ser.dtr = False   # stops auto-reset / boot-mode toggling on open
        ser.rts = False
        ser.open()
        time.sleep(2)             # let the ESP32 settle
        ser.reset_input_buffer()  # drop boot messages
        print(f"Connected to ESP32 on {SERIAL_PORT}.")
        ser.write(b"RESET\n")     # test message
        ser.flush()
        return ser
    except Exception as exc:
        print("=" * 60)
        print(f"ERROR: could not open {SERIAL_PORT}: {exc}")
        ports = [f"{p.device} ({p.description})" for p in serial.tools.list_ports.comports()]
        print("Ports Python can see:", ports if ports else "NONE")
        print("Fix: close Arduino IDE Serial Monitor / any program using the port,")
        print("     check the COM number in Device Manager, then run again.")
        print("=" * 60)
        return None


def read_replies(ser):
    """Print anything the ESP32 sends back (e.g. 'Got: PPE_OK')."""
    if ser is None:
        return
    try:
        while ser.in_waiting:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if line:
                print(f"ESP32 says: {line}")
    except Exception:
        pass


def send_status(ser, status, current_status):
    """Sends on change, and re-sends the same status every RESEND_SECONDS."""
    global _last_send_time
    if ser is None:
        return current_status
    now = time.monotonic()
    changed = status != current_status
    if not changed and now - _last_send_time < RESEND_SECONDS:
        return current_status
    try:
        ser.write((status + "\n").encode("utf-8"))
        ser.flush()
        _last_send_time = now
        if changed:
            print(f"Sent to ESP32: {status}")
        return status
    except Exception as exc:
        print(f"Serial write failed: {exc}")
        return current_status


def window_metrics(history, now):
    cutoff = now - WINDOW_SECONDS
    samples = [entry for entry in history if entry[0] >= cutoff]
    result = {}
    for cls in REQUIRED_CLASSES:
        min_frames = MIN_QUALIFYING_FRAMES_BY_CLASS[cls]
        min_bins = MIN_ACTIVE_SECOND_BINS_BY_CLASS[cls]
        qualifying = [(t, conf) for t, values in samples
                      if (conf := values[cls]) >= CONF_FLOOR]
        # Average among qualifying detections. Missing frames are handled separately
        # by the count and time-bin consistency requirements.
        avg = (sum(conf for _, conf in qualifying) / len(qualifying)) if qualifying else 0.0
        active_bins = {int(t - cutoff) for t, _ in qualifying}
        # Keep bins within the six-second window (0 through 5).
        active_bins = {b for b in active_bins if 0 <= b < WINDOW_SECONDS}
        count = len(qualifying)  # at most one score per class per video frame
        passed = (
            avg >= OK_AVG
            and count >= min_frames
            and len(active_bins) >= min_bins
        )
        result[cls] = {"avg": avg, "count": count, "bins": len(active_bins),
                       "min_bins": min_bins, "passed": passed}
    return result


def detect_human(frame, model, person_id, person_model):
    """Returns True if a human is visible in this frame."""
    detector = person_model if person_model is not None else model
    results = detector.predict(
        source=frame, conf=PERSON_CONF, imgsz=640, device="cpu",
        classes=[person_id], verbose=False,
    )
    boxes = results[0].boxes
    return boxes is not None and len(boxes) > 0


def main():
    model = YOLO(MODEL_PATH)
    class_ids = find_class_ids(model.names)
    print(f"Tracking classes: {class_ids}")

    # Human detection: use the model's own person class if present, else a COCO model.
    person_id = find_person_id(model.names)
    person_model = None
    if person_id is None:
        person_model = YOLO(PERSON_MODEL_PATH)
        person_id = 0  # COCO "person"
        print("No person/human class in your model - using COCO person detector.")

    ser = open_esp32()

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print("Camera not detected. Check CAMERA_INDEX or camera permissions.")
        if ser:
            ser.close()
        return

    start = time.monotonic()
    history = deque()
    last_seen = {name: None for name in REQUIRED_CLASSES}
    current_status = "UNKNOWN"
    last_check = start
    last_human_seen = None   # last time a human was detected
    human_since = None       # when the current human's 6-second window began
    print("Mask + gloves + vest detection started. Press Q to quit.")
    print("First 4 seconds: startup pause. Then: no human = outputs OFF; "
          "human detected = 6-second measurement, then PPE_OK / PPE_ALERT.")

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Could not read a camera frame.")
                break

            read_replies(ser)

            now = time.monotonic()
            elapsed = now - start
            frame_scores = {name: 0.0 for name in REQUIRED_CLASSES}

            if elapsed >= STARTUP_WAIT_SECONDS:
                # ---------- human presence ----------
                if detect_human(frame, model, person_id, person_model):
                    last_human_seen = now
                human_present = (
                    last_human_seen is not None
                    and now - last_human_seen <= HUMAN_LOST_SECONDS
                )

                if not human_present:
                    # No human: buzzer and red LED must be off. Reset everything.
                    human_since = None
                    history.clear()
                    last_seen = {name: None for name in REQUIRED_CLASSES}
                    current_status = send_status(ser, "NO_HUMAN", current_status)
                    cv2.putText(frame, "No human detected - outputs OFF", (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 180, 0), 2)
                else:
                    if human_since is None:
                        # Human just appeared: start a fresh 6-second window.
                        human_since = now
                        history.clear()
                        last_seen = {name: None for name in REQUIRED_CLASSES}

                    # ---------- PPE detection ----------
                    results = model.predict(
                        source=frame,
                        conf=YOLO_CONF,
                        imgsz=640,
                        device="cpu",
                        verbose=False,
                    )
                    result = results[0]
                    if result.boxes is not None:
                        for box in result.boxes:
                            class_id = int(box.cls[0].item())
                            confidence = float(box.conf[0].item())
                            for required, required_id in class_ids.items():
                                if class_id == required_id and confidence >= CONF_FLOOR:
                                    frame_scores[required] = max(frame_scores[required], confidence)
                                    last_seen[required] = now
                    history.append((now, frame_scores.copy()))
                    while history and history[0][0] < now - WINDOW_SECONDS:
                        history.popleft()

                    human_ready = (now - human_since) >= WINDOW_SECONDS

                    if human_ready:
                        # Update the full six-second rolling evaluation every 0.5 seconds.
                        if now - last_check >= CHECK_EVERY_SECONDS:
                            metrics = window_metrics(history, now)
                            all_pass = all(metrics[name]["passed"] for name in REQUIRED_CLASSES)

                            if all_pass:
                                current_status = send_status(ser, "PPE_OK", current_status)
                            else:
                                current_status = send_status(ser, "PPE_ALERT", current_status)
                            last_check = now

                        # Fast live removal check after the system has confirmed PPE_OK.
                        if current_status == "PPE_OK":
                            missing_now = any(
                                last_seen[name] is None or now - last_seen[name] > MISSING_CONFIRM_SECONDS
                                for name in REQUIRED_CLASSES
                            )
                            if missing_now:
                                current_status = send_status(ser, "PPE_ALERT", current_status)

                        # Display the current rolling-window metrics.
                        metrics = window_metrics(history, now)
                        y = 25
                        for name in REQUIRED_CLASSES:
                            m = metrics[name]
                            line = (f"{name}: avg={m['avg']:.2f}  frames={m['count']}  "
                                    f"sec={m['bins']}/{m['min_bins']}  "
                                    f"{'PASS' if m['passed'] else 'CHECK'}")
                            cv2.putText(frame, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                                        0.55, (0, 200, 0) if m["passed"] else (0, 0, 255), 2)
                            y += 26
                        cv2.putText(frame, f"Status: {current_status}", (10, y + 8),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                                    (0, 200, 0) if current_status == "PPE_OK" else (0, 0, 255), 2)
                    else:
                        remaining = max(0.0, WINDOW_SECONDS - (now - human_since))
                        cv2.putText(frame, f"Human detected - measuring: {remaining:.1f}s remaining",
                                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 180, 0), 2)
            else:
                cv2.putText(frame, f"Startup pause: {STARTUP_WAIT_SECONDS - elapsed:.1f}s remaining",
                            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 180, 0), 2)

            # show serial link state on the video
            link = "ESP32: CONNECTED" if ser is not None else "ESP32: NOT CONNECTED"
            cv2.putText(frame, link, (10, frame.shape[0] - 12), cv2.FONT_HERSHEY_SIMPLEX,
                        0.55, (0, 200, 0) if ser is not None else (0, 0, 255), 2)

            cv2.imshow("PPE Detection - Mask + Gloves + Vest", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        if ser is not None:
            try:
                ser.write(b"RESET\n")
                ser.flush()
                ser.close()
            except Exception:
                pass
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()