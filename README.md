# LinguaShield AI — Cross-Platform App (Web · iPhone · Android · Mac · Windows)

Full cross-platform toxic-comment detection application built with:
- **Backend + ML Engine:** Python (FastAPI + Uvicorn + TensorFlow/Keras BiLSTM + Anti-Evasion & Multilingual Shield)
- **Database:** MongoDB Atlas (`pymongo[srv]` + `dnspython` + `certifi`)
- **Frontend:** React + Vite + PWA + Capacitor (iOS & Android) + Electron (Windows & macOS)

---
## 0. Deployment
- **Frotend**: https://frontend-l35b.onrender.com/
- **backend + ML model + MongoDB Atlas health directly at**: https://app-for-toxic-comment-analyser.onrender.com/api/health
- **Interactive API docs are also at**: https://app-for-toxic-comment-analyser.onrender.com/docs
## 1. Folder Structure

```text
APP for toxic comment platform/
├── backend/       # Unified Python FastAPI + MongoDB Atlas + Keras ML API
├── frontend/      # Cross-platform React app (Web/PWA, Capacitor iOS/Android, Electron Win/Mac)
└── model/         # Trained BiLSTM model (.h5) and tokenizer (.pkl)
```

---

## 2. Backend Setup (Python + MongoDB Atlas)

1. Configure `backend/.env` (copy from `backend/.env.example`):
   - Set `MONGODB_URI` to your MongoDB Atlas connection string (`mongodb+srv://...`).
   - Set `JWT_SECRET`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`.
2. Create a Python virtual environment and install dependencies:
   ```bash
   cd backend
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS / Linux:
   # source .venv/bin/activate
   pip install -r requirements.txt
   ```
   > **Windows note (`MAX_PATH`):** TensorFlow wheels contain deeply nested C++ header paths. If `pip install` fails with `No such file or directory` on Windows, either enable Windows Long Paths in an Administrator PowerShell (`New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name "LongPathsEnabled" -Value 1 -PropertyType DWORD -Force`) or install via a temporary short drive letter (`subst X: .` -> `X:\.venv\Scripts\python.exe -m pip install -r X:\requirements.txt` -> `subst X: /d`).
3. (Optional) Seed default admin user in MongoDB Atlas:
   ```bash
   python -m app.seed_admin
   ```
4. Start the Python API server (listening on all interfaces so phones on the same Wi-Fi can connect):
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
   Verify health at `http://localhost:8000/api/health`.

---

## 3. Running on Every Platform

First, install frontend packages:
```bash
cd frontend
npm install
npm run build
```

> **Tip:** Once `frontend/dist` is built, the Python FastAPI server on port `8000` automatically serves both the API (`/api/*`) and the Web/PWA frontend (`/`).

### A. Windows & macOS Desktop App (Electron)
- **Run desktop app locally (Windows or Mac):**
  ```bash
  cd frontend
  npm run desktop
  ```
- **Build Windows installer (`.exe`):**
  ```bash
  npm run desktop:win
  ```
- **Build macOS installer (`.dmg` — run on a Mac):**
  ```bash
  npm run desktop:mac
  ```

### B. iPhone (iOS) & Android Mobile Phones
You have two options:

1. **Instant Mobile App (PWA — No Xcode/Android Studio needed):**
   - Run the Python backend on `0.0.0.0:8000` (with `frontend/dist` built) or deploy it to the cloud (Render / Railway / Fly.io / Cloud Run).
   - Open `http://<YOUR-PC-LAN-IP>:8000` (or your HTTPS URL) on **iPhone Safari** -> tap **Share -> Add to Home Screen**, or **Android Chrome** -> tap **Install App**.

2. **Native iOS / Android App (Capacitor):**
   - **Android (Windows/Mac):**
     ```bash
     cd frontend
     npm install @capacitor/android
     npx cap add android
     npm run cap:android
     ```
   - **iPhone / iOS (macOS with Xcode):**
     ```bash
     cd frontend
     npm install @capacitor/ios
     npx cap add ios
     npm run cap:ios
     ```
   - Inside the app, tap **Server** (on the login screen or sidebar) and enter your backend URL (e.g. `http://192.168.1.25:8000` on local Wi-Fi, or your cloud HTTPS URL).
