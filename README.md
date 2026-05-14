# UPSC-SSC-GS

Static Modern India learning app for UPSC/SSC GS preparation.

## Run locally

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

Then open:

```text
http://127.0.0.1:8000/index.html
```

## Deploy on Vercel

Import this GitHub repository into Vercel as a static project. No build step is required.

The app loads generated course content from `data/course.json` and images from `assets/`.
