# AutoPost Studio — Test Karne Ki Guide (Roman Urdu)

## Zaroori cheezein (sirf pehli baar)

1. **Python 3.11+** — https://www.python.org/downloads/
   Install karte waqt **"Add Python to PATH"** zaroor tick karein!
2. **Node.js LTS** — https://nodejs.org

## App chalana — sirf 1 click

- **Windows:** `START-WINDOWS.bat` par double-click karein
- **Mac/Linux:** Terminal mein `bash START-MAC-LINUX.sh`

Pehli baar 2-4 minute lagenge (sab kuch install hota hai). Uske baad
har baar seconds mein khulegi. Browser khud `http://localhost:5173`
par khul jayega. Do windows chalti rahengi (backend + dashboard) —
**dono ko band na karein** jab tak app use kar rahe hon.

## Test Plan A — Bina Facebook ke (5 minute, abhi karein)

Facebook account ki zaroorat NAHI — yeh sab foran test kar sakte hain:

1. Apne computer par 4 folders banayen, maslan:
   `C:\autopost\images`, `C:\autopost\videos`,
   `C:\autopost\posted`, `C:\autopost\failed`
2. Dashboard mein **Media Folders** kholen, chaaron paths daal kar
   Save karein
3. `images` folder mein 4-5 photos copy karein
4. **Scan Now** dabayen — photos queue mein aa jayengi
   (ya 2 minute intezar karein, watchdog khud pakar lega)
5. Ek aur photo folder mein daalein — bina scan dabaye khud aani chahiye
6. **AI Captions** kholen: koi photo chunein, Language = Roman Urdu,
   topic likhein, **Generate Caption** — captions ban jayengi
   (Gemini key ke baghair "local fallback" mode mein — simple captions;
   asli AI captions ke liye Settings mein Gemini API key daalein, jo
   https://aistudio.google.com se muft milti hai)
7. Koi photo folder se delete karein, phir Scan — status "missing"
   ho jana chahiye

Agar yeh sab chal gaya = **poora local system theek hai.**

## Test Plan B — Facebook ke saath (asli posting)

1. https://developers.facebook.com par app banayen (type: Business)
   - Products mein **Facebook Login** add karein
   - Valid OAuth Redirect URI:
     `http://localhost:8000/auth/facebook/callback`
2. Dashboard ke **Settings** mein App ID aur App Secret daal kar Save
3. **Facebook Pages** → **Connect Facebook** → login → apne Page
   connect karein → us Page ki **posting** on karein
4. **Smart Schedule** kholen:
   - AutoPilot **on** karein, times set karein (jaise 10:00, 18:00)
   - Neeche **Per-page setup** mein Page ka content folder set karein
5. Us folder mein 2-3 test photos daalein aur **Run now** dabayen
6. Upcoming schedule mein har photo ke saamne green **"on Facebook"**
   badge aana chahiye
7. Facebook par apne Page ka Professional Dashboard → Scheduled Posts
   mein check karein — posts wahan nazar aayengi
8. **Ab laptop band kar dein** — post apne waqt par khud publish hogi 🎉

Note: Development mode ki Meta app sirf aapke apne (admin/tester)
Pages par post kar sakti hai — testing ke liye yehi kaafi hai.

## Masla aaye toh

- Backend window mein jo error ho, uska screenshot le kar Claude ko
  bhejein
- Port 8000/5173 busy ho: purani windows band karke dobara chalayen
- `backend\.env` file kabhi delete na karein — usme aapki encryption
  key hai jis se saved tokens khulte hain
