FROM python:3.11-slim

WORKDIR /app

# Install the Python packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application
COPY app.py .

# Create the folders
RUN mkdir -p /app/uploads /app/outputs

EXPOSE 8003

CMD ["python", "app.py"]
