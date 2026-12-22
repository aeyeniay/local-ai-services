from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from enum import Enum
import uvicorn
import requests
import json
import uuid
import os
from datetime import datetime

class QuestionType(str, Enum):
    MULTIPLE_CHOICE = "multiple_choice"
    TRUE_FALSE = "true_false"
    FILL_BLANK = "fill_blank"
    SHORT_ANSWER = "short_answer"

class DifficultyLevel(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"

app = FastAPI(title="Quiz Generator Service", version="2.0.0")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ollama settings
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
MODEL_NAME = os.getenv("MODEL_NAME", "gemma3:27b")

# Quiz sessions
QUIZ_SESSIONS_DIR = "/app/quiz_sessions"

def get_quiz_file(quiz_id: str) -> str:
    """Return the path of the quiz file"""
    return os.path.join(QUIZ_SESSIONS_DIR, f"{os.path.basename(quiz_id)}.json")

class QuizRequest(BaseModel):
    text: str
    num_questions: int = 5
    question_types: List[QuestionType] = [QuestionType.MULTIPLE_CHOICE]
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    topics: List[str] = []

class Question(BaseModel):
    question: str
    question_type: QuestionType
    options: List[str] = []  # For multiple choice
    correct_answer: str
    explanation: Optional[str] = None
    difficulty: DifficultyLevel

class QuizResponse(BaseModel):
    quiz_id: str
    questions: List[Question]
    total_questions: int
    estimated_time: int  # in minutes
    status: str

def call_ollama_for_quiz_generation(text: str, num_questions: int, difficulty: str, question_type: str) -> List[Dict]:
    """Create quiz questions with Ollama"""
    try:
        prompt = f"""Write {num_questions} {question_type} questions of {difficulty} difficulty about the text below.

Text: {text}

Use this JSON format:
{{
  "questions": [
    {{
      "question": "Question text",
      "options": ["A) Option 1", "B) Option 2", "C) Option 3", "D) Option 4"],
      "correct_answer": "A) Option 1",
      "explanation": "Why this is correct",
      "difficulty": "{difficulty}"
    }}
  ]
}}

Rules:
- Write the questions in the language of the text
- Multiple choice questions have 4 options
- Keep the explanations short and clear
- Answer only in JSON

JSON:"""

        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "top_p": 0.9
                }
            },
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            llm_response = result.get("response", "")
            
            # JSON parse
            try:
                json_start = llm_response.find('{')
                json_end = llm_response.rfind('}') + 1
                if json_start != -1 and json_end > json_start:
                    json_str = llm_response[json_start:json_end]
                    parsed = json.loads(json_str)
                    return parsed.get("questions", [])
            except json.JSONDecodeError:
                pass
            
            # The answer was not valid JSON
            return []
        else:
            print(f"Ollama API error: {response.status_code}")
            return []
            
    except Exception as e:
        print(f"Error calling Ollama: {e}")
        return []

@app.get("/health")
async def health_check():
    try:
        # Test the Ollama connection
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        ollama_status = "connected" if response.status_code == 200 else "disconnected"
    except:
        ollama_status = "disconnected"
    
    return {
        "status": "healthy", 
        "service": "quiz-generator",
        "ollama": ollama_status,
        "model": MODEL_NAME
    }

