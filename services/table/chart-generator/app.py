#!/usr/bin/env python3
"""
Chart Generator Service
Creates charts from tables (JSON, CSV, Excel)
"""

import os
import json
import uuid
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.utils import PlotlyJSONEncoder
import matplotlib.pyplot as plt
import seaborn as sns
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests
import time
import io
import base64

# FastAPI app
app = FastAPI(
    title="Chart Generator Service",
    description="Creates charts from tables",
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

# Mount static files
os.makedirs("/app/outputs", exist_ok=True)
app.mount("/outputs", StaticFiles(directory="/app/outputs"), name="outputs")

# Environment variables
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
MODEL_NAME = os.getenv("MODEL_NAME", "gemma3:27b")
PORT = int(os.getenv("PORT", 8009))

# Pydantic models
class ChartRequest(BaseModel):
    table_data: List[Dict[str, Any]]
    max_charts: int = 5
    output_format: str = "png"  # png, svg, html, json

class ChartConfig(BaseModel):
    type: str
    title: str
    x_axis: str
    y_axis: str
    description: str

class Chart(BaseModel):
    id: int
    type: str
    title: str
    x_axis: str
    y_axis: str
    description: str
    file_path: str
    file_size: int

class ChartResponse(BaseModel):
    success: bool
    charts: List[Chart]
    metadata: Dict[str, Any]

# Ollama call
def call_ollama_for_analysis(table_data: List[Dict], max_charts: int) -> List[ChartConfig]:
    """Ask the language model to analyse the table and suggest charts"""
    try:
        # Load into a DataFrame
        df = pd.DataFrame(table_data)
        
        # Turn text into numbers where possible
        for col in df.columns:
            try:
                df[col] = pd.to_numeric(df[col])
            except (ValueError, TypeError):
                pass
        
        # Leave out rows with empty values
        initial_rows = len(df)
        df_clean = df.dropna()
        dropped_rows = initial_rows - len(df_clean)
        
        if dropped_rows > 0:
            print(f"ℹ️ {dropped_rows} rows with empty values were left out")
        
        # Continue with the clean data
        df = df_clean
        
        # Column types
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
        categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
        
        # Text columns with few different values count as categories
        true_categorical = []
        for col in categorical_cols:
            unique_count = df[col].nunique()
            if unique_count <= 20:
                true_categorical.append(f"{col} ({unique_count} categories)")
        
        # Statistics for the numeric columns
        numeric_stats = []
        for col in numeric_cols:
            min_val = df[col].min()
            max_val = df[col].max()
            mean_val = df[col].mean()
            numeric_stats.append(f"{col} (mean:{mean_val:.1f}, min:{min_val:.1f}, max:{max_val:.1f})")
        
        # Find the strongest correlations
        correlations = []
        if len(numeric_cols) >= 2:
            corr_matrix = df[numeric_cols].corr()
            for i in range(len(numeric_cols)):
                for j in range(i+1, len(numeric_cols)):
                    corr_val = abs(corr_matrix.iloc[i, j])
                    if corr_val > 0.3:
                        correlations.append(f"{numeric_cols[i]}-{numeric_cols[j]} (r={corr_val:.2f})")
        
        # How many charts to ask for
        suggested_chart_count = min(
            max_charts,
            len(true_categorical) + len(numeric_cols) + len(correlations),
            10  # at most 10 charts
        )
        suggested_chart_count = max(suggested_chart_count, 3)  # at least 3 charts
        
        # Only the first 3 rows go into the prompt as an example
        sample_str = json.dumps(table_data[:3], ensure_ascii=False, indent=2)
        
        corr_info = f"\n- Strong correlations: {', '.join(correlations)}" if correlations else ""
        
        prompt = f"""
        Analyse this table and suggest {suggested_chart_count} different charts.

        DATA ({len(df)} rows, rows with empty values removed):
        - Numeric: {', '.join(numeric_stats) if numeric_stats else 'none'}
        - Categorical: {', '.join(true_categorical) if true_categorical else 'none'}{corr_info}

        Example: {sample_str}

        SUGGESTIONS:
        1. Bar/pie chart for each categorical column (distribution)
        2. Histogram for the distribution of numeric columns
        3. Scatter plot for numeric columns with a strong correlation
        4. Grouped bar chart for categorical and numeric combinations

        RULES:
        - Bar/Pie: X=categorical, Y=numeric (count or sum)
        - Scatter/Line: X=numeric, Y=numeric
        - Histogram: a single numeric column
        - Do not use ID or free text columns

        Return JSON:
        {{
            "charts": [
                {{
                    "type": "bar",
                    "title": "Chart title",
                    "x_axis": "column_name",
                    "y_axis": "column_name",
                    "description": "What the chart shows"
                }}
            ]
        }}
        """
        
        url = f"{OLLAMA_BASE_URL}/api/generate"
        payload = {
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.3,
                "top_p": 0.9,
                "max_tokens": 1500
            }
        }
        
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        
        result = response.json()
        llm_response = result.get("response", "")
        
        # Parse the JSON
        if "```json" in llm_response:
            json_start = llm_response.find("```json") + 7
            json_end = llm_response.find("```", json_start)
            json_str = llm_response[json_start:json_end].strip()
        else:
            json_str = llm_response.strip()
        
        data = json.loads(json_str)
        charts_data = data.get("charts", [])
        
        # Columns of the table
        available_columns = list(table_data[0].keys()) if table_data else []
        
        # The model may misspell a column name: match it exactly, then without case, then partly
        def find_matching_column(suggested_col: str, available_cols: List[str]) -> str:
            # Exact match
            if suggested_col in available_cols:
                return suggested_col
            
            # Match without case
            for col in available_cols:
                if col.lower() == suggested_col.lower():
                    return col
            
            # Partial match
            for col in available_cols:
                if suggested_col.lower() in col.lower() or col.lower() in suggested_col.lower():
                    return col
            
            return None
        
        # DataFrame and column types
        df = pd.DataFrame(table_data)
        
        # Turn text into numbers where possible
        for col in df.columns:
            try:
                df[col] = pd.to_numeric(df[col])
            except (ValueError, TypeError):
                pass
        
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
        categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
        
        # Check every suggestion before it becomes a ChartConfig
        chart_configs = []
        for chart_data in charts_data[:max_charts]:
            x_axis = chart_data.get("x_axis") or ""
            y_axis = chart_data.get("y_axis") or ""
            chart_type = chart_data.get("type") or "bar"
            
            # Skip incomplete suggestions
            if not x_axis or not y_axis or not chart_type:
                print(f"⚠️ Incomplete suggestion: x={x_axis}, y={y_axis}, type={chart_type}")
                continue
            
            # Match the column names
            matched_x = find_matching_column(str(x_axis), available_columns)
            matched_y = find_matching_column(str(y_axis), available_columns)
            
            if not matched_x or not matched_y:
                print(f"⚠️ Unknown columns - x: {x_axis}→{matched_x}, y: {y_axis}→{matched_y}")
                print(f"   Available: {available_columns}")
                continue
            
            # Check the column types for this kind of chart
            is_valid = True
            if chart_type in ["bar", "pie"]:
                # Bar/Pie: X categorical, Y numeric
                if matched_x not in categorical_cols:
                    print(f"⚠️ {chart_type}: X axis ({matched_x}) is not categorical, skipped")
                    is_valid = False
                if matched_y not in numeric_cols:
                    print(f"⚠️ {chart_type}: Y axis ({matched_y}) is not numeric, skipped")
                    is_valid = False
            elif chart_type in ["scatter", "line"]:
                # Scatter/Line: both numeric
                if matched_x not in numeric_cols:
                    print(f"⚠️ {chart_type}: X axis ({matched_x}) is not numeric, skipped")
                    is_valid = False
                if matched_y not in numeric_cols:
                    print(f"⚠️ {chart_type}: Y axis ({matched_y}) is not numeric, skipped")
                    is_valid = False
            elif chart_type == "histogram":
                # Histogram: only the Y axis is used and it must be numeric
                if matched_y not in numeric_cols:
                    print(f"⚠️ histogram: Y axis ({matched_y}) is not numeric, skipped")
                    is_valid = False
            
            if not is_valid:
                continue
            
            if matched_x != x_axis or matched_y != y_axis:
                print(f"✅ Column matched: {x_axis}→{matched_x}, {y_axis}→{matched_y}")
            
            config = ChartConfig(
                type=chart_type,
                title=chart_data.get("title", "Chart"),
                x_axis=matched_x,
                y_axis=matched_y,
                description=chart_data.get("description", "")
            )
            chart_configs.append(config)
        
        if not chart_configs:
            print("⚠️ No valid chart suggested, using simple charts")
            # Fallback: simple charts
            return create_fallback_charts(table_data, max_charts)
        
        return chart_configs
        
    except Exception as e:
        print(f"❌ LLM analysis error: {e}")
        # Fallback: simple charts
        return create_fallback_charts(table_data, max_charts)

