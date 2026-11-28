# HireSignal: Complete Beginner Guide

This guide takes you from **zip file → running on your laptop → on GitHub → live on the internet**.
Do the parts in order. Each step says **what to do** and **why**.

> 💡 Commands go in the **terminal** (the black text window at the bottom of VS Code).
> Copy them exactly. Windows and Mac commands are shown separately where they differ.

---

## Part 0: Understand what you have (5 minutes of reading)

Your project has two halves that talk to each other:

```
 FRONTEND (what users see)              BACKEND (the brain)                 DATABASE (the memory)
 React website  ── asks over HTTP ──►   FastAPI server  ── reads/writes ──► SQLite (laptop)
 localhost:5173                         localhost:8000                      PostgreSQL (internet)
```

| Folder / file | What's inside |
|---|---|
| `backend/app/main.py` | Starts the server and connects all the pieces |
| `backend/app/models.py` | Database tables: users, jobs, profiles, interactions |
| `backend/app/routers/` | The API endpoints (URLs the frontend calls) |
| `backend/app/services/skills.py` | Skill list + finds skills in text |
| `backend/app/services/resume_parser.py` | Reads a resume PDF |
| `backend/app/services/embeddings.py` | Turns text into numbers so we can compare meaning |
| `backend/app/services/recommender.py` | ⭐ The two-stage recommender (most important file) |
| `backend/app/services/scam_detector.py` | Fake-job detection |
| `backend/scripts/` | Helper programs: add sample jobs, train models |
| `backend/tests/` | Automatic tests that check everything works |
| `frontend/src/pages/` | One file per page of the website |
| `.github/workflows/ci.yml` | Makes GitHub run your tests on every push |

---

## Part 1: Install the tools (one time only, ~30 min)

Install these four things. Use the default options in every installer.

1. **VS Code** (the code editor): https://code.visualstudio.com
2. **Python 3.12**: https://www.python.org/downloads/release/python-3128/
   - ⚠️ **Windows:** on the first installer screen, **tick "Add python.exe to PATH"**. This is very important.
   - Use **3.12**, not the newest version. Some ML libraries aren't ready for brand-new Python versions yet.
3. **Node.js 22 LTS** (runs the frontend): https://nodejs.org
4. **Git** (saves versions of your code): https://git-scm.com/downloads
5. Create a free **GitHub** account: https://github.com

**Check that everything installed.** Open VS Code → menu **Terminal → New Terminal**, then type:
```bash
python --version      # should say Python 3.12.x   (Mac: use python3 --version)
node --version        # should say v22.x
git --version         # should say git version 2.x
```
If a command says "not recognized", close VS Code completely, open it again, and retry.
If Python still isn't found on Windows, reinstall it and make sure you tick "Add to PATH".

---

## Part 2: Open the project in VS Code (5 min)

1. **Unzip** `hiresignal.zip` somewhere simple, like `Documents\hiresignal`.
   *(Avoid folders with spaces or OneDrive folders if you can. They sometimes cause errors.)*
2. In VS Code: **File → Open Folder…** → choose the `hiresignal` folder.
3. If VS Code asks **"Do you trust the authors?"** → click **Yes**.
4. A popup suggests **recommended extensions** → click **Install All**.
   (Python, Ruff, Tailwind CSS and Prettier: they give you colors, hints and auto-formatting.)

---

## Part 3: Run the backend (15 min)

Open a terminal in VS Code (**Terminal → New Terminal**).

### 3.1 Go into the backend folder
```bash
cd backend
```

### 3.2 Create a "virtual environment"
**Why?** It's a private box of Python libraries just for this project, so it never clashes with other projects.

**Windows:**
```powershell
python -m venv .venv
.venv\Scripts\activate
```
**Mac / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```
✅ You'll now see **`(.venv)`** at the start of the terminal line. That means it's active.
**You must activate it every time you open a new terminal** for the backend.

> ⚠️ **Windows error "running scripts is disabled on this system"?** Run this once, then try activating again:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```

### 3.3 Install the libraries
```bash
pip install -r requirements-dev.txt
```
This downloads FastAPI, LightGBM, spaCy and the rest. It takes 2–5 minutes. Wait until you see the prompt again.

### 3.4 Create your settings file
**Windows:** `copy .env.example .env`  **Mac:** `cp .env.example .env`

**Why?** `.env` holds settings and secrets. It's in `.gitignore`, so it is **never uploaded to GitHub**.
The defaults work as they are, so you don't need to change anything yet.

### 3.5 Start the server
```bash
uvicorn app.main:app --reload
```
**The first start takes 1–2 minutes** because it:
- creates the database file `hiresignal.db`
- downloads the embedding model (~130 MB, only once)
- adds 95 **sample jobs** (5 of them are deliberately fake, to show off the scam detector)