@app.post("/generate", response_model=QuizResponse)
async def generate_quiz(request: QuizRequest):
    """
    Generate quiz questions from text content using Ollama
    """
    try:
        if not request.text.strip():
            raise HTTPException(status_code=400, detail="Text content is required")
        
        # Create the quiz ID
        quiz_id = str(uuid.uuid4())
        
        # Create questions for each type
        all_questions = []
        
        for question_type in request.question_types:
            questions_for_type = call_ollama_for_quiz_generation(
                text=request.text,
                num_questions=request.num_questions // len(request.question_types),
                difficulty=request.difficulty.value,
                question_type=question_type.value
            )
            
            # Turn the data into Question objects
            for q_data in questions_for_type:
                question = Question(
                    question=q_data.get("question", ""),
                    question_type=question_type,
                    options=q_data.get("options", []),
                    correct_answer=q_data.get("correct_answer", ""),
                    explanation=q_data.get("explanation", ""),
                    difficulty=DifficultyLevel(q_data.get("difficulty", request.difficulty.value))
                )
                all_questions.append(question)
        
        # Fill up the missing questions
        remaining_questions = request.num_questions - len(all_questions)
        if remaining_questions > 0:
            extra_questions = call_ollama_for_quiz_generation(
                text=request.text,
                num_questions=remaining_questions,
                difficulty=request.difficulty.value,
                question_type=request.question_types[0].value
            )
            
            for q_data in extra_questions:
                question = Question(
                    question=q_data.get("question", ""),
                    question_type=request.question_types[0],
                    options=q_data.get("options", []),
                    correct_answer=q_data.get("correct_answer", ""),
                    explanation=q_data.get("explanation", ""),
                    difficulty=DifficultyLevel(q_data.get("difficulty", request.difficulty.value))
                )
                all_questions.append(question)
        
        # Save the quiz session
        quiz_data = {
            "quiz_id": quiz_id,
            "questions": [q.dict() for q in all_questions],
            "created_at": datetime.now().isoformat(),
            "total_questions": len(all_questions),
            "current_question": 0,
            "score": 0,
            "answers": []
        }
        
        os.makedirs(QUIZ_SESSIONS_DIR, exist_ok=True)
        with open(get_quiz_file(quiz_id), "w", encoding="utf-8") as f:
            json.dump(quiz_data, f, ensure_ascii=False, indent=2)
        
        return QuizResponse(
            quiz_id=quiz_id,
            questions=all_questions,
            total_questions=len(all_questions),
            estimated_time=len(all_questions) * 2,  # 2 minutes per question
            status="success"
        )
    except Exception as e:
        print(f"Error in generate_quiz: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Interactive Quiz Endpoints

class AnswerRequest(BaseModel):
    quiz_id: str
    question_index: int
    user_answer: str

class AnswerResponse(BaseModel):
    correct: bool
    correct_answer: str
    explanation: str
    score: int
    total_questions: int
    next_question: Optional[Dict] = None
    quiz_completed: bool = False

@app.post("/answer", response_model=AnswerResponse)
async def submit_answer(request: AnswerRequest):
    """Submit answer for a quiz question"""
    try:
        # Load the quiz session
        quiz_file = get_quiz_file(request.quiz_id)
        if not os.path.exists(quiz_file):
            raise HTTPException(status_code=404, detail="Quiz not found")
        
        with open(quiz_file, "r", encoding="utf-8") as f:
            quiz_data = json.load(f)
        
        # Check the question index
        if request.question_index >= len(quiz_data["questions"]):
            raise HTTPException(status_code=400, detail="Invalid question index")
        
        current_question = quiz_data["questions"][request.question_index]
        correct = request.user_answer.strip() == current_question["correct_answer"].strip()
        
        # Store the answer
        quiz_data["answers"].append({
            "question_index": request.question_index,
            "user_answer": request.user_answer,
            "correct": correct,
            "timestamp": datetime.now().isoformat()
        })
        
        # Update the score
        if correct:
            quiz_data["score"] += 1
        
        # Prepare the next question
        next_question_index = request.question_index + 1
        next_question = None
        quiz_completed = next_question_index >= len(quiz_data["questions"])
        
        if not quiz_completed:
            next_question = quiz_data["questions"][next_question_index]
            quiz_data["current_question"] = next_question_index
        
        # Update the session
        with open(quiz_file, "w", encoding="utf-8") as f:
            json.dump(quiz_data, f, ensure_ascii=False, indent=2)
        
        return AnswerResponse(
            correct=correct,
            correct_answer=current_question["correct_answer"],
            explanation=current_question.get("explanation", ""),
            score=quiz_data["score"],
            total_questions=len(quiz_data["questions"]),
            next_question=next_question,
            quiz_completed=quiz_completed
        )
        
    except Exception as e:
        print(f"Error in submit_answer: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/quiz/{quiz_id}")
async def get_quiz_status(quiz_id: str):
    """Get current quiz status"""
    try:
        quiz_file = get_quiz_file(quiz_id)
        if not os.path.exists(quiz_file):
            raise HTTPException(status_code=404, detail="Quiz not found")
        
        with open(quiz_file, "r", encoding="utf-8") as f:
            quiz_data = json.load(f)
        
        current_question_index = quiz_data.get("current_question", 0)
        current_question = None
        
        if current_question_index < len(quiz_data["questions"]):
            current_question = quiz_data["questions"][current_question_index]
        
        return {
            "quiz_id": quiz_id,
            "current_question_index": current_question_index,
            "current_question": current_question,
            "score": quiz_data.get("score", 0),
            "total_questions": len(quiz_data["questions"]),
            "completed": current_question_index >= len(quiz_data["questions"]),
            "answers": quiz_data.get("answers", [])
        }
        
    except Exception as e:
        print(f"Error in get_quiz_status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def index():
    return {
        "service": "Interactive Quiz Generator",
        "version": "2.0.0",
        "model": MODEL_NAME,
        "endpoints": {
            "health": "/health",
            "generate": "/generate (POST) - Create new quiz from text",
            "answer": "/answer (POST) - Submit answer and get feedback",
            "status": "/quiz/{quiz_id} (GET) - Get quiz progress"
        },
        "usage": "1. Generate quiz with /generate, 2. Play with /answer, 3. Check progress with /quiz/{id}"
    }

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8006"))
    uvicorn.run(app, host="0.0.0.0", port=port)




