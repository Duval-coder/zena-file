# GCE Revision Hub

A Cameroon-focused GCE O-Level and A-Level revision workspace built with Flask, HTML, CSS, JavaScript, and MySQL/XAMPP support.

## Quick start on Windows

1. Open PowerShell in this folder.
2. Run `Set-ExecutionPolicy -Scope Process Bypass` if scripts are blocked.
3. Run `./setup.ps1` to create `.venv` and install dependencies.
4. Start MySQL in XAMPP. Import `schema.sql` in phpMyAdmin when you want persistent data.
5. Copy `.env.example` to `.env`. Set `MYSQL_HOST=127.0.0.1` for XAMPP; leave it blank for the local demo fallback.
6. Add `MISTRAL_API_KEY` to `.env` to enable live Mistral tutoring. The built-in starter tutor works without a key.
7. Run `./run.ps1`, then open http://127.0.0.1:5000.

## Included now

- Responsive original landing dashboard for desktop and mobile
- English/French interface switch with local persistence
- Light/night mode with local persistence
- Past-paper catalogue with search and level filtering
- Downloadable offline study copies through a Flask route
- Quick quiz with score feedback
- Tutor chat endpoint with Mistral API integration and offline fallback
- MySQL schema for users, subjects, resources, quiz attempts, and study tasks
- Secure configuration kept in environment variables

The sample paper files are deliberately placeholders. Replace them with permitted, attributed GCE resources before production use.


## Quiz and Mistral fixes

- Each built-in subject now exposes exactly 30 ready-to-use questions.
- Practice uses an in-page responsive quiz instead of browser `prompt()` dialogs.
- Quiz questions can be filtered by subject and submitted for a real score.
- Added an optional **Generate AI sample** action backed by Mistral.
- Mistral errors now return the useful API status/detail instead of failing silently.
- Dark mode explicitly styles quiz text, controls, options, inputs, and generated content for contrast.
- The main layout uses the full browser width while remaining responsive on tablets and phones.

Mistral's current Chat Completions API is `POST /v1/chat/completions`, with `model` and `messages` in the JSON body. `mistral-small-latest` is a valid model name shown in Mistral's current documentation. See the official docs for setup and API-key creation.


## New in this version

- Added a dedicated **Mistral AI** page at `/mistral`.
- Added all current Cameroon GCE General Education O-Level subjects (21) and A-Level subjects (20) to the subject selectors. The GCE Board confirms 21 O-Level subjects; current subject results and 2025 registration records show the 20 A-Level subjects used here. citeturn0search2turn2search1turn2search6
- Online papers and generated quizzes explicitly prohibit LaTeX.
- Mathematics uses readable Unicode/plain equations such as `x² + 2x + 1 = 0`, `v = u + at`, `√25 = 5`.
- Chemistry uses chemical formulas such as `H₂O`, `CO₂`, `H₂SO₄`, `NaOH`, `CaCO₃`, with no LaTeX.
- Mistral-generated quizzes can request up to 30 questions.
- The existing built-in 30-question banks remain available where present; other subjects generate 30 original questions through Mistral when `MISTRAL_API_KEY` is configured.

The subject lists are aligned with Cameroon GCE General Education rather than TVEE. The GCE Board states that GCE O-Level has 21 subjects and permits up to 11 entries, while A-Level permits up to 5 subjects. citeturn0search1turn0search2

## Full-screen layout update
The latest build uses the full browser width on desktop instead of the previous
1240px container. The Practice, Planner, Groups, Mistral, Library, and shared
navigation layouts are responsive and collapse to one column on smaller screens.

The distributable ZIP intentionally does not include a populated `.env` file.
Copy `.env.example` to `.env` and add your own `MISTRAL_API_KEY` before using
Mistral-powered features.
