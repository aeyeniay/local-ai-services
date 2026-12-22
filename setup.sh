#!/bin/bash
# Creates the .env file and checks that Ollama and the models are available.

set -e

if [ -f ".env" ]; then
    backup=".env.backup.$(date +%Y%m%d_%H%M%S)"
    cp .env "$backup"
    echo "Existing .env saved as $backup"
fi

read -r -p "Ollama URL [http://127.0.0.1:11434]: " OLLAMA_URL
OLLAMA_URL=${OLLAMA_URL:-http://127.0.0.1:11434}
read -r -p "Text model [gemma3:27b]: " GEMMA_MODEL
GEMMA_MODEL=${GEMMA_MODEL:-gemma3:27b}
read -r -p "Vision model [qwen2.5vl:32b]: " QWEN_VL_MODEL
QWEN_VL_MODEL=${QWEN_VL_MODEL:-qwen2.5vl:32b}
read -r -p "Device for image generation, cuda or cpu [cuda]: " DEVICE
DEVICE=${DEVICE:-cuda}

cat > .env << ENVEOF
OLLAMA_BASE_URL=$OLLAMA_URL
GEMMA_MODEL=$GEMMA_MODEL
QWEN_VL_MODEL=$QWEN_VL_MODEL
IMGGEN_MODEL=stabilityai/sdxl-turbo
IMGGEN_PORT=8001
DEVICE=$DEVICE
ENVEOF
echo ".env created"

if MODELS=$(curl -sf "$OLLAMA_URL/api/tags"); then
    for model in "$GEMMA_MODEL" "$QWEN_VL_MODEL"; do
        if echo "$MODELS" | grep -qF "\"$model\""; then
            echo "OK       $model"
        else
            echo "MISSING  $model   (run: ollama pull $model)"
        fi
    done
else
    echo "Ollama does not answer at $OLLAMA_URL (run: ollama serve)"
fi

echo "Next step: docker compose up -d --build"
