#!/usr/bin/env python3
"""
Info Cards Service
Turns a text into short question and answer cards.
"""

import os
import json
import uuid
from typing import List, Dict, Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
import time

# FastAPI app
app = FastAPI(
    title="Info Cards Service",
    description="Creates info cards from a text",
    version="1.0.0"
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Environment variables
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
MODEL_NAME = os.getenv("MODEL_NAME", "gemma3:27b")
PORT = int(os.getenv("PORT", 8008))

# Pydantic models
class CardRequest(BaseModel):
    text: str
    num_cards: int = 5

class Card(BaseModel):
    id: int
    title: str
    content: str
    type: str

class CardResponse(BaseModel):
    success: bool
    cards: List[Card]
    metadata: Dict[str, Any]

# Ollama call
def call_ollama_for_cards(prompt: str) -> str:
    """Ask the language model for the cards"""
    try:
        url = f"{OLLAMA_BASE_URL}/api/generate"
        payload = {
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.7,
                "top_p": 0.9,
                "max_tokens": 2000
            }
        }
        
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        
        result = response.json()
        return result.get("response", "")
        
    except Exception as e:
        print(f"❌ Ollama error: {e}")
        raise HTTPException(status_code=500, detail=f"LLM error: {str(e)}")

def generate_cards_content(text: str, num_cards: int) -> List[Card]:
    """Create info cards from a text"""
    
    prompt = f"""
    Analyse the text and create {num_cards} info cards.

    Text: {text}

    For each card:
    1. Write a title or question (title): short, one sentence
    2. Write a short explanation or answer (content): AT MOST 2-3 SHORT SENTENCES (50-60 words)
    3. Think of a flashcard: the question on the front, a short answer on the back
    4. Keep it clear and leave out unnecessary detail
    5. Write in the language of the text

    Return JSON:
    {{
        "cards": [
            {{
                "id": 1,
                "title": "What is artificial intelligence?",
                "content": "Artificial intelligence lets computer systems imitate human thinking and learning.",
                "type": "question_answer"
            }}
        ]
    }}

    Return only the JSON, without any explanation.
    """
    
    start_time = time.time()
    response = call_ollama_for_cards(prompt)
    processing_time = time.time() - start_time
    
    try:
        # Parse the JSON
        if "```json" in response:
            json_start = response.find("```json") + 7
            json_end = response.find("```", json_start)
            json_str = response[json_start:json_end].strip()
        else:
            json_str = response.strip()
        
        data = json.loads(json_str)
        cards_data = data.get("cards", [])
        
        # Turn the data into Card objects
        cards = []
        for i, card_data in enumerate(cards_data[:num_cards], 1):
            card = Card(
                id=i,
                title=card_data.get("title", f"Card {i}"),
                content=card_data.get("content", ""),
                type=card_data.get("type", "definition")
            )
            cards.append(card)
        
        return cards, processing_time
        
    except json.JSONDecodeError as e:
        print(f"❌ JSON parse error: {e}")
        print(f"LLM Response: {response}")
        
        # Fallback: placeholder cards
        cards = []
        for i in range(1, min(num_cards + 1, 6)):
            card = Card(
                id=i,
                title=f"Info Card {i}",
                content="The model did not return a valid card.",
                type="definition"
            )
            cards.append(card)
        
        return cards, processing_time

# API Endpoints
@app.get("/health")
async def health_check():
    """Health check"""
    try:
        # Test the Ollama connection
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        ollama_status = "healthy" if response.status_code == 200 else "unhealthy"
    except:
        ollama_status = "unhealthy"
    
    return {
        "status": "healthy",
        "service": "info-cards",
        "ollama_status": ollama_status,
        "model": MODEL_NAME
    }

@app.post("/generate-cards", response_model=CardResponse)
async def generate_cards(request: CardRequest):
    """Create info cards"""
    try:
        if not request.text.strip():
            raise HTTPException(status_code=400, detail="The text is empty")
        
        if request.num_cards < 1 or request.num_cards > 20:
            raise HTTPException(status_code=400, detail="The number of cards must be between 1 and 20")
        
        print(f"🎯 Creating {request.num_cards} info cards")
        
        cards, processing_time = generate_cards_content(request.text, request.num_cards)
        
        return CardResponse(
            success=True,
            cards=cards,
            metadata={
                "total_cards": len(cards),
                "processing_time": round(processing_time, 2),
                "text_length": len(request.text),
                "model": MODEL_NAME
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Card generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def root():
    """Service information"""
    return {
        "service": "Info Cards Service",
        "version": "1.0.0",
        "endpoints": {
            "generate_cards": "POST /generate-cards",
            "health": "GET /health"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
