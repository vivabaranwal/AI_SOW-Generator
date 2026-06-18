# AI SOW Generator (Brainvire Technology)

An enterprise-grade, AI-powered **Statement of Work (SOW) Generator** that converts meeting transcripts and discussions into professional, structured SOW documents in seconds.

Built using **FastAPI, Streamlit, LangGraph, and Google Gemini 2.5 Flash**, the system leverages vector retrieval (Pinecone) of historical company projects to recommend domain-aligned technology stacks.

---

## 🚀 Key Features

- **💼 Brand Identity**: Polished Brainvire theme with custom animations and typography.
- **☀️/🌙 Theme Switcher**: Instant Light & Dark mode rendering through dynamic CSS injection.
- **🏥 Health Checks**: Integrated backend connectivity checking directly in the sidebar.
- **📝 Real-time Validation**: Input checks for length and character counts before LLM submission.
- **🎯 Structured Outputs**: Extraction of Project Name, Domain, Scope, Core Features, and Recommended Tech Stack.
- **📋 Clipboard Integration**: Built-in one-click copy of JSON outputs.
- **💾 Dual Exports**: One-click download of generated SOWs as formatted `.txt` files or structured `.json` datasets.
- **📱 Responsive Layout**: Adapts automatically to desktop, tablet, and mobile browsers.

---

## 📁 Project Structure

```
aiSOW/
├── app/                        # FastAPI Backend Application
│   ├── main.py                 # API Entrypoint (Port 8000)
│   ├── core/                   # State, Schemas, Configurations
│   └── graph/                  # LangGraph Workflow & Node Logic
├── frontend.py                 # Streamlit Frontend (Port 8501)
├── requirements.txt            # Python Frontend Dependencies
├── SETUP_GUIDE.md              # Installation & Running Instructions
├── QUICK_START.md              # Command Quick Reference
├── FRONTEND_DOCUMENTATION.md   # Design System & Technical Specs
└── .env.template               # Template for Environment Variables
```

---

## ⚡ Quick Start

### 1. Configure the Environment
Create a `.env` file in the root folder (using `.env.template` as a model) and fill in your credentials:
```env
GEMINI_API_KEY=your_google_gemini_key
PINECONE_API_KEY=your_pinecone_key
BACKEND_API_URL=http://127.0.0.1:8000
```

### 2. Run the Application (2 Steps)

**Step A (Terminal 1) - Start the Backend:**
```bash
uvicorn app.main:app --reload
```

**Step B (Terminal 2) - Start the Frontend:**
```bash
streamlit run frontend.py
```

*Visit `http://localhost:8501` to use the application.*

---

## 📖 Additional Documentation
- [Setup Guide](file:///c:/Users/Viva/aiSOW/SETUP_GUIDE.md) - Complete virtual environment, dependency, and environment config instructions.
- [Frontend Documentation](file:///c:/Users/Viva/aiSOW/FRONTEND_DOCUMENTATION.md) - Deep dive into CSS variables, theme toggling logic, validations, and responsive rendering grids.
