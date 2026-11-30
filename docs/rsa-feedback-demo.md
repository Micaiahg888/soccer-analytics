# RSA-based encryption for individual feedback

## Run it on a copy of the demo database

Extract this project into a new folder. Copy `soccer_demo.db` next to `app.py` and open PowerShell in that folder. Stop the old Flask process with Ctrl+C if it uses port 5001.

```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt

if (Test-Path .\soccer_demo_rsa.db) { throw "Choose a new demo database filename before copying." }
Copy-Item .\soccer_demo.db .\soccer_demo_rsa.db -ErrorAction Stop
$env:SOCCER_DATABASE = (Join-Path (Get-Location).Path "soccer_demo_rsa.db")
$env:SOCCER_SECRET_KEY = (.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
```

Use this key-generation command once. It requires a new directory and refuses to overwrite keys. If the directory already contains your intended key pair, skip generation and reuse the paths.

```powershell
$keyDir = Join-Path $env:LOCALAPPDATA "SoccerAnalytics-feedback-rsa"
.\venv\Scripts\python.exe -m flask --app app feedback generate-key "$keyDir"
$env:SOCCER_FEEDBACK_PUBLIC_KEY = (Join-Path $keyDir "public.pem")
$env:SOCCER_FEEDBACK_PRIVATE_KEY = (Join-Path $keyDir "private.pem")
.\venv\Scripts\python.exe -m flask --app app feedback encrypt-existing
.\venv\Scripts\python.exe -m flask --app app run --port 5001
```

The shipped demo database contains 18 individual notes. The migration should report `Encrypted 18 individual feedback notes.` Repeating just the migration command should report zero. Open [match 1](http://127.0.0.1:5001/match/1) as `kai@example.test` (use the password in the demo ZIP’s `START_HERE.txt`) to see the original feedback. Open it as `noah@example.test` to see a teammate's view. Noah can still see his own feedback, but he cannot see Kai's. Reuse the same PEM pair when restarting. The PowerShell environment variables are scoped to that window.

## What the app does

- On save, Flask checks the coach and their team. The encryption code generates a fresh AES-256 key and a 12-byte nonce. AES-GCM encrypts the note and authenticates the team, recap, and player IDs. The RSA public key wraps the AES key using OAEP with SHA-256.
- SQLite stores a versioned binary value containing the nonce, wrapped AES key, ciphertext, and authentication tag. The legacy plaintext feedback column is blank for encrypted rows. Scores, player stats, and shared team notes remain readable in SQLite.
- The read query filters individual feedback by role and recipient before Flask attempts to decrypt it. Flask unwraps the AES key with the private RSA key, then decrypts and authenticates the note. Jinja still escapes the text when it renders it. Missing keys, malformed ciphertext, and authentication failures produce an unavailable response for an authorized read instead of returning raw bytes.
- The PEM files are outside the repository and database. Protect the private PEM using your Windows account's file permissions. The local CLI writes it without a password so Flask can load it unattended. Losing it means losing access to notes encrypted with that key. Original databases and backups from before migration can still hold plaintext.

## Compare with the symmetric version later

| | RSA-based envelope encryption | Symmetric-only encryption |
| --- | --- | --- |
| Encrypt the note | AES-256-GCM with a freshly generated key | AES-GCM using an application-held secret key and a fresh nonce |
| Key required to encrypt | RSA public key | Shared AES secret |
| Key required to decrypt | RSA private key | Same shared AES secret |
| Fair comparison | Use the same notes, permissions, and templates. Measure encryption and decryption separately and compare stored sizes. | Use the same note sizes and workload. |

RSA-OAEP with SHA-256 can hold at most 190 bytes for a 2048-bit RSA modulus, or 318 bytes for the 3072-bit modulus generated here. Both comfortably wrap a 32-byte AES key. Keeping AES for the note also supports feedback beyond the RSA limit. See [RFC 8017 §7.1.1](https://www.rfc-editor.org/rfc/rfc8017.html#section-7.1.1), [RSA documentation](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/rsa/), and [AES-GCM documentation](https://cryptography.io/en/latest/hazmat/primitives/aead/#cryptography.hazmat.primitives.ciphers.aead.AESGCM).
