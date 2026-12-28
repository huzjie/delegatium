FROM python:3.11-slim
WORKDIR /app
COPY . /app
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app
EXPOSE 8080
ENTRYPOINT ["python", "-m", "delegatium"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8080"]
