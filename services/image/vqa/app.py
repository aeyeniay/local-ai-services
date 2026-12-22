from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import os
import base64
from PIL import Image
import io
import uuid
import json
from datetime import datetime

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Ollama settings
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
MODEL_NAME = os.getenv("MODEL_NAME", "qwen2.5vl:32b")

# Sessions are stored as files
SESSIONS_DIR = "/app/sessions"

def get_session_file(session_id):
    """Return the path of the session file"""
    return os.path.join(SESSIONS_DIR, f"{os.path.basename(session_id)}.json")

def create_session(image_base64, image_size):
    """Create a new session"""
    session_id = str(uuid.uuid4())
    session_data = {
        "session_id": session_id,
        "image_base64": image_base64,
        "image_size": image_size,
        "created_at": datetime.now().isoformat(),
        "questions": []
    }
    
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    with open(get_session_file(session_id), 'w') as f:
        json.dump(session_data, f)
    
    return session_id

def get_session(session_id):
    """Read the session data"""
    try:
        with open(get_session_file(session_id), 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return None

def update_session(session_id, question, answer):
    """Add a question and its answer to the session"""
    session_data = get_session(session_id)
    if session_data:
        session_data["questions"].append({
            "question": question,
            "answer": answer,
            "timestamp": datetime.now().isoformat()
        })
        with open(get_session_file(session_id), 'w') as f:
            json.dump(session_data, f)

@app.route('/health', methods=['GET'])
def health():
    try:
        # Check that the Ollama service is running
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags")
        if response.status_code == 200:
            return jsonify({
                "status": "healthy", 
                "ollama": "connected",
                "model": MODEL_NAME
            })
        else:
            return jsonify({
                "status": "unhealthy", 
                "ollama": "disconnected",
                "model": MODEL_NAME
            }), 503
    except Exception as e:
        return jsonify({
            "status": "unhealthy", 
            "ollama": "error",
            "error": str(e)
        }), 503

@app.route('/upload', methods=['POST'])
def upload_image():
    """Upload an image and create a session"""
    try:
        image_file = request.files.get('image')
        
        if not image_file:
            return jsonify({"error": "Image is required"}), 400
        
        # Open the image with PIL and check the format
        image_bytes = image_file.read()
        image = Image.open(io.BytesIO(image_bytes))
        
        # Convert transparent PNGs to RGB (needed for JPEG)
        if image.mode in ('RGBA', 'LA', 'P'):
            # White background
            background = Image.new('RGB', image.size, (255, 255, 255))
            # Use the alpha channel when there is one
            if image.mode == 'P':
                image = image.convert('RGBA')
            if 'A' in image.mode:
                background.paste(image, mask=image.split()[-1])  # alpha channel as mask
            else:
                background.paste(image)
            image = background
        elif image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Encode as JPEG in base64 (smaller)
        img_buffer = io.BytesIO()
        image.save(img_buffer, format='JPEG', quality=85, optimize=True)
        image_base64 = base64.b64encode(img_buffer.getvalue()).decode('utf-8')
        
        # Create the session
        session_id = create_session(image_base64, f"{image.size[0]}x{image.size[1]}")
        
        return jsonify({
            "status": "success",
            "message": "Image uploaded successfully. You can now ask questions about this image.",
            "session_id": session_id,
            "image_size": f"{image.size[0]}x{image.size[1]}"
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/ask', methods=['POST'])
def ask_question():
    """Ask a question about the image of the session"""
    try:
        # Read the form data
        question = request.form.get('question', '')
        session_id = request.form.get('session_id', '')
        
        if not question:
            return jsonify({"error": "Question is required"}), 400
        
        if not session_id:
            return jsonify({"error": "Session ID is required"}), 400
        
        # Read the image from the session
        session_data = get_session(session_id)
        if not session_data:
            return jsonify({"error": "Session not found. Please upload an image first using /upload endpoint."}), 400
        
        image_base64 = session_data.get('image_base64')
        if not image_base64:
            return jsonify({"error": "No image in session. Please upload an image first."}), 400
        
        # Prepare the prompt
        optimized_prompt = f"""Answer this question about the image: "{question}"

Please:
- Answer in the language of the question
- Do not add unnecessary formatting
- Be direct and clear
- Use the details you see in the image"""
        
        # Send the request to the Ollama API
        payload = {
            "model": MODEL_NAME,
            "prompt": optimized_prompt,
            "images": [image_base64],
            "stream": False
        }
        
        response = requests.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload)
        
        if response.status_code == 200:
            result = response.json()
            answer = result.get('response', 'No answer received')
            
            # Add the question and answer to the session
            update_session(session_id, question, answer)
            
            return jsonify({
                "session_id": session_id,
                "question": question,
                "answer": answer,
                "model": MODEL_NAME,
                "has_image": True
            })
        else:
            return jsonify({"error": f"Ollama API error: {response.status_code}"}), 500
            
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/clear', methods=['POST'])
def clear_session():
    """Clear the session (delete its file)"""
    try:
        session_id = request.form.get('session_id', '')
        if not session_id:
            return jsonify({"error": "Session ID is required"}), 400
        
        session_file = get_session_file(session_id)
        if os.path.exists(session_file):
            os.remove(session_file)
            return jsonify({
                "status": "success",
                "message": "Session cleared. Image and conversation history removed."
            })
        else:
            return jsonify({"error": "Session not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/status', methods=['GET'])
def session_status():
    """Check the state of the session"""
    session_id = request.args.get('session_id', '')
    if not session_id:
        return jsonify({
            "error": "Session ID is required",
            "model": MODEL_NAME
        }), 400
    
    session_data = get_session(session_id)
    if session_data:
        return jsonify({
            "session_id": session_id,
            "has_image": True,
            "image_size": session_data.get('image_size'),
            "questions_count": len(session_data.get('questions', [])),
            "created_at": session_data.get('created_at'),
            "model": MODEL_NAME,
            "message": "Image is loaded and ready for questions."
        })
    else:
        return jsonify({
            "session_id": session_id,
            "has_image": False,
            "model": MODEL_NAME,
            "message": "Session not found. Use /upload to upload an image."
        })

@app.route('/history', methods=['GET'])
def get_session_history():
    """Return the history of the session"""
    session_id = request.args.get('session_id', '')
    if not session_id:
        return jsonify({"error": "Session ID is required"}), 400
    
    session_data = get_session(session_id)
    if session_data:
        return jsonify({
            "session_id": session_id,
            "image_size": session_data.get('image_size'),
            "created_at": session_data.get('created_at'),
            "questions": session_data.get('questions', [])
        })
    else:
        return jsonify({"error": "Session not found"}), 404

@app.route('/', methods=['GET'])
def index():
    return jsonify({
        "service": "Visual Question Answering Service",
        "model": MODEL_NAME,
        "ollama_url": OLLAMA_BASE_URL,
        "endpoints": {
            "health": "/health",
            "upload": "/upload (POST with form data: image) - Upload image and create session",
            "ask": "/ask (POST with form data: question, session_id) - Ask question about session image",
            "status": "/status (GET with session_id) - Check session status",
            "history": "/history (GET with session_id) - Get conversation history",
            "clear": "/clear (POST with session_id) - Clear session and remove image"
        },
        "usage": "1. Upload image with /upload (get session_id), 2. Ask questions with /ask (use session_id), 3. Check history with /history, 4. Clear with /clear when done"
    })

if __name__ == '__main__':
    os.makedirs("/app/uploads", exist_ok=True)
    app.run(host='0.0.0.0', port=8002, debug=False)
