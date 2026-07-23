FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY . .
RUN chmod 0555 /app/entrypoint.sh \
    && addgroup --system pharmaiq \
    && adduser --system --ingroup pharmaiq pharmaiq \
    && chown -R pharmaiq:pharmaiq /app
USER pharmaiq
EXPOSE 8000
ENTRYPOINT ["/app/entrypoint.sh"]
