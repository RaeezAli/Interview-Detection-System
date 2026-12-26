# InterviewAI - AI Powered Interview Detection System

> An AI-powered tool that analyzes interview performance in real time using computer vision and speech recognition. Get deep insights into your eye contact, facial expressions, posture, speech pace, and confidence score.

---

## 🎯 Features

| Category                  | What We Detect                                            |
| ------------------------- | --------------------------------------------------------- |
| 👁 **Eye Contact**        | Gaze direction, iris tracking, eye contact percentage     |
| 😊 **Facial Expressions** | Emotion classification mapped to interview labels         |
| 🧍 **Posture**            | Slouching, leaning, shoulder alignment, head position     |
| 🎙 **Speech Pace**        | Words per minute, long pauses, pace classification        |
| 🔤 **Filler Words**       | Detection of 20+ common interview fillers with timestamps |
| 📊 **Confidence Score**   | Weighted aggregate score with performance labels          |

---

## 🛠 Tech Stack

- **Backend**: Python, Flask, Flask-SocketIO, threaded Gunicorn in production
- **Computer Vision**: OpenCV, MediaPipe (Face Mesh + Pose)
- **Emotion Detection**: DeepFace with ONNX Runtime
- **Speech AI**: OpenAI Whisper
- **Frontend**: HTML5, CSS3, JavaScript, Chart.js, Socket.IO client
- **Audio Extraction**: FFmpeg

---

## 🚀 Installation

### 1. Clone the Repository

