# Demo image: mock models + synthetic data, no keys needed. For real work run it locally (make up).
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY office ./office
RUN pip install --no-cache-dir -e .
COPY . .
ENV OFFICE_MOCK=1 OFFICE_DEMO=1 OFFICE_NO_DOTENV=1 OFFICE_HOST=0.0.0.0 \
    OFFICE_DB=memory/demo.db OFFICE_OUT=data/demo-out
# Public demo (Render): also set OFFICE_PUBLIC_DEMO=1 and OFFICE_PUBLIC_HOST=<your-service>.onrender.com; PORT is read
EXPOSE 8765
CMD ["python", "-m", "office", "serve"]
