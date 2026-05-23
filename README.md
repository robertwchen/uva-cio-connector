[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/F1hjDb63)

# CIO Management Platform

This is a Django web application for discovering, managing, and connecting with Clubs and Interest Organizations (CIOs) at UVA.

## Features

- **CIO Discovery** - Browse and search clubs by category, size, time commitment, etc.
- **Bookmarks** - Save organizations you are interested in
- **CIO Management** - Club executives can create and edit organization details to be shown to others
- **Executive Management** - Assign and manage club leadership roles
- **User Messaging** - Real-time messaging between any two users
- **Role-Based Access Control** - Three different levels of roles:
  - `standard_user` - Regular platform users
  - `club_exec` - Club leadership
  - `user_admin` - Administrators (isolated interface)
- **Admin Dashboard** - User admins can view and manage user roles

## Technologies Used

- Python
- Django
- SQLite (local) / PostgreSQL (production)
- Google OAuth (django-allauth)
- Github Actions (CI/CD)
- Heroku (Deployment PaaS)

## Setup

1. **Clone and navigate to project**
   ```bash
   cd project-a-07
   ```

2. **Create and activate virtual environment**
   ```bash
   python -m venv venv
   source venv/Scripts/activate  # Windows
   source venv/bin/activate       # macOS/Linux
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Apply migrations**
   ```bash
   python manage.py migrate
   ```

5. **Run development server**
   ```bash
   python manage.py runserver
   ```

 The site should be available at `http://127.0.0.1:8000/`.
