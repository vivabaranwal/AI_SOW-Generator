# Quick Start Guide: AI SOW Generator

Follow these two quick commands to get the application up and running.

### Prerequisites
1. Ensure your `.env` file exists in the root directory and contains active credentials:
   ```env
   GEMINI_API_KEY=your_key
   PINECONE_API_KEY=your_key
   ```
2. Activate your virtual environment:
   ```bash
   # Windows PowerShell
   .\venv\Scripts\Activate.ps1
   ```

---

### Command 1: Run the Backend API
Start the FastAPI server (Port 8000):
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Command 2: Run the Frontend App
Start the Streamlit interface in a new terminal window (Port 8501):
```bash
streamlit run frontend.py --server.port 8501
```

*Open your browser to `http://localhost:8501` to use the tool.*
