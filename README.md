# ClueCraft

### Building Understanding One Clue at a Time.

ClueCraft is an AI-powered interactive learning platform designed to help beginners understand programming concepts through guided problem-solving rather than simply providing answers.

Instead of immediately showing solutions, ClueCraft encourages learners to think independently through progressive hints, concept explanations, code examples, and detailed solution walkthroughs.

---

## 🎯 Problem Statement

Many beginner programmers struggle to solve coding problems independently. Traditional learning platforms often provide direct solutions, which can limit logical thinking and problem-solving skills.

ClueCraft addresses this challenge by acting as a personal programming tutor that guides learners step by step.

## 💡 Our Solution

ClueCraft uses AI-powered progressive hints to make programming easier and more interactive.

The platform follows a learning-first approach:

1. Select a programming problem.
2. Understand the underlying programming concept.
3. Attempt to write the solution.
4. Request hints when stuck.
5. Receive progressively more detailed guidance.
6. View the complete solution with an explanation if needed.
7. Practice with follow-up questions.

The goal is not just to solve a problem but to understand how and why the solution works.

---

## ✨ Key Features

- **Beginner-Friendly Learning:** Designed especially for students who are new to programming.
- **Curated C Programming Problems:** Practice fundamental C programming concepts.
- **Concept Explanations:** Understand the concepts required before attempting a problem.
- **Progressive AI Hints:** Receive hints ranging from general guidance to more specific suggestions.
- **Solution Walkthrough:** Get a complete solution with a step-by-step explanation when needed.
- **Interactive Coding Interface:** Write and submit code through a coding-style interface.
- **Follow-up Practice:** Reinforce understanding through additional questions.
- **AI-Powered Assistance:** Uses the Google Gemini API for contextual learning guidance.
- **No Registration Required:** Start learning without creating an account.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| FastAPI | Backend API framework |
| HTML | Frontend structure |
| CSS | Frontend styling |
| JavaScript | Frontend functionality |
| Monaco Editor | Code editing interface |
| Google Gemini API | AI-powered hints and explanations |
| Uvicorn | ASGI server |
| Git & GitHub | Version control |

---

## 📁 Project Structure

```text
ClueCraft/
│
├── backend/
│   ├── app/
│   └── main.py
│
├── frontend/
│
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

---

## ⚙️ Installation and Setup

### Prerequisites

Make sure you have installed:

- Python 3.10 or above
- pip
- Git
- Visual Studio Code
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/vaishnavirokade10/ClueCraft.git
```

### 2. Navigate to the Project Directory

```bash
cd ClueCraft
```

### 3. Create a Virtual Environment

```bash
python -m venv .venv
```

### 4. Activate the Virtual Environment

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again.

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure Environment Variables

Create a `.env` file using the provided example:

```powershell
Copy-Item .env.example .env
```

Add your Google Gemini API key to the `.env` file:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Get your API key from:

https://aistudio.google.com/apikey

**Important:** Never upload your actual `.env` file or API key to GitHub.

### 7. Run the Application

Start the FastAPI development server:

```bash
uvicorn backend.app.main:app --reload
```
### 8. Open ClueCraft

Once the server starts, open:

| Page | URL |
|---|---|
| ClueCraft Application | http://127.0.0.1:8000 |
| API Documentation | http://127.0.0.1:8000/docs |
| Health Check | http://127.0.0.1:8000/api/health |

---

## 💻 How to Use

1. Open the ClueCraft application.
2. Click **Start Learning**.
3. Enter your name to begin.
4. Select a C programming problem.
5. Read the concept explanation.
6. Try solving the problem in the coding workspace.
7. Request progressive hints whenever you need help.
8. View the complete solution and explanation if required.
9. Attempt follow-up questions to check your understanding.

---

## 🌐 Internet Requirements

ClueCraft requires an internet connection for:

- Google Gemini API requests.
- Loading the Monaco Editor from the jsDelivr CDN.

If the Monaco Editor cannot load, the workspace displays an error instead of falling back to a plain textarea.

---

## 🎓 Target Audience

- College students studying programming fundamentals.
- Students preparing for coding assessments.
- Learners who want to improve logical thinking and problem-solving skills.

---

## 🌱 Future Enhancements

- Support for additional programming languages.
- More curated coding challenges.
- Personalized learning recommendations.
- Learning progress tracking.
- Additional AI-powered practice exercises.
- Improved code evaluation and feedback.

---

## 🏆 Hackathon Project

**Event:** Homingo Hack Days 2026  
**Track:** C3 – A Tutor for Every Learner  
**Project:** ClueCraft  
**Tagline:** Building Understanding One Clue at a Time.

---

## 👩‍💻 Team

Developed as a hackathon project with the vision of making programming education more interactive, accessible, and understanding-focused.

---

## 📄 License

This project is developed for educational and hackathon purposes.
