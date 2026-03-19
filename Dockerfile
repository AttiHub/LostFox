FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev curl nmap wkhtmltopdf \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/meridian

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /opt/meridian/logs /opt/meridian/uploads /opt/meridian/tmp/exports

EXPOSE 5000

ENV FLASK_APP=src.app
ENV PYTHONUNBUFFERED=1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--timeout", "120", "src.app:create_app()"]
