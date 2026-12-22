#!/usr/bin/env python3
"""
Table Analyzer Service
Describes tables in words and answers questions about them (JSON, CSV, Excel)
"""

import os
import json
import pandas as pd
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
import time
import io
import uuid
from datetime import datetime

# FastAPI app
app = FastAPI(
    title="Table Analyzer Service",
    description="Describes tables in words and answers questions about them",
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
PORT = int(os.getenv("PORT", 8010))

# Sessions are stored as files
SESSIONS_DIR = "/app/sessions"

def get_session_file(session_id):
    """Return the path of the session file"""
    return os.path.join(SESSIONS_DIR, f"{os.path.basename(session_id)}.json")

def create_session(table_data: List[Dict], table_info: Dict):
    """Create a new session"""
    session_id = str(uuid.uuid4())
    session_data = {
        "session_id": session_id,
        "table_data": table_data,
        "table_info": table_info,
        "created_at": datetime.now().isoformat(),
        "questions": []
    }
    
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    with open(get_session_file(session_id), 'w') as f:
        json.dump(session_data, f, ensure_ascii=False)
    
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
            json.dump(session_data, f, ensure_ascii=False)

# Pydantic models
class TableAnalysisRequest(BaseModel):
    table_data: List[Dict[str, Any]]
    question: str = ""  # Optional question about the table
    language: str = "english"  # language of the detailed analysis
    output_format: str = "text"  # text, json, markdown

class TableAnalysis(BaseModel):
    title: str
    executive_summary: str
    key_insights: List[str]
    statistical_analysis: str
    trend_analysis: str
    comparative_analysis: str
    correlation_analysis: str
    anomaly_detection: str
    business_implications: str
    strategic_recommendations: List[str]
    risk_assessment: str
    future_projection: str
    detailed_analysis: str

class TableAnalysisResponse(BaseModel):
    success: bool
    analysis: Optional[TableAnalysis] = None
    answer: Optional[str] = None
    metadata: Dict[str, Any]

# Session models
class SessionCreateRequest(BaseModel):
    table_data: List[Dict[str, Any]]

class SessionQuestionRequest(BaseModel):
    session_id: str
    question: str

class SessionResponse(BaseModel):
    success: bool
    session_id: str
    message: str
    metadata: Dict[str, Any]

class SessionQuestionResponse(BaseModel):
    success: bool
    session_id: str
    question: str
    answer: str
    metadata: Dict[str, Any]

def call_ollama_for_analysis(table_data: List[Dict], language: str, question: str = "", conversation_history: List[Dict] = None):
    """Ask the language model about the table, with the conversation so far"""
    try:
        # Table as text
        table_str = json.dumps(table_data, ensure_ascii=False, indent=2)
        
        # With a question: a short answer that takes the conversation into account
        if question:
            # Add the conversation to the prompt
            history_context = ""
            if conversation_history:
                history_context = "\n\nConversation so far:\n"
                for item in conversation_history[-5:]:  # last 5 questions
                    history_context += f"User: {item['question']}\n"
                    history_context += f"Assistant: {item['answer']}\n\n"
            
            prompt = f"""
            You are a table analysis assistant. You only answer questions about the table below.

            Table:
            {table_str}
            {history_context}
            Current question: {question}

            RULES:

            1. CHECK THE QUESTION:
            - If the question has nothing to do with the table (e.g. "How is the weather?", "What time is it?", small talk)
            - decline politely: "Sorry, I can only analyse the uploaded table. Please ask a question about it, for example about totals, averages, trends or comparisons."

            2. IF THE QUESTION IS ABOUT THE TABLE:
            - When the user refers to an earlier question ("list them", "show those"), use the conversation so far
            - Give an answer that is consistent with your earlier answers
            - Be short and clear. Write only the answer.

            3. STAY WITH THE TABLE:
            - Use only the data in the table
            - Do not guess and do not add general knowledge

            Answer in the language of the question.
            """
        else:
            # Prompt for the detailed analysis
            prompt = create_detailed_analysis_prompt(table_str, language)
        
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
        llm_response = result.get("response", "")
        
        # With a question, return the answer as it is
        if question:
            return llm_response.strip()
        
        # Parse the JSON (detailed analysis)
        if "```json" in llm_response:
            json_start = llm_response.find("```json") + 7
            json_end = llm_response.find("```", json_start)
            json_str = llm_response[json_start:json_end].strip()
        else:
            json_str = llm_response.strip()
        
        data = json.loads(json_str)
        
        return TableAnalysis(
            title=data.get("title", "Table Analysis"),
            executive_summary=data.get("executive_summary", ""),
            key_insights=data.get("key_insights", []),
            statistical_analysis=data.get("statistical_analysis", ""),
            trend_analysis=data.get("trend_analysis", ""),
            comparative_analysis=data.get("comparative_analysis", ""),
            correlation_analysis=data.get("correlation_analysis", ""),
            anomaly_detection=data.get("anomaly_detection", ""),
            business_implications=data.get("business_implications", ""),
            strategic_recommendations=data.get("strategic_recommendations", []),
            risk_assessment=data.get("risk_assessment", ""),
            future_projection=data.get("future_projection", ""),
            detailed_analysis=data.get("detailed_analysis", "")
        )
        
    except Exception as e:
        print(f"❌ LLM analysis error: {e}")
        # Fallback analysis
        return create_fallback_analysis(table_data)

def create_detailed_analysis_prompt(table_str: str, language: str) -> str:
    """Prompt for the detailed analysis"""
    return f"""
    Analyse this table in depth. Go beyond the surface: point out hidden patterns, unexpected relations and opportunities in the data.

    Table:
    {table_str}

    Write all texts in {language}.

    Answer in JSON:
    {{
        "title": "A clear title",
        "executive_summary": "Main findings in 3-4 sentences",
        "key_insights": ["Hidden pattern 1", "Unexpected finding 2", "Opportunity 3", "Risk signal 4"],
        "statistical_analysis": "Mean, standard deviation, variance, correlations",
        "trend_analysis": "Seasonality, cycles, structural changes",
        "comparative_analysis": "Differences between groups",
        "correlation_analysis": "Relations between the variables",
        "anomaly_detection": "Outliers and unexpected changes",
        "business_implications": "Operational, financial and strategic effects",
        "strategic_recommendations": ["Action 1", "Recommendation 2", "Risk measure 3"],
        "risk_assessment": "Possible threats and opportunities",
        "future_projection": "How the trend could continue, scenarios",
        "detailed_analysis": "Detailed explanation of all findings"
    }}
    """


def create_fallback_analysis(table_data: List[Dict]) -> TableAnalysis:
    """Simple analysis for when the language model fails"""
    df = pd.DataFrame(table_data)
    
    return TableAnalysis(
        title="Table Analysis",
        executive_summary=f"The table has {len(table_data)} rows and {len(df.columns)} columns.",
        key_insights=[
            f"{len(table_data)} data points",
            f"{len(df.columns)} columns",
            "The language model did not return an analysis"
        ],
        statistical_analysis="Not available",
        trend_analysis="Not available",
        comparative_analysis="Not available",
        correlation_analysis="Not available",
        anomaly_detection="Not available",
        business_implications="Not available",
        strategic_recommendations=[],
        risk_assessment="Not available",
        future_projection="Not available",
        detailed_analysis="Not available"
    )

def parse_csv_file(file_content: bytes) -> List[Dict]:
    """Parse a CSV file"""
    try:
        df = pd.read_csv(io.StringIO(file_content.decode('utf-8')))
        return df.to_dict('records')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"CSV parse error: {str(e)}")

