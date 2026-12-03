# 💰 AI Finance Advisor – Smart Expense Tracker

An AI-powered personal finance management application designed to help users track expenses, manage budgets, monitor savings goals, and understand their spending habits through intelligent financial insights and analytics.

## 🚀 Project Overview

AI Finance Advisor is a full-stack web application that simplifies personal financial management.

It combines expense tracking, budget planning, receipt scanning, financial analytics, and AI-powered assistance in one platform.

The application helps users understand where their money goes, identify spending patterns, and make better financial decisions.

## ✨ Features

### 📊 1. Smart Dashboard

- Real-time expense statistics.
- Total expense overview.
- Category-wise expense breakdown.
- Interactive financial charts.
- Quick expense entry.

### 💳 2. Expense Management

- Add new expenses.
- Update existing expenses.
- Delete expenses.
- Organize expenses by category.
- Filter expenses by date.
- Track spending history.

### 💰 3. Budget Planning

- Create monthly budgets.
- Set category-wise spending limits.
- Monitor budget utilization.
- Compare budget and actual expenses.
- Track spending progress.

### 🎯 4. Savings Goals

- Create personal savings goals.
- Track savings progress.
- Monitor financial targets.
- View goal completion status.
- Manage financial milestones.

### 🧾 5. Receipt Scanner (OCR)

- Upload receipt images.
- Extract text using Tesseract OCR.
- Process receipt information.
- Reduce manual expense entry.

### 🤖 6. AI Financial Assistant

- AI-powered financial assistance.
- Smart spending analysis.
- Personalized financial insights.
- Spending pattern analysis.
- Financial guidance using the GROQ API.

### 📈 7. Financial Analytics

- Visual expense analytics.
- Category-wise spending analysis.
- Spending trends.
- Monthly financial summaries.
- Interactive charts and graphs.

### 📅 8. Spending Heatmap

- Calendar-based spending visualization.
- Daily expense intensity.
- Monthly spending overview.
- Identify high-spending days.

### 🧠 9. Behavioral Analysis

- Analyze spending patterns.
- Financial health insights.
- Identify spending habits.
- Predictive financial insights.

### 🏆 10. Achievements

- Financial milestone tracking.
- Achievement progress.
- Gamified financial experience.

### 🔐 11. Authentication & Security

- User registration and login.
- JWT-based authentication.
- Password hashing.
- User-specific data management.
- Protected API endpoints.

## 🛠️ Technology Stack

### Frontend

- HTML5
- CSS3
- JavaScript
- React (where used in the frontend implementation)

### Backend

- Python
- FastAPI
- Uvicorn
- Pydantic

### Database

- SQLite
- SQL-based data management

### AI & OCR

- GROQ API
- Tesseract OCR
- Pytesseract
- Pillow

### Authentication

- JWT
- Password Hashing
- Google OAuth (where configured)

### Development Tools

- Visual Studio Code
- Git & GitHub
- Postman
- Python Virtual Environment

## 🏗️ Project Architecture

```text
AI-Finance-Advisor/
│
├── backend/
│   ├── api/
│   │   ├── achievements.py
│   │   ├── ai.py
│   │   ├── analysis.py
│   │   ├── auth.py
│   │   ├── budgets.py
│   │   ├── dashboard.py
│   │   ├── expenses.py
│   │   └── goals.py
│   │
│   ├── __init__.py
│   ├── auth.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   └── utils.py
│
├── frontend/
│   ├── js/
│   │   ├── login.js
│   │   └── script.js
│   │
│   ├── index.html
│   ├── login.html
│   ├── signup.html
│   └── style.css
│
├── requirements.txt
├── run_server.py
├── serve_frontend.py
├── start_server.py
├── start_server.bat
├── start_all.bat
├── start.ps1
├── test_backend.py
├── check_users.py
├── .gitignore
└── README.md
```

## ⚙️ Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/sujankakadiya/AI-Finance-Advisor.git
```

### 2. Navigate to Project Directory

```bash
cd AI-Finance-Advisor
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate Virtual Environment

Windows:

```bash
venv\Scripts\activate
```

Linux / macOS:

```bash
source venv/bin/activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure Environment Variables

Create the required environment configuration file according to the backend configuration.

Example:

```env
GROQ_API_KEY=your_groq_api_key
JWT_SECRET_KEY=your_secure_secret
GOOGLE_CLIENT_ID=your_google_client_id
```

Use only the environment variables actually required by your application.

**Important:** Never upload API keys, passwords, tokens, or other sensitive credentials to GitHub.

### 7. Run the Backend

Recommended:

```bash
python start_server.py
```

Alternative:

```bash
python run_server.py
```

Or use Uvicorn directly:

```bash
uvicorn backend.main:app --reload
```

### 8. Access the Application

Frontend:

```text
Open frontend/index.html
```

Backend API:

```text
http://127.0.0.1:8000
```

API Documentation:

```text
http://127.0.0.1:8000/docs
```

## 🔑 Environment Variables

Keep all sensitive configuration in environment variables.

| Variable         | Purpose                    |
| ---------------- | -------------------------- |
| GROQ_API_KEY     | AI Assistant integration   |
| JWT_SECRET_KEY   | JWT authentication         |
| GOOGLE_CLIENT_ID | Google OAuth configuration |

The exact variable names must match the backend implementation.

## 🧪 Testing

Run backend tests:

```bash
python test_backend.py
```

Check the backend API documentation:

```text
http://127.0.0.1:8000/docs
```

## 🔒 Security Best Practices

- Never commit `.env` or `key.env` files.
- Never expose API keys in frontend JavaScript.
- Use secure password hashing.
- Protect authentication tokens.
- Validate API inputs.
- Restrict access to user-specific financial data.
- Configure production CORS carefully.
- Use HTTPS in production.
- Keep dependencies updated.

## 🚀 Future Improvements

- Production PostgreSQL database.
- Advanced financial analytics.
- Improved AI-based financial recommendations.
- Automated recurring expense tracking.
- Advanced financial reports.
- Cloud-based receipt storage.
- Production deployment.
- Automated CI/CD pipeline.

## 🌐 Deployment

The application is being prepared for production deployment.

Deployment architecture and production database configuration will be documented after implementation and testing.

## 👨‍💻 Developer

**Sujan Kakadiya**

Computer Engineering Student

GitHub: https://github.com/sujankakadiya

## 📄 License

This project does not currently include a formal license.

---

⭐ If you find this project interesting, consider starring the repository!

**AI Finance Advisor – Make Smarter Financial Decisions.**