✅ When you see `Ready. embeddings=fastembed ...` and `Application startup complete`, it's running.

### 3.6 Try your API
Open **http://localhost:8000/docs** in your browser. This is an automatic, clickable page for your API.
Try **GET /jobs → Try it out → Execute**. You'll see the jobs as JSON.

`--reload` means the server restarts by itself whenever you save a code file. Leave this terminal running.

---

## Part 4: Train the ranking model (5 min)

The app works without this (it uses a simple formula), but the ML model is the impressive part.

Open a **second terminal** (click the **+** in the terminal panel), then:
```bash
cd backend
.venv\Scripts\activate          # Mac: source .venv/bin/activate
python -m scripts.train_ranker
```
You'll see something like:
```
ndcg@10_lightgbm               0.9…
ndcg@10_semantic_only          0.7…
ndcg@10_skill_overlap_only     0.6…
```
**What does this mean?** NDCG@10 measures "are the best jobs in the top 10?" (1.0 = perfect).
Your LightGBM model beats both simple methods. **Write these numbers down for your README.**

⚠️ **Be honest about these numbers.** With no real users yet, the training labels are *simulated*.
Say "on synthetic cold-start data" if you quote them. Once real users click around,
running the same command trains on real behavior automatically.

Now **restart the server** so it loads the model: go to the first terminal, press `Ctrl + C`, then run
`uvicorn app.main:app --reload` again. Open http://localhost:8000/health and it should say `"ranker": "lightgbm"`.

---

## Part 5: Train the fake-job detector (10 min, recommended)

1. Create a free account on **Kaggle** and download the dataset **"Real or Fake: Fake Job Posting Prediction"**:
   https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction
2. Unzip it and put **`fake_job_postings.csv`** inside `backend/data/`.
3. In your second terminal (with `.venv` active, inside `backend`):
   ```bash
   python -m scripts.train_scam --data data/fake_job_postings.csv
   ```
4. It prints precision / recall / F1 for the "fake" class. **Write down the F1** for your README.
5. Restart the server. `/health` should now say `"scam_model": "ml+rules"`.

(The CSV itself is never uploaded to GitHub, only the small trained model file.)

---

## Part 6: Run the frontend (10 min)

Open a **third terminal**:
```bash
cd frontend
npm install
```
Then create the frontend settings file:
**Windows:** `copy .env.example .env`  **Mac:** `cp .env.example .env`

Start it:
```bash
npm run dev
```
Open **http://localhost:5173** 🎉

### Try the whole app
1. **Sign up** → choose "I'm looking for a job".
2. On **Profile**, upload your resume PDF and watch your skills appear.
3. **For you** → your ranked jobs. Click **"Why this match?"**.
4. **Skill gap** → which skills unlock the most jobs.
5. **Browse jobs** → notice the red "Likely fake job" warnings.
6. Open a **private/incognito window**, sign up as **"I'm hiring"**, post a job, click **Check quality**,
   then **View candidates** to see yourself ranked.

You now have **3 terminals**: backend server, a spare one for commands, and the frontend server.

---

## Part 7: Run the tests (2 min)

In the spare backend terminal:
```bash
pytest
```
✅ You should see `20 passed`. Tests check that login, resume upload, recommendations and scam detection all work.
**Run them before every push.** If something fails, you've broken something, and the test name tells you where.

---

## Part 8: Put it on GitHub (15 min)

### 8.1 Tell Git who you are (once per computer)
```bash
git config --global user.name "Manvi Sharma"
git config --global user.email "your-github-email@example.com"
```

### 8.2 Create an empty repository on GitHub
1. Go to https://github.com/new
2. Repository name: **`hiresignal`**
3. Keep it **Public** (recruiters need to see it).
4. ⚠️ **Do NOT** tick "Add a README" or ".gitignore". We already have them.
5. Click **Create repository**. Keep that page open.

### 8.3 Upload your code
In a terminal, go to the **main `hiresignal` folder** (not backend or frontend):
```bash
cd ..          # run this if you're inside backend/ or frontend/
git init
git add .
git commit -m "HireSignal: job recommender with explainable ML"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/hiresignal.git
git push -u origin main
```
Replace `YOUR-USERNAME` with your GitHub username.
A browser window will ask you to **log in to GitHub** the first time. Approve it.

**What did each command do?**
| Command | Meaning |
|---|---|
| `git init` | Start tracking this folder with Git |
| `git add .` | Select all files for the next save (except those in `.gitignore`) |
| `git commit -m "..."` | Save a snapshot with a message |
| `git remote add origin ...` | Connect to your GitHub repo |
| `git push` | Upload the snapshot to GitHub |