def parse_excel_file(file_content: bytes, sheet_name: str = None) -> List[Dict]:
    """Parse an Excel file"""
    try:
        df = pd.read_excel(io.BytesIO(file_content), sheet_name=sheet_name or 0)  # first sheet by default
        return df.to_dict('records')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Excel parse error: {str(e)}")

# API Endpoints
@app.get("/health")
async def health_check():
    """Health check"""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        ollama_status = "healthy" if response.status_code == 200 else "unhealthy"
    except:
        ollama_status = "unhealthy"
    
    return {
        "status": "healthy",
        "service": "table-analyzer",
        "ollama_status": ollama_status,
        "model": MODEL_NAME
    }

@app.post("/analyze-table", response_model=TableAnalysisResponse)
async def analyze_table(request: TableAnalysisRequest):
    """Create a detailed analysis from a JSON table"""
    try:
        if not request.table_data:
            raise HTTPException(status_code=400, detail="The table is empty")
        
        print("📊 Analysing the table...")
        
        start_time = time.time()
        
        # With a question: short answer; without: detailed analysis
        result = call_ollama_for_analysis(
            request.table_data, 
            request.language,
            request.question
        )
        
        processing_time = time.time() - start_time
        
        # Answer to a question
        if request.question:
            return TableAnalysisResponse(
                success=True,
                answer=result,
                metadata={
                    "analysis_type": "question_answer",
                    "language": request.language,
                    "processing_time": round(processing_time, 2),
                    "table_rows": len(request.table_data),
                    "model": MODEL_NAME,
                    "question": request.question
                }
            )
        
        # Detailed analysis
        return TableAnalysisResponse(
            success=True,
            analysis=result,
            metadata={
                "analysis_type": "detailed",
                "language": request.language,
                "processing_time": round(processing_time, 2),
                "table_rows": len(request.table_data),
                "model": MODEL_NAME
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Table analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload-csv-and-analyze", response_model=TableAnalysisResponse)
async def upload_csv_and_analyze(
    file: UploadFile = File(...),
    language: str = Form("english"),
    output_format: str = Form("text")
):
    """Upload a CSV file and analyse it"""
    try:
        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="Only CSV files are supported")
        
        file_content = await file.read()
        table_data = parse_csv_file(file_content)
        
        # Continue with the JSON endpoint
        request = TableAnalysisRequest(
            table_data=table_data,
            language=language,
            output_format=output_format
        )
        
        return await analyze_table(request)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ CSV upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload-excel-and-analyze", response_model=TableAnalysisResponse)
async def upload_excel_and_analyze(
    file: UploadFile = File(...),
    sheet_name: str = Form(None),
    language: str = Form("english"),
    output_format: str = Form("text")
):
    """Upload an Excel file and analyse it"""
    try:
        if not file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="Only Excel files are supported")
        
        file_content = await file.read()
        table_data = parse_excel_file(file_content, sheet_name)
        
        # Continue with the JSON endpoint
        request = TableAnalysisRequest(
            table_data=table_data,
            language=language,
            output_format=output_format
        )
        
        return await analyze_table(request)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Excel upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Session-based endpoints
