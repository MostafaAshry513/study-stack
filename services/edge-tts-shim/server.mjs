import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { MsEdgeTTS, OUTPUT_FORMAT } from 'msedge-tts';

const PORT = Number(process.env.PORT || 8801);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const VOICES = JSON.parse(fs.readFileSync(path.join(__dirname, 'voices.json'), 'utf8'));
const VOICE_BY_ID = new Map(VOICES.map((v) => [v.id, v]));

// Syriac has no native neural voice in Edge. These pseudo-voices transliterate
// Syriac script to Arabic and synthesize with closely related Arabic voices.
// Authentic Egyptian dialect voices, served by the local NAMAA-Egyptian-TTS
// service (Chatterbox fine-tune) on port 8805. Falls back to Edge ar-EG.
const EGYPTIAN_SERVICE = process.env.EGYPTIAN_TTS_URL || 'http://127.0.0.1:8805';
const EGYPTIAN_VOICES = new Set([
  'egy-x-FemaleNeural',
  'egy-x-MaleNeural',
  'ar-x-HumanANeural',
  'ar-x-HumanBNeural',
]);
// Syriac pseudo-voices transliterate to Arabic, then synthesize with the
// human-clone Arabic engine (falls back to Edge ar-EG).
const SYRIAC_TO_ARABIC_VOICE = {
  'syr-x-FemaleNeural': 'ar-x-HumanANeural',
  'syr-x-MaleNeural': 'ar-x-HumanBNeural',
  'syr-x-Female2Neural': 'ar-x-HumanANeural',
  'syr-x-Male2Neural': 'ar-x-HumanBNeural',
  'syr-x-Female3Neural': 'ar-x-HumanANeural',
  'syr-x-Male3Neural': 'ar-x-HumanBNeural',
  'syr-x-Female4Neural': 'ar-x-HumanANeural',
  'syr-x-Male4Neural': 'ar-x-HumanBNeural',
};

const SYRIAC_ENGINE_VOICES = {
  'syr-x-FemaleNeural': 'ar-SY-AmanyNeural',
  'syr-x-MaleNeural': 'ar-SY-LaithNeural',
  'syr-x-Female2Neural': 'ar-EG-SalmaNeural',
  'syr-x-Male2Neural': 'ar-EG-ShakirNeural',
  'syr-x-Female3Neural': 'ar-SA-ZariyahNeural',
  'syr-x-Male3Neural': 'ar-SA-HamedNeural',
  'syr-x-Female4Neural': 'ar-LB-LaylaNeural',
  'syr-x-Male4Neural': 'ar-LB-RamiNeural',
};

const SYRIAC_LETTERS = {
  'ܐ': 'ا', 'ܒ': 'ب', 'ܓ': 'ج', 'ܕ': 'د', 'ܗ': 'ه', 'ܘ': 'و', 'ܙ': 'ز', 'ܚ': 'ح',
  'ܛ': 'ط', 'ܝ': 'ي', 'ܟ': 'ك', 'ܠ': 'ل', 'ܡ': 'م', 'ܢ': 'ن', 'ܣ': 'س', 'ܥ': 'ع',
  'ܦ': 'ف', 'ܨ': 'ص', 'ܩ': 'ق', 'ܪ': 'ر', 'ܫ': 'ش', 'ܬ': 'ت',
};

// Syriac vowel points are mapped to Arabic harakat so the Arabic neural voice
// receives the vowel information. Edge's Arabic voices do respond to harakat
// (different vocalizations produce different audio), so preserve them instead
// of flattening them into vowel letters.
const SYRIAC_VOWELS = {
  'ܲ': 'َ', 'ܰ': 'َ', 'ܵ': 'َ', 'ܳ': 'ُ',
  'ܺ': 'ِ', 'ܶ': 'ِ', 'ܹ': 'ِ', 'ܸ': 'ِ',
  'ܽ': 'ُ', 'ܻ': 'ُ', 'ܼ': 'ُ', 'ܿ': 'ُ', 'ܾ': 'ُ',
};

function transliterateSyriac(text) {
  let out = '';
  for (const ch of text) {
    if (SYRIAC_LETTERS[ch] !== undefined) {
      out += SYRIAC_LETTERS[ch];
      continue;
    }
    if (SYRIAC_VOWELS[ch] !== undefined) {
      out += SYRIAC_VOWELS[ch];
      continue;
    }
    const cp = ch.codePointAt(0);
    if (cp >= 0x0700 && cp <= 0x074F) continue;
    out += ch;
  }
  return out.replace(/\s+/g, ' ').trim();
}

