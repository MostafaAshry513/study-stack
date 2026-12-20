# University context

> Replace the bracketed fields with your real details. This page is the bridge between the technical repo and the university story.

## At a glance

- **University:** [YOUR UNIVERSITY]
- **Degree / programme:** [YOUR DEGREE]
- **Course / module:** [COURSE NAME]
- **Semester / year:** [SEMESTER, YEAR]
- **Project type:** Self-directed study tool / coursework extension / capstone
- **Supervisor (if any):** [NAME]

## The study problem

Describe the concrete problem you faced, for example:

- I was studying [SUBJECT] using lecture PDFs and scans in [LANGUAGE(S)].
- The material included Arabic, Hebrew, and Syriac texts that general OCR/TTS tools handled poorly.
- I needed a way to turn those materials into structured lessons and listen to them while revising.
- Cloud tools were too expensive or did not support the scripts I needed.

## What I built

- A local OpenMAIC deployment with custom OCR, TTS, ASR, and image services.
- A Syriac OCR pipeline and a Syriac TTS transliteration pipeline.
- Automatic voice casting for teachers and students.
- A public, access-code-protected endpoint and self-healing operations.

## What I learned

- Full-stack integration across Next.js, FastAPI, Node.js, and PostgreSQL.
- Debugging flaky third-party APIs and websocket streams.
- OCR and TTS pipeline design for low-resource scripts.
- Linux service management, health checks, backups, and log rotation.
- Reading model licenses and handling model weights responsibly.

## Evidence

- Screenshots: [screenshots/](../screenshots/)
- Verification results: [verification.md](verification.md)
- Architecture: [architecture.md](architecture.md)
- Skills map: [skills.md](skills.md)

## Timeline

| Date | Milestone |
|---|---|
| [YYYY-MM-DD] | Installed OpenMAIC and PostgreSQL |
| [YYYY-MM-DD] | Built image, TTS, ASR, and OCR shims |
| [YYYY-MM-DD] | Added Syriac OCR and Syriac TTS |
| [YYYY-MM-DD] | Added best-fit voice assignment and vowel-marking support |
| [YYYY-MM-DD] | Deployed public endpoint and self-healing watchdog |
