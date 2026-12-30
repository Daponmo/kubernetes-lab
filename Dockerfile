FROM python:3.12-alpine
WORKDIR /app
COPY --chmod=0444 app.py .
USER 10001:10001
EXPOSE 8080
CMD ["python", "-B", "app.py"]