// Voices whose default delivery benefits from a small prosody adjustment.
// These are subtle: they differentiate similar voices and make speech less
// mechanical without changing the voice's identity.
const DEEP_VOICES = new Set([
  'en-US-ChristopherNeural', 'en-US-RogerNeural', 'en-US-SteffanNeural', 'en-US-GuyNeural',
  'zh-CN-YunjianNeural', 'zh-CN-YunyangNeural', 'zh-CN-YunxiNeural', 'zh-HK-WanLungNeural',
  'ja-JP-KeitaNeural', 'ko-KR-InJoonNeural', 'ru-RU-DmitryNeural', 'de-DE-ChristophNeural',
  'es-ES-AlvaroNeural', 'es-MX-JorgeNeural', 'ar-SA-HamedNeural', 'ar-EG-ShakirNeural',
  'he-IL-AvriNeural', 'fr-FR-YvesNeural', 'pt-BR-AntonioNeural', 'it-IT-DiegoNeural',
  'hi-IN-MadhurNeural', 'tr-TR-AhmetNeural', 'fa-IR-FaridNeural', 'ur-IN-SalmanNeural',
]);
const BRIGHT_VOICES = new Set([
  'en-US-AriaNeural', 'en-US-JennyNeural', 'en-US-EmmaNeural', 'en-US-EmmaMultilingualNeural',
  'en-US-MichelleNeural', 'en-US-AnaNeural', 'en-IN-NeerjaExpressiveNeural',
  'zh-CN-XiaoyiNeural', 'zh-CN-XiaoxiaoNeural', 'ja-JP-NanamiNeural', 'ko-KR-SunHiNeural',
  'es-MX-DaliaNeural', 'es-ES-ElviraNeural', 'pt-BR-FranciscaNeural', 'vi-VN-HoaiMyNeural',
  'fr-FR-YvetteNeural', 'de-DE-TanjaNeural', 'it-IT-IsabellaNeural', 'hi-IN-SwaraNeural',
  'tr-TR-EmelNeural', 'fa-IR-DilaraNeural', 'ur-IN-GulNeural', 'he-IL-HilaNeural',
]);

function prosodyFor(voiceId, speed) {
  const info = VOICE_BY_ID.get(voiceId);
  const gender = info?.gender || 'female';
  let pitchHz = gender === 'male' ? -2 : 2;
  let rateMul = 1.0;

  if (voiceId.includes('Multilingual')) {
    pitchHz = 0;
    rateMul = 1.0;
  } else if (DEEP_VOICES.has(voiceId)) {
    pitchHz = -5;
    rateMul = 0.97;
  } else if (BRIGHT_VOICES.has(voiceId)) {
    pitchHz = 3;
    rateMul = 1.02;
  }
  if (voiceId === 'en-US-AnaNeural') {
    pitchHz = 6;
    rateMul = 1.04;
  }

  const clampedSpeed = Math.max(0.5, Math.min(2.0, Number(speed) || 1.0));
  const ratePercent = Math.round((clampedSpeed * rateMul - 1) * 100);
  return {
    rate: `${Math.max(-50, Math.min(100, ratePercent))}%`,
    pitch: `${pitchHz >= 0 ? '+' : ''}${pitchHz}Hz`,
    volume: 100,
  };
}

function send(res, status, obj) {
  const body = JSON.stringify(obj);
  res.writeHead(status, { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) });
  res.end(body);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

// Limit concurrent Edge websocket sessions; Edge occasionally drops streams
// when too many are opened at once.
let active = 0;
const waiters = [];
async function withSlot(fn) {
  if (active >= 4) await new Promise((resolve) => waiters.push(resolve));
  active += 1;
  try {
    return await fn();
  } finally {
    active -= 1;
    const next = waiters.shift();
    if (next) next();
  }
}

async function synthesizeOnce(text, voice, prosody) {
  const tts = new MsEdgeTTS({ enableLogger: false, connectionTimeoutMs: 15000, synthesisTimeoutMs: 120000 });
  try {
    await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_96KBITRATE_MONO_MP3);
    const { audioStream } = tts.toStream(text, prosody);
    const chunks = [];
    for await (const chunk of audioStream) chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
    return Buffer.concat(chunks);
  } finally {
    try { tts.close(); } catch {}
  }
}

async function synthesizeEgyptian(text, voice, speed, language = 'ar') {
  // NAMAA Egyptian dialect model — the most authentic-sounding Egyptian TTS
  // available here. Falls back to Edge ar-EG voices on any failure.
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 300000);
    try {
      const r = await fetch(`${EGYPTIAN_SERVICE}/v1/audio/speech`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ input: text, voice, speed, language }),
        signal: ctrl.signal,
      });
      if (r.ok) {
        const buf = Buffer.from(await r.arrayBuffer());
        if (buf.length > 0) return buf;
      }
      console.error(`egyptian-tts failed: HTTP ${r.status}`);
    } finally {
      clearTimeout(timer);
    }
  } catch (e) {
    console.error('egyptian-tts unreachable:', e?.message || e);
  }
  const edgeVoice = /Male/.test(voice) ? 'ar-EG-ShakirNeural' : 'ar-EG-SalmaNeural';
  return synthesize(text, edgeVoice, speed);
}

