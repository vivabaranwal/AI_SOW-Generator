# Frontend Documentation - AI SOW Generator

This document provides a comprehensive technical overview of the Streamlit frontend built for the **Brainvire AI SOW Generator**.

---

## 🏗️ Architecture Overview

The system is split into two primary components:
1. **FastAPI Backend (`app/main.py`)**: Runs the LangGraph processing workflow, queries Pinecone for past reference projects, invokes Google Gemini, and returns SOW outputs.
2. **Streamlit Frontend (`frontend.py`)**: A premium dashboard designed to validate client transcript inputs, communicate with the API, display formatted SOW modules, and support SOW exporting.

```
┌─────────────────┐        API Request (POST)        ┌─────────────────┐
│                 ├─────────────────────────────────>│                 │
│    Streamlit    │                                  │     FastAPI     │
│    Frontend     │<─────────────────────────────────┤     Backend     │
│  (frontend.py)  │     JSON SOW Response            │  (app/main.py)  │
└─────────────────┘                                  └─────────────────┘
```

---

## 🎨 Design System

To match Brainvire Technology's corporate standard, we bypass default Streamlit component stylings in favor of a polished, bespoke corporate aesthetic using custom CSS variables injected directly into the page.

### Color Tokens

```css
/* Color Palette */
--primary-blue: #0066CC;       /* Primary Actions & Highlights */
--light-blue: #E8F0FF;         /* Gentle Background Container Fills */
--secondary-blue: #1E90FF;     /* Interactive Hover States */
--accent-blue: #4DA6FF;        /* Card Accent Left Borders */
--dark-grey: #2C3E50;          /* High contrast primary text */
--medium-grey: #95A5A6;        /* Subtle labels and captions */
--light-grey: #ECF0F3;         /* Separators and standard borders */
--pale-grey: #F8F9FA;          /* Inactive container backgrounds */
--white: #FFFFFF;              /* Default main canvas fill */

/* Alert States */
--success: #10B981;            /* Process complete states */
--warning: #F59E0B;            /* Input validation warnings */
--error: #EF4444;              /* Connection or API errors */
```

### Typography Scale (Segoe UI)
- **H1 (Header Title)**: `2.5rem` (40px) | Bold | Dark Grey or Primary Blue
- **H2 (Section Titles)**: `1.75rem` (28px) | Semi-Bold | Dark Grey
- **H3 (Card Subsections)**: `1.35rem` (21px) | Semi-Bold | Dark Grey
- **Body Text**: `1.0rem` (16px) | Regular | Line height `1.6` | Medium Grey
- **Captions & Labels**: `0.85rem` (13.6px) | Medium | Medium Grey

### Component Elevation & Shapes
- **Borders**: `1.5px solid var(--border-color)`
- **Border Radii**:
  - `6px` for small input controls
  - `8px` for buttons and inputs
  - `12px` for output cards
  - `16px` for main branding header
- **Elevations (Shadows)**:
  - Base: `0 4px 12px rgba(0, 102, 204, 0.1)`
  - Hover: `0 8px 24px rgba(0, 102, 204, 0.2)`

---

## ☀️ Dynamic Light & Dark Mode

Streamlit runs in sandboxed contexts where theme preferences are loaded from `.streamlit/config.toml` or OS preferences. To provide a high-fidelity **instant switcher** that matches corporate styling, `frontend.py` implements a hybrid system:

1. **Theme State**: The selected theme is stored in `st.session_state.theme` (defaults to `"light"`).
2. **CSS Overrides Injection**: A conditional CSS script blocks default styling and updates CSS color variables based on the active theme:
   - In Dark mode, the background color switches to `#111827`, primary text changes to `#F3F4F6`, cards use `#1F2937`, and shadows adapt accordingly.
   - Transitions are set to `0.3s ease-in-out` for a smooth visual shift.

---

## ⚡ Components & User Flow

### 1. Header & Branding Banner
Displays the company branding at the top. Formatted as an elevated banner containing the 💼 briefcase icon, `Brainvire` tag, product title, and a professional subtitle. Styled with a linear gradient background.

### 2. Collapsible Left Sidebar Panel
Serves as the main control center:
- **Theme Selection**: Toggle buttons (☀️ Light / 🌙 Dark) to switch styling.
- **API Setup**: Input field to set the target FastAPI URL (e.g. `http://127.0.0.1:8000`).
- **Health Check Engine**: Auto-checks server status on load and features a 30-second TTL cache for status verification.
- **Status Box**: Summarizes project generation states and prints generation timestamps.

### 3. Transcript Input Area
The text area input is designed for copy-pasted meeting logs:
- **Validation**: Enforces checks for empty inputs, a minimum length of 50 characters, and a maximum limit of 10,000 characters.
- **Buttons Row**: Features the primary **✨ Generate SOW** action button and a secondary **🗑️ Clear** utility button.

### 4. Processing Spinner & Animations
- Triggers a custom `⏳ Generating SOW...` animation spinner while loading.
- Triggers a standard confetti burst overlay upon success to improve user satisfaction.

### 5. SOW Results View
Fades in responsive cards with a left blue highlight bar representing extracted attributes:
- **Project Name Card (50% desktop width)**
- **Domain Card (50% desktop width)**
- **Scope Summary Card (50% desktop width)**
- **Core Features (Full width)**: Auto-numbered sequence.
- **Recommended Tech Stack (Full width)**: Renders a 3-column layout on desktop separating Frontend, Backend, and DevOps/Database packages.

### 6. JSON Viewer & Clipboard Utility
- Embedded JSON schema block collapsible under a Streamlit expander.
- Syntax highlighting and vertical scrolling constraint of `500px`.
- Dedicated **📋 Copy JSON** button leveraging Streamlit's built-in clipboard copying.

### 7. File Exports
- **Download as JSON**: Downloads raw API outputs formatted as `sow_{timestamp}.json`.
- **Download as Text**: Generates clean, human-readable SOW text reports formatted as `sow_{timestamp}.txt`.

---

## 🔌 API Integration Details

All endpoints are queried using Python's `requests` package:

### Health Check
- **Endpoint**: `GET /`
- **Timeout**: `5.0s`
- **Output**: Validates HTTP `200` status.

### SOW Generation
- **Endpoint**: `POST /api/generate-sow`
- **Payload**:
  ```json
  { "transcript": "<TRANSCRIPT_CONTENT>" }
  ```
- **Timeout**: `60.0s` (to account for deep LLM retrieval and pipeline execution).
- **Backend Response Model Mapping**:
  The frontend is designed to read either `response.json()["data"]` or `response.json()["sow"]` and gracefully maps both `recommended_tech_stack` and `tech_stack` arrays.

---

## ⚠️ Validation & Error Matrix

| Scenario | Indicator | User Feedback Message |
| :--- | :--- | :--- |
| Empty Input | Warning | `⚠️ Transcript cannot be empty. Please provide a transcript to generate SOW.` |
| Length < 50 | Warning | `⚠️ Transcript is too short. Please provide at least 50 characters.` |
| Length > 10000 | Warning | `⚠️ Transcript is too long. Please keep it under 10,000 characters.` |
| Port Closed / Backend Down | Error | `🔌 Connection Error: Cannot reach the backend at {url}. Please check if it's running.` |
| Network Timeout | Error | `⏱️ Request timed out. The backend took too long to respond. Please try again.` |
| API 4xx/5xx | Error | `❌ Backend Error (HTTP {status_code}): {detail_message}` |
| Unknown Failures | Error | `❌ Unexpected Error: {error_details}` |
