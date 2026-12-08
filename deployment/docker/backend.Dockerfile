FROM mcr.microsoft.com/playwright/python:v1.63.0-noble
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
COPY agents/requirements.txt agents/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt -r agents/requirements.txt
RUN playwright install chromium
COPY . .
# Demo-only: switch off the mock site's client-side login gate inside this image.
RUN sed -i "s/getItem('skynest_authenticated') !== 'true'/getItem('skynest_authenticated') === 'never'/" /app/mock_site/v1/*.html /app/mock_site/v2/*.html
WORKDIR /app/backend
EXPOSE 8001 8000
CMD ["sh", "-c", "python -m http.server 8000 --directory /app/mock_site & exec uvicorn main:app --host 0.0.0.0 --port 8001"]