async function synthesize(text, voice, speed) {
  let inputText = text;
  // Hebrew: restore niqqud with Dicta before synthesis so the voice reads the
  // correct vowels instead of guessing them. Fail-open if Dicta is unavailable.
  if (voice.startsWith('he-IL-') && !/[\u05B0-\u05BD\u05C1\u05C2\u05C7]/.test(text)) {
    try {
      const r = await fetch(`${EGYPTIAN_SERVICE}/v1/hebrew/diacritize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
        signal: AbortSignal.timeout(120000),
      });
      if (r.ok) {
        const j = await r.json();
        if (j?.text) text = j.text;
      }
    } catch (e) {
      console.error('hebrew diacritize failed (continuing):', e?.message || e);
    }
  }
  if (SYRIAC_TO_ARABIC_VOICE[voice]) {
    const transliterated = transliterateSyriac(text);
    return synthesizeEgyptian(transliterated, SYRIAC_TO_ARABIC_VOICE[voice], speed, 'ar');
  }
  if (EGYPTIAN_VOICES.has(voice)) {
    return synthesizeEgyptian(text, voice, speed);
  }
  let actualVoice = voice;
  let actualText = text;
  if (SYRIAC_ENGINE_VOICES[voice]) {
    actualText = transliterateSyriac(text);
    actualVoice = SYRIAC_ENGINE_VOICES[voice];
  }

  if (!VOICE_BY_ID.has(actualVoice)) {
    console.error(`unknown voice "${actualVoice}", falling back to en-US-AvaMultilingualNeural`);
    actualVoice = 'en-US-AvaMultilingualNeural';
  }
  const prosody = prosodyFor(actualVoice, speed);
  let lastErr;
  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      const buf = await withSlot(() => synthesizeOnce(actualText, actualVoice, prosody));
      if (buf.length > 0) return buf;
      lastErr = new Error('empty audio');
    } catch (e) {
      lastErr = e;
      console.error(`tts attempt ${attempt} failed:`, e?.message || e);
    }
  }
  // Last-resort fallback: a different voice of the same language and gender.
  // Prefer the exact locale, then any locale with the same language prefix.
  const info = VOICE_BY_ID.get(actualVoice);
  const prefix = (language) => (language || '').split('-')[0].toLowerCase();
  const sameLanguageGender = VOICES.filter(
    (v) =>
      v.id !== actualVoice &&
      v.language !== 'syr' &&
      v.gender === info?.gender &&
      prefix(v.language) === prefix(info?.language),
  );
  const fallback =
    sameLanguageGender.find((v) => v.language === info?.language) || sameLanguageGender[0];
  if (fallback) {
    console.error(`tts falling back to ${fallback.id}`);
    const fallbackProsody = prosodyFor(fallback.id, speed);
    for (let attempt = 1; attempt <= 2; attempt++) {
      try {
        const buf = await withSlot(() => synthesizeOnce(actualText, fallback.id, fallbackProsody));
        if (buf.length > 0) return buf;
      } catch (e) {
        lastErr = e;
        console.error(`tts fallback attempt ${attempt} failed:`, e?.message || e);
      }
    }
  }
  throw lastErr || new Error('tts failed');
}

const server = http.createServer(async (req, res) => {
  const u = new URL(req.url, 'http://localhost');
  if (req.method === 'GET' && u.pathname === '/v1/voices') {
    return send(res, 200, { voices: VOICES });
  }
  if (req.method === 'GET' && u.pathname === '/v1/models') {
    return send(res, 200, { object: 'list', data: [{ id: 'edge-neural', object: 'model' }] });
  }
  if (req.method === 'GET' && /^\/v1\/models\/.+/.test(u.pathname)) {
    const id = decodeURIComponent(u.pathname.split('/').pop());
    return send(res, 200, { id, object: 'model' });
  }
  if (req.method === 'GET' && u.pathname === '/health') {
    return send(res, 200, { ok: true, service: 'edge-tts-shim', voices: VOICES.length, diacritics: ['arabic_harakat', 'hebrew_niqqud', 'syriac_vowel_points'] });
  }
  if (req.method === 'GET' && u.pathname === '/v1/syriac/transliterate') {
    const text = u.searchParams.get('text') || '';
    return send(res, 200, {
      text,
      transliterated: transliterateSyriac(text),
      voices: SYRIAC_ENGINE_VOICES,
    });
  }
  if (req.method === 'POST' && u.pathname === '/v1/audio/speech') {
    try {
      const body = JSON.parse((await readBody(req)) || '{}');
      const text = String(body.input || '');
      const voice = String(body.voice || 'en-US-AvaMultilingualNeural');
      const speed = Number(body.speed || 1.0);
      const buf = await synthesize(text, voice, speed);
      res.writeHead(200, { 'Content-Type': 'audio/mpeg', 'Content-Length': buf.length });
      res.end(buf);
    } catch (e) {
      console.error('tts error:', e);
      if (!res.headersSent) return send(res, 500, { error: { message: String(e), type: 'server_error' } });
      try { res.end(); } catch {}
    }
    return;
  }
  send(res, 404, { error: { message: 'not found' } });
});

server.listen(PORT, '127.0.0.1', () => console.log(`edge-tts-shim listening on ${PORT} with ${VOICES.length} voices`));
