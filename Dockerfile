FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    DEEPFACE_BACKEND_ENGINE=onnx \
    DEEPFACE_HOME=/home/interviewai \
    XDG_CACHE_HOME=/home/interviewai/.cache \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    PORT=8080

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home interviewai

WORKDIR /app
COPY requirements.txt .
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.9.1+cpu \
    && pip install -r requirements.txt \
    && pip check

COPY --chown=interviewai:interviewai app.py config.py ./
COPY --chown=interviewai:interviewai detectors/ detectors/
COPY --chown=interviewai:interviewai utils/ utils/
COPY --chown=interviewai:interviewai static/ static/
COPY --chown=interviewai:interviewai templates/ templates/
RUN chown interviewai:interviewai /app
USER interviewai

# Fetch and validate the model weights before deploying, rather than on first use.
RUN python -c "from detectors import gaze, posture, speech; from deepface import DeepFace; DeepFace.build_model('Emotion', task='facial_attribute')"

EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn --workers 1 --threads 8 --bind 0.0.0.0:${PORT} --access-logfile - app:app"]