```bash
git clone https://github.com/RaeezAli/Interview-Detection-System.git
cd Interview-Detection-System
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Use Python 3.12 for the project dependencies. Python 3.13 is not compatible
with the pinned NumPy 1.26.4 package.

### 3. Activate the Virtual Environment

**Windows:**

```bash
venv\Scripts\activate
```

**macOS/Linux:**

```bash
source venv/bin/activate
```

### 4. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 5. Install FFmpeg

FFmpeg is required for audio extraction from video files.

- **Download**: [https://ffmpeg.org/download.html](https://ffmpeg.org/download.html)
- After installation, ensure `ffmpeg` is on your system PATH.

### 6. Run the Application

```bash
python app.py
```

## Deploy

The Docker image installs Python 3.12, FFmpeg, CPU-only PyTorch, and the
required model weights. No OpenAI API key is needed: Whisper runs on the server.
The image supports Linux x86-64 and ARM64.

### Azure for Students

Sign up for [Azure for Students](https://azure.microsoft.com/en-us/free/students/)
with an eligible school email. Keep the student subscription and its spending
limit; do not switch to Pay-As-You-Go. Azure Container Apps has a monthly free
allowance on its [Consumption plan](https://azure.microsoft.com/en-us/pricing/details/container-apps/);
eligible usage beyond that allowance draws from the student credit.

GitHub Actions tests the `deploy/azure` branch and publishes the image to
`ghcr.io/raeezali/interview-detection-system:azure`. In GitHub's package
settings, make the image public if deploying it without registry credentials.
The image contains only source, dependencies, and model weights; Azure stores
the deployment secret separately.

Create an Azure Container App with **Consumption** compute, **1 vCPU / 2 GiB**,
**minimum 0** and **maximum 1** replicas. Use the GitHub image, external HTTP
ingress on container port **8080**, and leave insecure connections disabled.
Set `FLASK_ENV=production`, `SESSION_COOKIE_SECURE=true`, and set `SECRET_KEY`
from an Azure Container Apps secret. Disable Log Analytics if you don't need it.

The generated HTTPS URL works independently of your computer. When idle the
app can scale to zero, so the first visit may be slow. Verify `/healthz` and a
short video-to-report run before sharing the URL.

### Oracle Cloud Always Free

Use an Ubuntu ARM64 VM with the **Always Free-eligible** `VM.Standard.A1.Flex`
shape in your Oracle Cloud home region. Check that the VM, boot volume, and
network settings are within the [Always Free limits](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm).
Availability depends on regional capacity, and Oracle can reclaim idle VMs.

On the VM, install Docker Engine, clone the deployment branch, and build and
run the app as shown below. For a VM deployment, add
`--restart unless-stopped` to `docker run` and omit `--rm` so the app comes
back when the server restarts. Keep port 8080 on loopback; put the public
hostname or public IP behind an HTTPS reverse proxy before sharing the link.
Browser camera and microphone access require a secure context.

### Render

1. Push the deployment changes to your GitHub repository. In the [Render
   dashboard](https://dashboard.render.com/), choose **New → Blueprint**, then
   connect the repo and select the branch with the deployment changes.
2. Review the service and price before applying the Blueprint. It selects one
   **Standard** instance, a paid plan sized as a starting point for the ML
   workload. Render generates the session secret and serves the app over HTTPS.
3. When the service is live, open its URL and check that `/healthz` returns
   `{"status":"ok"}`. Upload a short sample video and verify its report; then
   record a short clip on the live page to check camera and microphone access.

### Docker on your own server

```bash
docker build -t interviewai .
docker run --rm -p 127.0.0.1:8080:8080 interviewai
```

This binds to localhost. For remote access, put it behind an HTTPS reverse
proxy that forwards WebSocket upgrades, set a new random `SECRET_KEY` on the
server, and set `SESSION_COOKIE_SECURE=true` on the container.

Keep one Gunicorn worker and one replica: jobs and reports are held in memory.
The service analyzes one video at a time. A restart loses in-flight work and
reports. The app has no user sign-in, so use it as a demo with non-sensitive
clips, or put it behind access control before accepting real interview videos.

## 📖 Usage

### 🎥 Live Interview Mode

1. Click **Live Interview** on the home page.
2. Allow browser access to your webcam.
3. Click **Start Interview** — the AI begins analyzing you in real time.
4. When done, click **End Interview**.
5. The system generates your full report automatically.

### 📁 Upload Video Mode

1. Click **Upload Video** on the home page.
2. Drag and drop (or browse) your recorded interview video.
3. Click **Analyze Video**.
4. Wait on the loading page — progress is shown in real time via Socket.IO.
5. Your full report opens automatically when analysis is complete.

---

## 📁 Project Structure

```
Interview-Detection-System/
├── app.py                    # Main Flask application
├── config.py                 # Configuration class (reads .env)
├── .env                      # Environment variables
├── requirements.txt          # Python dependencies
├── .gitignore                # Git ignored files
├── README.md                 # Project documentation
├── face_landmarker.task      # MediaPipe model file
│
├── detectors/                # AI Detection Modules
│   ├── gaze.py               # Eye contact & iris tracking (MediaPipe)
│   ├── emotion.py            # Facial expression analysis
│   ├── posture.py            # Body language analysis (MediaPipe Pose)
│   ├── speech.py             # Transcription & pace (Whisper)
│   └── confidence_score.py   # Weighted score + report generator
│
├── utils/                    # Utility functions
│   └── helpers.py            # Shared utilities (video, file, chart, color)
│
├── templates/                # HTML Templates (Refactored)
│   ├── index.html            # Landing page
│   ├── LiveVideo.html        # Live webcam interview
│   ├── RecordedVideo.html    # Video upload page
│   ├── loading.html          # Analysis progress page
│   └── report.html           # Final analytics dashboard
│
├── static/                   # Static Assets
│   ├── css/                  # Extracted Stylesheets
│   │   ├── style.css         # Main shared styles
│   │   ├── live.css          # Live interview styles
│   │   ├── upload.css        # Recorded video styles
│   │   ├── loading.css       # Loading page styles
│   │   └── report.css        # Report dashboard styles
│   ├── js/                   # Extracted Scripts
│   │   ├── live.js           # Live interview logic
│   │   ├── upload.js         # Recorded video logic
│   │   ├── loading.js        # Loading page logic
│   │   └── report.js         # Report dashboard logic
│   └── assets/               # Images and icons
│
└── uploads/                  # Temporary video/audio files
```

---

## ⚡ Performance Notes

- **GPU Acceleration**: MediaPipe and FER benefit from a CUDA-enabled GPU.
- **Whisper Model**: The `tiny` model is used by default. Adjust in code if needed for higher accuracy.
- **Refactored Assets**: All inline CSS and JS have been moved to the `static/` directory to improve maintainability and page load speeds.
