FROM debian:trixie-slim
LABEL org.opencontainers.image.source="https://github.com/byte5ai/palaia-phone"
LABEL org.opencontainers.image.licenses="MIT"
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-venv ca-certificates dbus-daemon \
    pipewire pipewire-pulse wireplumber pulseaudio-utils \
    baresip-core libasound2-plugins tigervnc-standalone-server \
    x11-utils x11-xkb-utils openbox fonts-dejavu-core chromium firefox-esr \
    && apt-get clean
WORKDIR /app
COPY requirements.txt ./
RUN python3 -m venv /opt/phone && /opt/phone/bin/pip install --no-cache-dir \
    --require-hashes -r requirements.txt \
    && useradd --uid 10001 --home-dir /tmp/home --no-create-home phone
ENV PATH="/opt/phone/bin:${PATH}" PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp/home XDG_RUNTIME_DIR=/tmp/phone-runtime DISPLAY=:1 \
    PULSE_SERVER=unix:/tmp/phone-runtime/pulse/native
COPY server.py manifest.json ./
COPY phone/ phone/
COPY policies.json ./
# Firefox runs as the image user and silently ignores a policy it cannot read.
RUN install -D -m 644 policies.json /etc/firefox/policies/policies.json
USER 10001:10001
EXPOSE 8000 6080
HEALTHCHECK --interval=15s --timeout=8s --start-period=25s --retries=3 \
    CMD ["python", "-m", "phone.health"]
ENTRYPOINT ["sh", "-ec", "mkdir -p -m 700 \"$XDG_RUNTIME_DIR\" \"$HOME\" && exec dbus-run-session -- python -m phone.runtime"]