def create_fallback_charts(table_data: List[Dict], max_charts: int) -> List[ChartConfig]:
    """Simple charts for when the language model fails"""
    if not table_data:
        return []
    
    df = pd.DataFrame(table_data)
    
    # Turn text into numbers where possible
    for col in df.columns:
        try:
            df[col] = pd.to_numeric(df[col])
        except (ValueError, TypeError):
            pass
    
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
    
    charts = []
    
    # Bar chart (categorical + numeric)
    if categorical_cols and numeric_cols:
        charts.append(ChartConfig(
            type="bar",
            title=f"{numeric_cols[0]} by {categorical_cols[0]}",
            x_axis=categorical_cols[0],
            y_axis=numeric_cols[0],
            description="Comparison by category"
        ))
    
    # Scatter chart (two numeric columns)
    if len(numeric_cols) >= 2:
        charts.append(ChartConfig(
            type="scatter",
            title=f"{numeric_cols[0]} vs {numeric_cols[1]}",
            x_axis=numeric_cols[0],
            y_axis=numeric_cols[1],
            description="Relation between two numeric columns"
        ))
    
    # Histogram (one numeric column)
    if numeric_cols:
        charts.append(ChartConfig(
            type="histogram",
            title=f"Distribution of {numeric_cols[0]}",
            x_axis=numeric_cols[0],
            y_axis=numeric_cols[0],
            description="Distribution of the values"
        ))
    
    return charts[:max_charts]

