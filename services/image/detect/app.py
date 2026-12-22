from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os
import uuid
from PIL import Image
import io
import json
import requests
import base64

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Model settings
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
MODEL_NAME = os.getenv("MODEL_NAME", "gemma3:27b")
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.5"))

@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        "status": "healthy",
        "model": MODEL_NAME,
        "ollama_url": OLLAMA_BASE_URL,
        "confidence_threshold": CONFIDENCE_THRESHOLD
    })

@app.route('/detect', methods=['POST'])
def detect_objects():
    try:
        # Read the form data
        image_file = request.files.get('image')
        confidence = request.form.get('confidence', CONFIDENCE_THRESHOLD)
        
        if not image_file:
            return jsonify({"error": "Image is required"}), 400
        
        # Read the image
        image_bytes = image_file.read()
        image = Image.open(io.BytesIO(image_bytes))
        
        # Convert transparent PNGs to RGB on a white background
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
        
        # Encode the image as base64
        img_buffer = io.BytesIO()
        image.save(img_buffer, format='PNG')
        img_str = base64.b64encode(img_buffer.getvalue()).decode()
        
        # Prompt for the vision model
        prompt = """List the objects in this image.

For each object give:
- name (e.g. car, dog, person)
- location in the image (e.g. centre, left side, background)
- a short description in full sentences
- confidence (a number from 0 to 100)

JSON format:
{"objects":[{"name":"car","location":"centre","description":"A silver SUV with its boot open","confidence":95}]}

Return only the JSON:"""
        
        # Send the request to the Ollama API
        payload = {
            "model": MODEL_NAME,
            "prompt": prompt,
            "images": [img_str],
            "stream": False
        }
        
        response = requests.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload, timeout=120)
        
        if response.status_code != 200:
            return jsonify({"error": f"Ollama API error: {response.text}"}), 500
        
        # Read the answer of the model
        result = response.json()
        model_response = result.get('response', '')
        
        # Try to parse the JSON answer
        try:
            # Cut the JSON part out of the answer
            json_start = model_response.find('{')
            json_end = model_response.rfind('}') + 1
            
            if json_start != -1 and json_end != 0:
                json_str = model_response[json_start:json_end]
                parsed_result = json.loads(json_str)
                
                objects = []
                for obj in parsed_result.get('objects', []):
                    objects.append({
                        'name': obj.get('name', ''),
                        'location': obj.get('location', ''),
                        'description': obj.get('description', ''),
                        'confidence': obj.get('confidence', 0)
                    })
            else:
                # No JSON found: read the answer line by line
                objects = parse_text_response(model_response)
                
        except json.JSONDecodeError as e:
            print(f"JSON parse error: {e}")
            print(f"Response: {model_response}")
            # Invalid JSON: read the answer line by line
            objects = parse_text_response(model_response)
        
        # Clean output format
        return jsonify({
            "status": "success",
            "model": MODEL_NAME,
            "total_objects": len(objects),
            "objects": objects
        })
        
    except Exception as e:
        print(f"ERROR in detect_objects: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

def parse_text_response(response):
    """Read the objects from a plain text answer (fallback when the model returns no valid JSON)"""
    objects = []
    
    # Simple parser, line by line
    lines = response.split('\n')
    current_object = {}
    
    for line in lines:
        line = line.strip()
        if ':' in line:
            key, value = line.split(':', 1)
            key = key.strip().lower()
            value = value.strip()
            
            if 'object' in key or 'name' in key:
                if current_object:
                    objects.append(current_object)
                current_object = {'name': value, 'location': '', 'description': '', 'confidence': 85}
            elif 'location' in key:
                current_object['location'] = value
            elif 'descri' in key or 'detail' in key:
                current_object['description'] = value
            elif 'confidence' in key:
                try:
                    current_object['confidence'] = int(value)
                except:
                    current_object['confidence'] = 85
    
    if current_object:
        objects.append(current_object)
    
    return objects

@app.route('/detect_image', methods=['POST'])
def detect_objects_image():
    try:
        # Read the form data
        image_file = request.files.get('image')
        confidence = request.form.get('confidence', CONFIDENCE_THRESHOLD)
        
        if not image_file:
            return jsonify({"error": "Image is required"}), 400
        
        # Read the image
        image_bytes = image_file.read()
        image = Image.open(io.BytesIO(image_bytes))
        
        # Return the original image (not annotated)
        img_io = io.BytesIO()
        image.save(img_io, 'PNG')
        img_io.seek(0)
        
        return send_file(img_io, mimetype='image/png')
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/', methods=['GET'])
def index():
    return jsonify({
        "service": "Object Detection Service",
        "model": MODEL_NAME,
        "ollama_url": OLLAMA_BASE_URL,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "endpoints": {
            "health": "/health",
            "detect": "/detect (POST with form data: image, confidence)",
            "detect_image": "/detect_image (POST with form data: image, confidence) - returns original image"
        }
    })

if __name__ == '__main__':
    os.makedirs("/app/uploads", exist_ok=True)
    os.makedirs("/app/outputs", exist_ok=True)
    app.run(host='0.0.0.0', port=8003, debug=False)
