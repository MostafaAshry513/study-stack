# OpenMAIC patches

`openmaic-study-stack.patch` contains the source changes made to upstream OpenMAIC 1.7.0.

Apply from an OpenMAIC checkout:

```bash
git apply patches/openmaic-study-stack.patch
```

Changed files:

- `lib/i18n/types.ts` — English default locale.
- `lib/i18n/workbench.ts` — English default workbench translator.
- `lib/i18n/locales.ts` — English first, Arabic second.
- `lib/document/mime.ts` — HTML format and `M.mineru` self-host MIME list.
- `lib/document/bundle.ts` — 20 files / 500 MB bundle limits.
- `lib/constants/generation.ts` — 200 MB extract limit, env-driven text budget.
- `packages/@openmaic/generation/src/constants.ts` — env-driven text budget.
- `lib/server/generation/run/deadline.ts` — env-driven material-analysis deadline.
- `next.config.ts` — 600 MB proxy body limit.
- `lib/pdf/constants.ts` — parser display name.
- `lib/document/extractors/manifest.ts` — parser display name.
- `lib/server/generation/steps/agent-profiles.ts` — best-fit voice assignment, teacher language/gender matching, language detection.
- `lib/prompts/templates/interactive-outlines/system.md` — vowel-marking rule.
- `lib/prompts/templates/task-engine-outlines/system.md` — vowel-marking rule and Egyptian Arabic dialect rule.
- `lib/server/generation/steps/agent-profiles.ts` also adds `detectArabicLocale` (Egyptian "مصري/عامية" → `ar-EG`) and a locale-level voice bonus so Egyptian classrooms cast Egyptian voices (Salma/Shakir) instead of Gulf/Saudi ones.

The deployment-specific files (`.env.local`, `openmaic.yml`, shims, systemd units) live outside the patch.