def generate_chart(chart_config: ChartConfig, table_data: List[Dict], output_format: str) -> Chart:
    """Create a chart and save it"""
    try:
        df = pd.DataFrame(table_data)
        
        # Turn text into numbers where possible
        for col in df.columns:
            try:
                df[col] = pd.to_numeric(df[col])
            except (ValueError, TypeError):
                pass
        
        # Create the chart
        if chart_config.type == "bar":
            # Comparison charts can hold several series
            if "comparison" in chart_config.title.lower():
                # With several numeric columns, draw one series per column
                numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
                if len(numeric_cols) > 1 and chart_config.x_axis in df.columns:
                    # Long format for plotly
                    df_melted = df.melt(id_vars=[chart_config.x_axis], 
                                      value_vars=numeric_cols, 
                                      var_name='Category',
                                      value_name='Value')
                    fig = px.bar(df_melted, x=chart_config.x_axis, y='Value',
                               color='Category', title=chart_config.title,
                               barmode='group')
                else:
                    fig = px.bar(df, x=chart_config.x_axis, y=chart_config.y_axis, title=chart_config.title)
            else:
                fig = px.bar(df, x=chart_config.x_axis, y=chart_config.y_axis, title=chart_config.title)
                
        elif chart_config.type == "line":
            # Trend charts can hold several series
            if "trend" in chart_config.title.lower() or "comparison" in chart_config.title.lower():
                numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
                if len(numeric_cols) > 1 and chart_config.x_axis in df.columns:
                    df_melted = df.melt(id_vars=[chart_config.x_axis], 
                                      value_vars=numeric_cols, 
                                      var_name='Category',
                                      value_name='Value')
                    fig = px.line(df_melted, x=chart_config.x_axis, y='Value',
                                color='Category', title=chart_config.title)
                else:
                    fig = px.line(df, x=chart_config.x_axis, y=chart_config.y_axis, title=chart_config.title)
            else:
                fig = px.line(df, x=chart_config.x_axis, y=chart_config.y_axis, title=chart_config.title)
                
        elif chart_config.type == "pie":
            fig = px.pie(df, names=chart_config.x_axis, values=chart_config.y_axis, title=chart_config.title)
        elif chart_config.type == "scatter":
            fig = px.scatter(df, x=chart_config.x_axis, y=chart_config.y_axis, title=chart_config.title)
        elif chart_config.type == "heatmap":
            # Pivot table for the heatmap
            pivot_df = df.pivot_table(values=chart_config.y_axis, index=chart_config.x_axis, aggfunc='mean')
            fig = px.imshow(pivot_df, title=chart_config.title)
        elif chart_config.type == "histogram":
            fig = px.histogram(df, x=chart_config.y_axis, title=chart_config.title)
        else:
            # Default: bar chart
            fig = px.bar(df, x=chart_config.x_axis, y=chart_config.y_axis, title=chart_config.title)
        
        # File name
        chart_id = uuid.uuid4().hex[:8]
        filename = f"chart_{chart_id}.{output_format}"
        filepath = f"/app/outputs/{filename}"
        
        # Save the chart
        if output_format == "html":
            fig.write_html(filepath)
        elif output_format == "png":
            fig.write_image(filepath, width=800, height=600)
        elif output_format == "svg":
            fig.write_image(filepath, format="svg", width=800, height=600)
        else:
            # Save as JSON
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(fig.to_dict(), f, ensure_ascii=False, indent=2)
        
        # File size
        file_size = os.path.getsize(filepath) if os.path.exists(filepath) else 0
        
        # Path for the front end: /outputs/filename.png
        web_path = f"/outputs/{filename}"
        
        return Chart(
            id=len(table_data),  # replaced by the caller
            type=chart_config.type,
            title=chart_config.title,
            x_axis=chart_config.x_axis,
            y_axis=chart_config.y_axis,
            description=chart_config.description,
            file_path=web_path,
            file_size=file_size
        )
        
    except Exception as e:
        print(f"❌ Chart error: {e}")
        raise HTTPException(status_code=500, detail=f"Chart error: {str(e)}")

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
        "service": "chart-generator",
        "ollama_status": ollama_status,
        "model": MODEL_NAME
    }