@app.post("/create-session", response_model=SessionResponse)
async def create_session_endpoint(request: SessionCreateRequest):
    """Create a new session with a table"""
    try:
        if not request.table_data:
            raise HTTPException(status_code=400, detail="The table is empty")
        
        # Table information
        table_info = {
            "rows": len(request.table_data),
            "columns": list(request.table_data[0].keys()) if request.table_data else [],
            "created_at": datetime.now().isoformat()
        }
        
        # Create the session
        session_id = create_session(request.table_data, table_info)
        
        return SessionResponse(
            success=True,
            session_id=session_id,
            message="Session created",
            metadata={
                "table_rows": table_info["rows"],
                "table_columns": len(table_info["columns"]),
                "created_at": table_info["created_at"]
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ask-question", response_model=SessionQuestionResponse)
async def ask_question(request: SessionQuestionRequest):
    """Ask a question about the table of the session, with the conversation so far"""
    try:
        if not request.session_id or not request.question:
            raise HTTPException(status_code=400, detail="Session ID and question are required")
        
        # Read the session
        session_data = get_session(request.session_id)
        if not session_data:
            raise HTTPException(status_code=404, detail="Session not found")
        
        table_data = session_data.get("table_data", [])
        if not table_data:
            raise HTTPException(status_code=400, detail="The session has no table")
        
        # Conversation so far
        conversation_history = session_data.get("questions", [])
        
        # Ask the language model
        start_time = time.time()
        answer = call_ollama_for_analysis(table_data, "english", request.question, conversation_history)
        processing_time = time.time() - start_time
        
        # Add the question and answer to the session
        update_session(request.session_id, request.question, answer)
        
        return SessionQuestionResponse(
            success=True,
            session_id=request.session_id,
            question=request.question,
            answer=answer,
            metadata={
                "processing_time": round(processing_time, 2),
                "table_rows": len(table_data),
                "model": MODEL_NAME
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/session-status")
async def session_status(session_id: str):
    """Check the state of the session"""
    try:
        if not session_id:
            raise HTTPException(status_code=400, detail="Session ID is required")
        
        session_data = get_session(session_id)
        if not session_data:
            return {
                "success": False,
                "session_id": session_id,
                "has_table": False,
                "message": "Session not found"
            }
        
        return {
            "success": True,
            "session_id": session_id,
            "has_table": True,
            "table_info": session_data.get("table_info", {}),
            "questions_count": len(session_data.get("questions", [])),
            "created_at": session_data.get("created_at"),
            "message": "Session is active"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/session-history")
async def session_history(session_id: str):
    """Return the history of the session"""
    try:
        if not session_id:
            raise HTTPException(status_code=400, detail="Session ID is required")
        
        session_data = get_session(session_id)
        if not session_data:
            raise HTTPException(status_code=404, detail="Session not found")
        
        return {
            "success": True,
            "session_id": session_id,
            "table_info": session_data.get("table_info", {}),
            "created_at": session_data.get("created_at"),
            "questions": session_data.get("questions", [])
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/clear-session")
async def clear_session(session_id: str):
    """Clear the session"""
    try:
        if not session_id:
            raise HTTPException(status_code=400, detail="Session ID is required")
        
        session_file = get_session_file(session_id)
        if os.path.exists(session_file):
            os.remove(session_file)
            return {
                "success": True,
                "session_id": session_id,
                "message": "Session cleared"
            }
        else:
            return {
                "success": False,
                "session_id": session_id,
                "message": "Session does not exist"
            }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def root():
    """Service information"""
    return {
        "service": "Table Analyzer Service",
        "version": "1.0.0",
        "supported_formats": ["json", "csv", "excel"],
        "analysis_type": "detailed",
        "languages": "any language the model supports",
        "endpoints": {
            "analyze_table": "POST /analyze-table",
            "upload_csv": "POST /upload-csv-and-analyze", 
            "upload_excel": "POST /upload-excel-and-analyze",
            "create_session": "POST /create-session",
            "ask_question": "POST /ask-question",
            "session_status": "GET /session-status",
            "session_history": "GET /session-history",
            "clear_session": "POST /clear-session",
            "health": "GET /health"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
