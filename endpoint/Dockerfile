FROM python:3.12-slim

ENV TERM=xterm \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY requirements.txt /app/endpoint/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r endpoint/requirements.txt

# Apple login without Anisette: os-findmy-e is a separate program with its own Python environment.
# curl and 7z let it take Apple's library out of the iTunes installer (python endpoint/apple_login.py).
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl 7zip \
 && rm -rf /var/lib/apt/lists/*
COPY external /app/endpoint/external
RUN python -m venv /opt/coreadi \
 && /opt/coreadi/bin/pip install --no-cache-dir -r endpoint/external/requirements-coreadi.txt

# The endpoint is baked into the image; updates come as new images from GitHub Actions
COPY . /app/endpoint

# Fail the build, not the login, if the emulator does not start
RUN command -v 7z && command -v curl \
 && /opt/coreadi/bin/python endpoint/external/os-findmy-e/tools/machoadi/auth_probe.py --help > /dev/null \
 && /opt/coreadi/bin/python endpoint/external/os-findmy-e/tools/machoadi/resync.py --help > /dev/null

# data/ holds config.ini, the Apple auth token and google_secrets.json – mount it as a volume
VOLUME ["/app/endpoint/data"]
EXPOSE 6176
CMD ["python", "-u", "endpoint/mh_endpoint.py"]
