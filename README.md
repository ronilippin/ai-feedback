# AI feedback on assignments

Students sign in with their student ID and the course password, pick an assignment (1–6), upload one zip with their `.py` files and PDF report, and get written feedback from an AI model picked at random: Claude, ChatGPT or Gemini. No grades.

- **Student files are not stored.** They're sent to the model and discarded. The feedback isn't stored either; students can download it.
- **Who asked for feedback** can be logged to a Google Sheet: time, student ID, assignment, model.
- **Limit:** up to 3 feedback requests per student for each assignment, in total (configurable). Failed attempts don't count. The count is kept in the Google Sheet.
- **PDFs are sent as they are**, so the models see charts, tables and images: both the student's report and, if you upload one, the assignment PDF.
- **Admin page** at your app address + `?admin`: edit assignments and what to check, course settings, run test feedback, check the setup.

## Files

| File | What it is |
|---|---|
| `app.py` | The interface |
| `core.py` | Reading zips and PDFs, the prompt (`DEFAULT_SYSTEM_PROMPT`), calling the models |
| `course_config.json` | Assignments and course settings. Edit them on the admin page |
| `assignment_pdfs/` | Assignment PDFs you upload on the admin page (created automatically) |
| `.streamlit/config.toml` | Colors and upload size |
| `.streamlit/secrets.toml.demo` | Secrets for simulation mode: no API keys, no cost |
| `.streamlit/secrets.toml.example` | Secrets for real use |
| `google_sheet_logger.gs` | Script for the Google Sheet log |

---

## Try it first (no payment, about 15 minutes)

1. **GitHub:** sign up at github.com. Click **+ → New repository**, name it `ai-feedback`, keep it **Public**, click **Create repository**. Click **uploading an existing file**, drag in every file from this folder, including the `.streamlit` folder if you can see it, and click **Commit changes**. Nothing secret is in these files.
2. **Streamlit:** go to share.streamlit.io and sign in with GitHub. Click **Create app** and fill in: repository `ai-feedback`, branch `main`, main file `app.py`. Choose an app URL, e.g. `ai-course-feedback`.
3. Open **Advanced settings → Secrets** and paste the contents of `.streamlit/secrets.toml.demo`. Click **Save**, then **Deploy**. This turns on **simulation mode**: each request picks Claude, ChatGPT or Gemini at random, as in real use, but returns simulated feedback that names the picked model. No API is called and nothing is charged.
4. Open the app. Sign in as a student with any digits and the password `test123`. To reach the admin page, add `?admin` to the address (e.g. `https://ai-course-feedback.streamlit.app/?admin`) and use `admin123`.

If the `.streamlit` folder didn't upload (it's hidden on some computers), the app still works; it just uses Streamlit's default colors. You can create the file on GitHub: **Add file → Create new file**, name it `.streamlit/config.toml`, and paste the contents of that file.

---

## Real use

### 1. API keys
- **Claude:** console.anthropic.com → Billing (add credit) → API Keys → Create Key
- **ChatGPT:** platform.openai.com → Settings → Billing (add credit) → API keys → Create new secret key. A ChatGPT subscription doesn't include API access.
- **Gemini:** aistudio.google.com → Get API key, then set up billing so student work isn't used to improve Google's products.

Prepay a small amount and make sure **auto-reload is off**; the API then stops when the credit runs out. You can start with one provider and add the others later.

### 2. Google Sheet (log and request limit)
1. Create a Google Sheet. Open **Extensions → Apps Script**.
2. Replace everything with the contents of `google_sheet_logger.gs`. Change `'change-me'` to any secret text. Save.
3. **Deploy → New deployment →** ⚙️ **Web app**. Execute as: **Me**. Who has access: **Anyone**. Click **Deploy** and allow access (on the warning, click **Advanced → Go to …**).
4. Copy the **Web app URL** (ends with `/exec`).

The sheet does two jobs: it logs every feedback request, and the app reads it to count each student's requests per assignment. Without it the app still works, but the count resets whenever the app restarts.

If you change the script later, publish the change with **Deploy → Manage deployments → ✏️ → Version: New version → Deploy**. The URL stays the same.

### 3. Secrets
In Streamlit: your app → **⋮ → Settings → Secrets**. Replace the test settings with `.streamlit/secrets.toml.example` (where `simulate_models = false`) and fill it in: real passwords, your API keys, the sheet URL and the secret text from step 2. Delete the `[[models]]` block of any provider you don't have a key for.

### 4. Course settings and assignments
On the admin page (`?admin`):
- **Course settings:** course name, and course context (who the students are, course conventions, what the model shouldn't suggest).
- **Assignments:** for each of the six:
  - title and due date, **Open for feedback**, and **Show instructions to students**
  - **Assignment PDF** (optional): sent to the model as it is, with charts and tables. If students may see the instructions, they can also download it.
  - **Assignment instructions (text)**: optional if you uploaded a PDF
  - **What to check**: hidden from students. Written per section, for both code and report: what a correct answer must include, expected results, common mistakes, what doesn't matter.
- **Test feedback:** upload a sample zip and compare the models' feedback side by side. Use this to tune "What to check".

### 5. Keep admin edits (connect GitHub)
Streamlit Cloud resets its files when the app restarts, so admin edits must be saved to GitHub:
1. On GitHub: your picture → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Name it, set an expiry (e.g. the end of the semester), **Repository access → Only select repositories → `ai-feedback`**.
3. **Permissions → Repository permissions → Contents → Read and write**. Generate and copy the token.
4. In Secrets, set `github_token` to the token and `github_repo` to `your-username/ai-feedback`.

The **Setup check** tab shows whether it's connected. Without it, edits work until the next restart; you can also download `course_config.json` from **Course settings** and upload it to GitHub by hand.

### 6. Share with students
Share the app address without `?admin`, and the course password.

---

## Good to know
- **Sleeping:** after several days without visitors the app sleeps. The first visitor clicks a button to wake it and waits about 30 seconds.
- **The request limit** is counted from the Google Sheet. To give a student more requests, delete some of their rows in the sheet. Without the sheet, the count resets when the app restarts. The spending limit at each provider is the final budget protection.
- **Shared course password:** anyone with it can sign in, under any student ID. It only affects the log. If it leaks, change it in Secrets.
- **Cost:** PDFs sent as they are cost about 2,000 tokens per page. With 30 students, 6 assignments and 3 requests each, the whole semester is about $30, and at most about $60.
- **Privacy:** the student ID isn't sent to the model, only file contents. Students are told not to put their name in files. Check that your institution allows sending student work to these providers.

## Run on your own computer (optional)
```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.demo .streamlit/secrets.toml
streamlit run app.py
```