@app.post("/generate-charts", response_model=ChartResponse)
async def generate_charts(request: ChartRequest):
    """Create charts from a JSON table"""
    try:
        if not request.table_data:
            raise HTTPException(status_code=400, detail="The table is empty")
        
        print(f"📊 Creating up to {request.max_charts} charts")
        
        start_time = time.time()
        
        # Analysis by the language model
        chart_configs = call_ollama_for_analysis(request.table_data, request.max_charts)
        
        # Create the charts
        charts = []
        for i, config in enumerate(chart_configs, 1):
            chart = generate_chart(config, request.table_data, request.output_format)
            chart.id = i
            charts.append(chart)
        
        processing_time = time.time() - start_time
        
        return ChartResponse(
            success=True,
            charts=charts,
            metadata={
                "total_charts": len(charts),
                "processing_time": round(processing_time, 2),
                "table_rows": len(request.table_data),
                "output_format": request.output_format,
                "model": MODEL_NAME
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Chart generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload-csv-and-generate", response_model=ChartResponse)
async def upload_csv_and_generate(
    file: UploadFile = File(...),
    max_charts: int = Form(5),
    output_format: str = Form("png")
):
    """Upload a CSV file and create charts"""
    try:
        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="Only CSV files are supported")
        
        file_content = await file.read()
        table_data = parse_csv_file(file_content)
        
        # Continue with the JSON endpoint
        request = ChartRequest(
            table_data=table_data,
            max_charts=max_charts,
            output_format=output_format
        )
        
        return await generate_charts(request)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ CSV upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload-excel-and-generate", response_model=ChartResponse)
async def upload_excel_and_generate(
    file: UploadFile = File(...),
    sheet_name: str = Form(None),
    max_charts: int = Form(5),
    output_format: str = Form("png")
):
    """Upload an Excel file and create charts"""
    try:
        if not file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="Only Excel files are supported")
        
        file_content = await file.read()
        table_data = parse_excel_file(file_content, sheet_name)
        
        # Continue with the JSON endpoint
        request = ChartRequest(
            table_data=table_data,
            max_charts=max_charts,
            output_format=output_format
        )
        
        return await generate_charts(request)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Excel upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def root():
    """Service information"""
    return {
        "service": "Chart Generator Service",
        "version": "1.0.0",
        "supported_formats": ["json", "csv", "excel"],
        "chart_types": ["bar", "line", "pie", "scatter", "heatmap", "histogram"],
        "endpoints": {
            "generate_charts": "POST /generate-charts",
            "upload_csv": "POST /upload-csv-and-generate", 
            "upload_excel": "POST /upload-excel-and-generate",
            "health": "GET /health"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
