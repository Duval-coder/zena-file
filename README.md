# GCE Revision Hub

A Cameroon-focused study platform for GCE O-Level and A-Level learners. The app brings together past-paper access, AI tutoring, practice quizzes, planning, and study-group coordination in one place.

## Features

- Past paper library with subject and level filters
- AI tutor endpoint with English/French support and offline fallback
- Quiz generation and grading workflow
- Study planner for daily tasks
- Group chat and member management
- Dark mode and responsive layout for desktop and mobile

## Tech stack

- Python 3
- Flask
- SQLite for local app data
- JavaScript and HTML templates
- Mistral API integration for AI features

## Project structure

- `app.py` — Flask app, routes, and business logic
- `schema.sql` — database schema for local persistence
- `static/` — CSS and JavaScript assets
- `templates/` — HTML pages
- `requirements.txt` — Python dependencies
- `run.ps1` and `setup.ps1` — Windows helper scripts

## Quick start

1. Open PowerShell in the project folder.
2. Create and activate a virtual environment if needed.
3. Install dependencies:
   `pip install -r requirements.txt`
4. Create a `.env` file with at least:
   - `SECRET_KEY=your-secret-key`
   - `MISTRAL_API_KEY=your-key` (optional but recommended for full AI features)
5. Start the app:
   `python app.py`
6. Open `http://127.0.0.1:5000` in a browser.

## Environment variables

- `SECRET_KEY` — Flask session secret
- `MISTRAL_API_KEY` — API key for Mistral-powered tutoring and content generation
- `MISTRAL_MODEL` — optional model override, default: `mistral-small-latest`

## Notes

- The built-in starter tutor works even without an API key.
- Generated papers and quizzes intentionally avoid LaTeX and use readable plain text formatting.
- For production use, replace placeholder paper content and review any educational licensing requirements before distributing materials.

## License

This project is intended for educational use within the repository context. Check local institutional and licensing requirements before publishing or redistributing exam materials.

