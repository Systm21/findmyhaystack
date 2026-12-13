FROM python:3.12-slim

ENV TERM=xterm \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY requirements.txt /app/endpoint/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r endpoint/requirements.txt

# The endpoint is baked into the image; updates come as new images from GitHub Actions
COPY . /app/endpoint

# data/ holds config.ini, the Apple auth token and google_secrets.json – mount it as a volume
VOLUME ["/app/endpoint/data"]
EXPOSE 6176
CMD ["python", "-u", "endpoint/mh_endpoint.py"]
