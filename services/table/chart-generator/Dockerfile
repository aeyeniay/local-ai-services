FROM python:3.11-slim

WORKDIR /app

# System packages for the chart export
RUN apt-get update && apt-get install -y \
    curl \
    libglib2.0-0 \
    libx11-6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install the Python packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application
COPY app.py .

# Create the output folder
RUN mkdir -p /app/outputs

EXPOSE 8009

CMD ["python", "app.py"]
