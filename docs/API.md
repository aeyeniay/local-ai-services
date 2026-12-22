# API examples

Run the commands from the root of the repository. Every service also answers `GET /health`; the FastAPI services have interactive documentation at `/docs`.

## Personal data masking (8000)

```bash
curl -X POST http://localhost:8000/mask -H "Content-Type: application/json" -d @examples/pii.json
```

| Field | Meaning |
|---|---|
| `text` | Text to mask |
| `masking_type` | `replace` (default), `hash` (shortened MD5, a label and not a protection) or `encrypt` (random token that cannot be reversed) |
| `entities` | Only mask these types, e.g. `["PERSON", "EMAIL"]`; empty means all |
| `model` | Ollama model for this request |

The answer also contains the original text and values, so treat it as confidential.

## Image generation (8001)

```bash
curl -X POST http://localhost:8001/generate -H "Content-Type: application/json" \
  -d '{"prompt": "a beautiful sunset over mountains", "style": "realistic", "size": "512x512"}' --output image.png
```

## Questions about an image (8002)

```bash
curl -X POST http://localhost:8002/upload -F "image=@photo.jpg"
curl -X POST http://localhost:8002/ask -F "session_id=SESSION_ID" -F "question=What do you see?"
curl "http://localhost:8002/history?session_id=SESSION_ID"
curl -X POST http://localhost:8002/clear -F "session_id=SESSION_ID"
```

## Object detection (8003)

```bash
curl -X POST http://localhost:8003/detect -F "image=@photo.jpg"
```

The service returns all objects; the web interface applies the confidence threshold.

## Quiz generator (8006)

```bash
curl -X POST http://localhost:8006/generate -H "Content-Type: application/json" \
  -d '{"text": "Water boils at 100 degrees Celsius at sea level.", "num_questions": 3, "difficulty": "easy"}'

curl -X POST http://localhost:8006/answer -H "Content-Type: application/json" \
  -d '{"quiz_id": "QUIZ_ID", "question_index": 0, "user_answer": "A) 100 degrees"}'

curl http://localhost:8006/quiz/QUIZ_ID
```

## Document generator (8007)

```bash
curl -X POST http://localhost:8007/generate-document -H "Content-Type: application/json" -d @examples/official_letter.json
curl -X POST http://localhost:8007/generate-document -H "Content-Type: application/json" -d @examples/justification.json
```

`format_type` is `official_letter` (no signatures) or `justification` (with signature lines). The Word file is served at `/outputs/<filename>`.

## Info cards (8008)

```bash
curl -X POST http://localhost:8008/generate-cards -H "Content-Type: application/json" \
  -d '{"text": "Artificial intelligence lets computers imitate human thinking.", "num_cards": 3}'
```

## Charts from a table (8009)

```bash
curl -X POST http://localhost:8009/generate-charts -H "Content-Type: application/json" -d @examples/chart.json
curl -X POST http://localhost:8009/upload-csv-and-generate -F "file=@examples/titanic.csv" -F "max_charts=5"
```

`output_format` is `png` (default), `svg`, `html` or `json`. Excel files go to `/upload-excel-and-generate`, with an optional `sheet_name`.

## Table analysis (8010)

```bash
curl -X POST http://localhost:8010/upload-csv-and-analyze -F "file=@examples/titanic.csv" -F "language=english"

curl -X POST http://localhost:8010/create-session -H "Content-Type: application/json" \
  -d '{"table_data": [{"product": "Laptop", "sales": 45}, {"product": "Mouse", "sales": 120}]}'
curl -X POST http://localhost:8010/ask-question -H "Content-Type: application/json" \
  -d '{"session_id": "SESSION_ID", "question": "Which product sold best?"}'
```

Excel files go to `/upload-excel-and-analyze`.
