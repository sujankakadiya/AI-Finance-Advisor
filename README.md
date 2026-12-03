# 💰 Smart Expense Tracker

A full-featured expense tracking application with AI-powered insights, budget planning, and comprehensive analytics.

## 🚀 Quick Start

### Method 1: Using the startup script (Recommended)

```bash
python start_server.py
```

### Method 2: Using the simple runner

```bash
python run_server.py
```

### Method 3: Using batch file (Windows)

```bash
start_server.bat
```

### Method 4: Direct uvicorn (if above methods don't work)  <!-- cspell:disable-line -->

```bash
set PYTHONPATH=%CD%  # cspell:disable-line
uvicorn backend.main:app --host 127.0.0.1 --port 8000  # cspell:disable-line
```

## 📋 Prerequisites

- Python 3.8 or higher
- pip (Python package installer)

## 🔧 Installation

1. **Clone or download the project**
2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables** (optional):
   - Copy `key.env.example` to `key.env` if it exists
   - Add your API keys for enhanced features

## 🌐 Access the Application

1. **Start the backend server** using one of the methods above
2. **Open your web browser** and go to:
   - Frontend: Open `frontend/index.html` in your browser
   - API Documentation: <http://127.0.0.1:8000/docs>
   - API Health Check: <http://127.0.0.1:8000/health>

## ✨ Features

### 📊 **Dashboard**

- Real-time expense statistics
- Quick expense entry form
- Category breakdown charts

### 📈 **Expense Management**

- Add, edit, delete expenses
- Category-based organization
- Date-based filtering and sorting

### 💰 **Budget Planning**

- Set monthly budgets by category
- Visual progress tracking
- Budget vs. actual spending comparison

### 🎯 **Savings Goals**

- Create and track financial goals
- Progress visualization
- Deadline tracking with daily targets

### 🤖 **AI Assistant**

- Smart spending analysis
- Personalized financial advice
- Spending pattern detection
- Future expense predictions

### 📅 **Spending Heatmap**

- Calendar view of daily spending
- Visual spending intensity
- Monthly navigation

### 🧠 **Behavior Analysis**

- Spending pattern detection
- Financial health scoring
- Predictive analytics
- Behavioral insights

### 📊 **Visualize Trends**

- Interactive charts and graphs
- Multiple time period views
- Category analysis
- Trend identification

### 🏆 **Achievements**

- Financial milestone tracking
- Gamified experience  <!-- cspell:disable-line -->
- Progress badges

## 🔧 Troubleshooting

### Common Issues

1. **"No module named 'backend'" error:**
   - Use `python start_server.py` instead of `python backend/main.py`
   - Or set PYTHONPATH: `set PYTHONPATH=%CD%` (Windows) or `export PYTHONPATH=$(pwd)` (Linux/Mac)  <!-- cspell:disable-line -->

2. **Import errors:**
   - Install dependencies: `pip install -r requirements.txt`
   - Check Python version: `python --version` (should be 3.8+)

3. **Port already in use:**
   - Change port in the startup script or use: `uvicorn backend.main:app --port 8001`  <!-- cspell:disable-line -->

4. **Frontend not loading:**
   - Make sure the backend server is running
   - Check browser console for errors
   - Try opening `frontend/index.html` directly in browser

## 🧪 Testing

### Test Backend

```bash
python test_backend.py
```

### Test Frontend

Open `test_frontend.html` in your browser

## 📁 Project Structure

```text
expense-tracker/
├── backend/                 # Backend API server
│   ├── api/                # API endpoints
│   ├── main.py            # FastAPI application
│   ├── database.py        # Database management
│   ├── auth.py           # Authentication
│   ├── models.py         # Data models
│   └── utils.py          # Utility functions
├── frontend/              # Frontend web application
│   ├── index.html        # Main application
│   ├── login.html        # Login page
│   ├── signup.html       # Signup page  <!-- cspell:disable-line -->
│   ├── style.css         # Styles
│   └── js/
│       └── script.js     # Application logic
├── data/                 # User databases (auto-created)
├── requirements.txt      # Python dependencies
├── start_server.py      # Server startup script
└── README.md           # This file
```

## � Security Features

- JWT-based authentication
- User-specific data isolation
- Password hashing
- Secure API endpoints

## 🎨 UI Features

- Responsive design (works on mobile, tablet, desktop)
- Dark/light theme toggle
- Interactive charts and visualizations
- Modern, clean interface
- Real-time updates

## � Mobile Support

The application is fully responsive and works great on:

- 📱 Mobile phones
- 📱 Tablets
- 💻 Desktop computers

## 🚀 Production Deployment

For production deployment, consider:

- Using a production WSGI server (gunicorn)  <!-- cspell:disable-line -->
- Setting up a reverse proxy (nginx)
- Using a production database (PostgreSQL)
- Implementing proper logging
- Setting up SSL certificates

## 📄 License

This project is open source and available under the MIT License.

## 🤝 Contributing

Feel free to submit issues, feature requests, or pull requests to improve the application.

---

## Happy expense tracking! 💰📊
