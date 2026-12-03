# Deploy BookMyShow Replica to the Cloud (24/7 Mobile & Interview Link)

Follow these steps to host your **Python + Flask + MySQL** project online so anyone can open and use it on any mobile phone or laptop browser.

---

## Step 1: Create a Free Cloud MySQL Database

Choose any managed MySQL provider (for example **Aiven for MySQL** free tier, **TiDB Cloud**, or **Railway MySQL**):

1. Create a MySQL database service.
2. Note the connection details (or connection URI `mysql://user:password@host:port/database`):
   - `MYSQL_HOST`
   - `MYSQL_PORT`
   - `MYSQL_USER`
   - `MYSQL_PASSWORD`
   - `MYSQL_DATABASE` (for Aiven, usually `defaultdb`; for Railway, usually `railway`)
   - *(If your provider requires TLS with a CA certificate, copy the CA certificate text for `MYSQL_SSL_CA_PEM`.)*

---

## Step 2: Deploy the Flask App on Render (Free Tier)

1. Push your latest commits to GitHub: `https://github.com/syedrayaan75/Data-Analist`.
2. Sign in at [Render](https://render.com) with GitHub.
3. Click **New +** -> **Web Service** -> select **`syedrayaan75/Data-Analist`**.
4. Render detects [render.yaml](render.yaml) / [Procfile](Procfile), or set manually:
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn --preload wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4`
   - **Health Check Path:** `/health`
5. Under **Environment Variables**, add:
   - `FLASK_SECRET_KEY` = *(any long random string)*
   - Either **`MYSQL_URL`** = your `mysql://...` URI, **or** individual variables:
     - `MYSQL_HOST`
     - `MYSQL_PORT`
     - `MYSQL_USER`
     - `MYSQL_PASSWORD`
     - `MYSQL_DATABASE`
   - *(Optional, if required by your DB provider)* `MYSQL_SSL_CA_PEM` = paste the CA `.pem` certificate contents.
6. Click **Create Web Service**.

On first boot, `wsgi.py` automatically creates all 11 MySQL tables and seeds the 8 movies, posters, theaters, and 70 showtimes.

---

## Step 3: Open Your Live URL on Mobile

Once Render shows **Live**, open the URL at the top of your Render dashboard (e.g., `https://bookmyshow-mysql-replica.onrender.com/`) on **any mobile phone or interviewer's browser**—and add that link to your `README.md` and resume!