✅ Refresh your GitHub page and your code is there.
Click the **Actions** tab: GitHub is running your tests. After ~3 minutes you'll get a **green ✓**.

> ⚠️ Check that **`ml_models/ranker.txt`** and **`scam_model.joblib`** are on GitHub (inside `backend/ml_models/`).
> The live server needs them. Also check that **`.env` is NOT there.** It should be hidden by `.gitignore`.

### 8.4 Every time you change something later
```bash
git add .
git commit -m "Describe what you changed"
git push
```
Commit small and often, with clear messages. Recruiters do look at commit history.

---

## Part 9: Create the online database on Neon (10 min)

Your laptop uses a SQLite file. Online we use **PostgreSQL with pgvector**, free on Neon.

1. Go to https://neon.tech → sign up with GitHub.
2. **Create project** → name it `hiresignal` → pick the region closest to India (e.g. **Asia Pacific – Singapore**).
3. On the dashboard, click **Connect** and copy the **connection string**. It looks like:
   `postgresql://user:password@ep-something.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`
4. Keep it somewhere private. **It's a password: never put it on GitHub.**

You don't need to create tables or enable pgvector. The backend does that automatically on first start.

---

## Part 10: Put the backend online with Render (20 min)

1. Go to https://render.com → sign up with GitHub.
2. **New + → Web Service** → pick your **`hiresignal`** repo.
3. Fill in:

| Setting | Value |
|---|---|
| Name | `hiresignal-api` |
| Root Directory | `backend` |
| Runtime / Language | `Python 3` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Instance Type | **Free** |

4. Under **Environment Variables**, add:

