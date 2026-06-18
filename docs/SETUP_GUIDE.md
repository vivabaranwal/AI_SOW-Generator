# Setup Guide: AI SOW Generator

This guide details the steps required to set up and run the Brainvire AI SOW Generator application, including both the FastAPI backend and the Streamlit frontend.

---

## Prerequisites
- Python 3.8 or higher installed on your system.
- Access keys for:
  - **Google Gemini API** (for AI SOW extraction)
  - **Pinecone API** (for similarity matching with past projects)

---

## 1. Environment Setup

### Clone and Navigate to the Repository
Open your terminal (PowerShell, CMD, or bash) and navigate to the project directory:
```bash
cd c:/Users/Viva/aiSOW
```

### Create and Activate Virtual Environment
We recommend using a Python virtual environment to manage dependencies:

**On Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**On Windows (CMD):**
```cmd
python -m venv venv
.\venv\Scripts\activate.bat
```

**On macOS/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

---

## 2. Install Dependencies

### Backend Dependencies
Ensure the virtual environment is active, then install the backend packages (if not already done):
```bash
pip install -r app/requirements.txt
```
*(Note: If `app/requirements.txt` does not exist or has a different name, install standard requirements for FastAPI, LangGraph, langchain-google-genai, and pinecone-client).*

### Frontend Dependencies
Install the required frontend dependencies using `requirements.txt`:
```bash
pip install -r requirements.txt
```

---

## 3. Configuration

1. Copy the `.env.template` file to create a `.env` file in the root of the project:
   ```bash
   cp .env.template .env
   ```
2. Open `.env` and fill in the required environment variables:
   ```env
   # API Keys
   GEMINI_API_KEY=your_gemini_api_key_here
   PINECONE_API_KEY=your_pinecone_api_key_here
   
   # Backend & Frontend Config
   BACKEND_API_URL=http://127.0.0.1:8000
   PORT=8501
   ```

---

## 4. Run the Application

To run the complete application, you will need to start both the FastAPI backend and the Streamlit frontend.

### Step A: Start the FastAPI Backend
In your active terminal:
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
You can verify the backend is running by opening your browser and visiting `http://127.0.0.1:8000/`. You should see:
```json
{"status": "healthy", "service": "SOW Generator API"}
```

### Step B: Start the Streamlit Frontend
Open a **new terminal tab/window**, navigate to the project directory, activate the virtual environment, and run:
```bash
streamlit run frontend.py --server.port 8501
```
The application will start, and a browser window should automatically open at `http://localhost:8501`.

---

## 🔧 Troubleshooting

- **Connection Error**: If the frontend displays `Connection Error: Cannot reach the backend`, check that the FastAPI server is running on port `8000` and the sidebar URL matches exactly.
- **Port Conflict**: If port `8501` is already in use by another Streamlit application, it will prompt to run on the next available port. Update your config accordingly.
- **Missing API Keys**: Ensure `GEMINI_API_KEY` and `PINECONE_API_KEY` are defined in the `.env` file in the root directory.
