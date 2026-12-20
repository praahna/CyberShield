# Optional Trusted Local HTTPS Setup (iPhone Testing Only)

Mobile browsers (iOS Safari, iOS Chrome, Android Chrome) require a **secure context (HTTPS or `localhost`)** for:
- Native file sharing (`navigator.share({ files })` — **Save to Files / Save Image**)
- Live camera QR scanning
- Live microphone Voice Scam Checker recording

> **Note:** Local `.pem` / `.key` / `.crt` certificates and the `certs/` directory are already excluded in `.gitignore` and `.dockerignore`. Never commit private keys or deploy development certificates publicly.

---

## Option A — `mkcert` (Recommended for Windows + iPhone)

1. **Install `mkcert` on Windows (PowerShell):**
   ```powershell
   winget install FiloSottile.mkcert
   ```
   *(Or `choco install mkcert`.)*

2. **Install the local Root CA on your laptop:**
   ```powershell
   mkcert -install
   ```

3. **Generate a certificate for your laptop's Wi-Fi IP (`192.168.1.3`):**
   ```powershell
   mkdir certs
   mkcert -cert-file certs\local-cert.pem -key-file certs\local-key.pem localhost 127.0.0.1 192.168.1.3
   ```

4. **Trust the Root CA on your iPhone (one-time):**
   - Find the CA folder with `mkcert -CAROOT`.
   - AirDrop/transfer `rootCA.pem` (NOT `rootCA-key.pem`!) to your iPhone.
   - Open **Settings → General → VPN & Device Management** → install the `mkcert` profile.
   - Open **Settings → General → About → Certificate Trust Settings** → enable full trust for your `mkcert` CA.

5. **Start Vite in HTTPS mode (PowerShell):**
   ```powershell
   $env:VITE_DEV_HTTPS_CERT="..\certs\local-cert.pem"
   $env:VITE_DEV_HTTPS_KEY="..\certs\local-key.pem"
   npm --prefix frontend run dev -- --host 0.0.0.0 --port 5173 --strictPort
   ```

6. **Keep Flask strictly on localhost (`http://127.0.0.1:5000`).** Vite terminates HTTPS and forwards `/api` requests cleanly over localhost!

7. Open **`https://192.168.1.3:5173`** on your iPhone.
   - Check the dev-only **Dev Download Diagnostics** toggle under the Certificate section: `isSecureContext` should now read **`true`** and `canShareFiles` should read **`true`**!

*(When finished testing, remove the `mkcert` profile from your iPhone if you no longer need local HTTPS dev.)*