| Key | Value |
|---|---|
| `PYTHON_VERSION` | `3.12.8` |
| `DATABASE_URL` | your Neon connection string |
| `SECRET_KEY` | a long random string (make one with: `python -c "import secrets; print(secrets.token_hex(32))"`) |
| `EMBEDDING_BACKEND` | `fastembed` |
| `CORS_ORIGINS` | `http://localhost:5173` (you'll update this in Part 11) |
| `GROQ_API_KEY` | optional: free key from https://console.groq.com |

5. Click **Create Web Service**. The first deploy takes ~5–10 minutes. Watch the **Logs** tab.
6. When it's live, open `https://hiresignal-api.onrender.com/health` (your URL is shown at the top).

**Things to know about the free plan:**
- It **sleeps after 15 minutes** with no visitors. The next visit takes ~1 minute to wake up. That's normal.
  Before showing it to a recruiter, open the site once to wake it.
- It has **512 MB of memory**. If the logs say **"Out of memory"** or the service keeps restarting:
  1. Change `EMBEDDING_BACKEND` to `hash` in Render's Environment tab (uses much less memory).
  2. On your laptop, put `EMBEDDING_BACKEND=hash` in `backend/.env`, restart the server once, then run
     `python -m scripts.train_ranker` again. This matches the model to the new setting.
  3. `git add . && git commit -m "Retrain ranker for hash embeddings" && git push`. Render redeploys by itself.

---

## Part 11: Put the frontend online with Vercel (10 min)

1. Go to https://vercel.com → sign up with GitHub.
2. **Add New → Project** → import **`hiresignal`**.
3. **Root Directory:** click Edit → choose **`frontend`**. Framework is detected as **Vite**.
4. **Environment Variables:** add
   `VITE_API_URL` = your Render URL, e.g. `https://hiresignal-api.onrender.com` (no `/` at the end)
5. Click **Deploy**. In ~1 minute you get a URL like `https://hiresignal-xyz.vercel.app`.

### Connect the two (important!)
Browsers block a website from calling a different server unless that server allows it (this is called **CORS**).
1. Go back to **Render → your service → Environment**.
2. Set `CORS_ORIGINS` to your Vercel URL, e.g. `https://hiresignal-xyz.vercel.app` (no `/` at the end).
   To allow both the live site and your laptop: `https://hiresignal-xyz.vercel.app,http://localhost:5173`
3. Save. Render redeploys automatically.

🎉 Open your Vercel URL, sign up and upload your resume. **Your project is live!**

From now on, every `git push` automatically: runs tests (GitHub Actions) → redeploys the backend (Render) → redeploys the frontend (Vercel).

---

## Part 11.5: Turn on the AI Career Copilot (free, 5 min)

The Copilot, Interview Prep and Learning Plan work right away in **basic mode**. A free Groq key turns on full AI answers.

1. Go to **https://console.groq.com** → sign in with Google or GitHub (no card needed).
2. Click **API Keys → Create API Key** → copy it (it starts with `gsk_`). ⚠️ Treat it like a password.
3. **On your laptop:** open `backend/.env` and set `GROQ_API_KEY=gsk_...`, then restart the backend.
4. **On Render:** backend service → **Environment** → add `GROQ_API_KEY` with the same value → **Save, rebuild, and deploy**.
5. Check `/health`: it should say `"copilot_ai": "groq"`, and the yellow "Basic mode" banner disappears from the Copilot page.

**How to try it:** For you → **💬 Ask Copilot** or **🎤 Interview prep** on any job · Skill gap → **Build my learning plan**.
Hover the coloured tags (R1, J2, L1) in answers to see exactly which part of your resume or the job each sentence is based on.

---

## Part 12: Make it resume-worthy (this is what gets interviews)

1. **Get real users.** Share the link with batchmates and juniors (VIT groups, LinkedIn). Even 50 users is a great story.
   After a few weeks, run `python -m scripts.train_ranker` against the live database
   (temporarily set `DATABASE_URL` in your local `.env` to the Neon URL). It trains on **real behavior**.
2. **Load real jobs.** Download Kaggle's "LinkedIn Job Postings" dataset, then:
   `python -m scripts.import_jobs_csv data/postings.csv --limit 2000`
3. **Polish the README.** Add your live links, a screenshot and your real metrics in the Results table.
4. **Record a 2-minute demo video** (Loom or OBS) and link it in the README.
5. **Add it to your resume**, for example:
   > **HireSignal** | FastAPI, PostgreSQL/pgvector, LightGBM, spaCy, React, Docker, GitHub Actions | Live · GitHub
   > • Built a two-stage job recommender (pgvector semantic + skill retrieval, RRF fusion → LightGBM LambdaRank) with SHAP-based match explanations; NDCG@10 of X vs Y for an embedding-only baseline.
   > • Trained a fake-job classifier (TF-IDF + LogReg, F1 Z on EMSCAD) combined with India-specific fraud rules.
   > • Added a RAG Career Copilot (hybrid BM25 + pgvector retrieval, RRF + MMR, citation validation) for job-fit Q&A, interview prep and learning plans, grounded in each user's resume.
   > • Shipped with JWT auth, CI on SQLite and Postgres, and deployment on Render/Vercel/Neon; N users, M resumes parsed.

### Be ready to answer these in interviews
- *Why two stages?* Scoring every job with ML is slow; cheap retrieval narrows to ~200, then the smart model orders them.
- *Why LightGBM LambdaRank instead of classification?* It's trained to get the **order** right at the top (NDCG), not to predict yes/no.
- *Why doesn't the LLM pick the jobs?* LLMs are slow, costly and can make things up. Scoring stays deterministic; the LLM only rewrites facts.
- *What's the cold-start problem and how did you solve it?* No users means no labels, so I started with synthetic labels, then switch to real interactions.
- *How do you stop the Copilot from making things up?* It only gets retrieved sources, must cite them, and a checker deletes any citation that wasn't retrieved. Without a key it falls back to showing the sources directly.
- *Why hybrid search?* Vectors catch meaning ("ML engineer" ≈ "machine learning developer"); BM25 catches exact terms like "Kubernetes". RRF combines both without tuning weights.
- *What would you improve?* A/B test the ranker, OCR for scanned resumes, a skill hierarchy, better location handling.

Read `recommender.py` slowly, top to bottom. If you can explain every function, you'll handle any interview question on this project.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` / `node` not recognized | Restart VS Code. Windows: reinstall Python with "Add to PATH" ticked |
| `running scripts is disabled` (Windows) | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `No module named 'app'` | You're in the wrong folder. `cd backend` first |
| `ModuleNotFoundError` for any library | Your `.venv` isn't active. Activate it (look for `(.venv)`) |
| pip install fails on lightgbm/spacy | You're probably on Python 3.13+. Install **Python 3.12** and recreate `.venv` |
| Frontend says "Can't reach the server" | Is the backend terminal still running? Is `VITE_API_URL` correct? Free Render may be waking up (wait 1 min) |
| CORS error in browser console (F12) | `CORS_ORIGINS` on Render must exactly match your Vercel URL, with no trailing `/` |
| `Address already in use` | A server is already running. Close the old terminal, or use `--port 8001` |
| Resume uploads but finds no skills | Scanned/image PDFs have no text. Export the resume from Word/Docs as a PDF |
| Want to start fresh locally | Stop the server, delete `backend/hiresignal.db`, start again |
| Render deploy fails | Read the **Logs** tab. The last red lines tell you why. Usually a missing env variable |
| GitHub Actions red ✗ | Click it → open the failed step → read the error. Run `pytest` locally to reproduce |

Good luck, Manvi! 🚀
