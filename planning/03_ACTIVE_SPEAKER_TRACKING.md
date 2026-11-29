# Engineering Plan 03 — Active Speaker Tracking (Pan & Scan)

> **Plan ID**: `PLAN-03`  
> **Status**: **In Development (Shot-Based Implementation Built)**  
> **Roadmap**: independent (section 3): following whoever speaks, clipping side (see [00_ROADMAP.md](00_ROADMAP.md)).
> **Target Modules**: [`studio/facecam.py`](file:///E:/YouTube/Automation/Clipper/studio/facecam.py), [`studio/render.py`](file:///E:/YouTube/Automation/Clipper/studio/render.py)  
> **Estimated Effort**: 5 Days  

---

## 1. Executive Summary & Goals

When converting horizontal 16:9 podcast and interview videos (e.g., Lex Fridman, Joe Rogan, Huberman Lab) into vertical 9:16 shorts, a static center-crop often cuts off the active speaker or awkwardly frames empty space between the host and the guest.

### Objectives:
1. Automatically detect all faces in the 16:9 video frame using OpenCV YuNet.
2. Correlate who is currently speaking using Voice Activity Detection (VAD) and mouth aspect ratio ($MAR$).
3. Dynamically shift the 9:16 vertical crop window using an **Exponential Moving Average (EMA) / Kalman filter** to create smooth, natural camera panning without jerky jumps.

---

## 2. Algorithmic Workflow

```mermaid
flowchart LR
    A["Raw 16:9 Video Frame"] --> B["Face Detection (OpenCV YuNet)"]
    B --> C["Extract Face Bounding Boxes<br/>(B1, B2, ... Bn)"]
    A --> D["Audio VAD & Mouth Motion"]
    C --> E{"Who is Speaking?"}
    D --> E
    E -->|Speaker A| F["Set Target Center X = Box A Center"]
    E -->|Speaker B| G["Set Target Center X = Box B Center"]
    F --> H["Exponential Moving Average Smoother<br/>Xt = alpha * Target + (1 - alpha) * Xt-1"]
    G --> H
    H --> I["Generate FFmpeg Crop Coordinates (X, Y, 1080, 1920)"]
    I --> J["Fluidly Panned 9:16 Vertical Video"]
```

---

## 3. Mathematical Model for Smooth Panning

To prevent disorienting camera movements when switching between speakers:

$$X_t = \alpha \cdot X_{\text{target}} + (1 - \alpha) \cdot X_{t-1}$$

Where:
- $X_{\text{target}}$ is the horizontal center of the active speaker's face.
- $X_{t-1}$ is the camera position in the previous frame.
- $\alpha \approx 0.06$ to $0.10$ provides cinematic camera acceleration and deceleration (ease-in / ease-out).
- When a speaker switch occurs, a minimum 1.5-second dwell threshold prevents the camera from bouncing back and forth on brief filler words ("uh-huh", "yeah").

---

## 4. Implementation Checklist

- [ ] **Step 1**: Add OpenCV YuNet lightweight face detection model (`face_detection_yunet_2023mar.onnx`) into `data/models/`.
- [ ] **Step 2**: Implement `track_active_speakers()` in `studio/facecam.py` returning an array of $(t, x_{\text{crop}})$ keyframes.
- [ ] **Step 3**: Compile trajectory into an FFmpeg `crop` filter expression (`crop=w=ih*9/16:h=ih:x='...':y=0`).
- [ ] **Step 4**: Add UI toggle `[x] Active Speaker Tracking (Pan & Scan)` to Job creation options.

---

## 5. Audit vs. Codebase Reality

- **Implemented**: YuNet ONNX model at `studio/models/face_detection_yunet_2023mar.onnx`, multi-speaker shot framing in `studio/split.py` (`full` / `split` / `fit` + `_alive()`), wired into `render.py` (`layout == "podcast"`) and `templates.py` (`b-podcast`), plus `facecam.py`.
- **Pending**: Audio VAD + Mouth Aspect Ratio ($MAR$) active-speaker selection, continuous EMA crop panning, and standalone job toggle.

## Local Enhancement Scope (Full Animated Series)

1. **Zero-Cost 16:9 $\to$ 9:16 Character Panning**: In `make_short()`, pan the 9:16 crop window directly to the speaking 3D character using `director.py` speaker `spans` and `spec3d` character X-coordinates (no extra face-detection pass needed on animated episodes).
2. **Audio VAD + $MAR$ for 2-Person Wide Shots**: Add Mouth Aspect Ratio + audio energy correlation in `split.py` to handle wide two-character shots cleanly.
3. **Smooth EMA Crop Panning on Stills**: Apply EMA horizontal panning between alternating speakers on `ken_burns` / `virtual_framing` scenes.
