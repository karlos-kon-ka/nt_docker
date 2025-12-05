FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia TODO desde la raíz del proyecto
COPY app/ /app/
COPY sistema/ /app/sistema/  # Copia desde raíz a /app/sistema

RUN mkdir -p /app/data /app/data/models /app/logs

EXPOSE 5000

CMD ["python", "servidor_ia_protegido.py"]