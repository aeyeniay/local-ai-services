# Local AI Services

Nine small AI services for images, text and tables, with one web interface. The language and vision models run on your own Ollama server, so documents and images do not have to leave your network.

![Web interface](docs/screenshots/interface.png)

## Services

| Service | Port | What it does | Model |
|---|---|---|---|
| `pii-masking` | 8000 | Finds personal data in a text and masks it | Gemma 3 27B |
| `imggen` | 8001 | Creates images from a text prompt | SDXL-Turbo |
| `vqa` | 8002 | Answers questions about an uploaded image | Qwen2.5-VL 32B |
| `detect` | 8003 | Lists the objects in an image with location, description and confidence | Gemma 3 27B |
| `quiz-generator` | 8006 | Turns a text into a multiple choice quiz and scores the answers | Gemma 3 27B |
| `template-rewrite` | 8007 | Writes official letters and justification documents as Word files | Gemma 3 27B |
| `info-cards` | 8008 | Summarises a text as question and answer cards | Gemma 3 27B |
| `chart-generator` | 8009 | Chooses and draws charts for a table | Gemma 3 27B |
| `table-analyzer` | 8010 | Describes a table and answers questions about it | Gemma 3 27B |

## Architecture

```mermaid
flowchart LR
    UI[Web interface] --> T[Text services]
    UI --> V[Image analysis services]
    UI --> D[Table services]
    UI --> G[Image generation]
    T --> O[Ollama server]
    V --> O
    D --> O
    G --> S[SDXL-Turbo on the GPU]
```

Each service is a separate FastAPI or Flask container with its own `/health` endpoint. The interface is plain HTML and JavaScript without a build step.

## Points of interest

- **The model's answer is checked before it is used.** The chart service matches the suggested column names with the real ones, checks that the column types fit the chart, and falls back to simple charts when nothing valid is left.
- **Masking does not trust positions.** Language models often return wrong character positions, so the service looks each value up in the text and masks every occurrence. If the model cannot be reached, it returns an error instead of an unmasked text.
- **Follow-up questions work.** The image and table chats keep a session, so a table or image is uploaded once. The table chat also sends the last five questions along.
- **Your own documents set the style.** Example letters placed in `services/text/template-rewrite/templates/<format>/` are given to the model as a guide.

## Getting started

You need Docker with Docker Compose, an [Ollama](https://ollama.com) server with enough memory for the models, and an NVIDIA GPU with the NVIDIA Container Toolkit for image generation.

```bash
git clone https://github.com/aeyeniay/local-ai-services.git
cd local-ai-services

ollama pull gemma3:27b
ollama pull qwen2.5vl:32b

cp .env.example .env        # or run ./setup.sh
docker compose up -d --build

cd frontend
python -m http.server 3000  # open http://localhost:3000
```

Smaller models work too: change `GEMMA_MODEL` and `QWEN_VL_MODEL` in `.env`.

The containers use the host network to reach Ollama. With Docker Desktop, host networking has to be enabled in the settings. If the containers cannot reach a remote Ollama server, `ollama_proxy.py` can forward the requests.

Request examples for every service are in [docs/API.md](docs/API.md).

## Limits

- The services have no login and accept requests from any origin. Run them in a trusted network, not on the public internet.
- Masking depends on the language model and can miss personal data. Check the result before you share a text.
- Sessions are stored as files and are not deleted automatically.

## Project structure

```
services/image/    detect, imggen, vqa
services/text/     pii-masking, quiz-generator, template-rewrite, info-cards
services/table/    chart-generator, table-analyzer
frontend/          web interface
examples/          sample requests and data
docs/              API examples
```
