"""Hosted Groq transcription and English translation. No local model or dependencies."""
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'discovery' / 'voice-notes'
MODEL = 'whisper-large-v3'


def api_key():
    key = os.environ.get('GROQ_API_KEY', '').strip()
    if not key:
        env_file = ROOT / '.env'
        if env_file.exists():
            for line in env_file.read_text(encoding='utf-8-sig').splitlines():
                name, sep, value = line.strip().partition('=')
                if sep and name.strip() == 'GROQ_API_KEY':
                    key = value.strip().strip('\"\'')
                    break
    if not key:
        raise ValueError('Set GROQ_API_KEY in the root .env file or environment. No audio was uploaded.')
    return key


def request_audio(source, endpoint, key, language=None, prompt=None):
    boundary = 'groq-' + uuid.uuid4().hex
    parts = []
    fields = [('model', MODEL), ('response_format', 'verbose_json'), ('temperature', '0')]
    if language and endpoint == 'transcriptions':
        fields.append(('language', language))
    if prompt:
        fields.append(('prompt', prompt))
    for name, value in fields:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    mime = mimetypes.guess_type(source.name)[0] or 'application/octet-stream'
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{source.name}"\r\nContent-Type: {mime}\r\n\r\n'.encode())
    parts += [source.read_bytes(), f'\r\n--{boundary}--\r\n'.encode()]
    req = urllib.request.Request(
        'https://api.groq.com/openai/v1/audio/' + endpoint,
        data=b''.join(parts),
        headers={'Authorization': 'Bearer ' + key,
                 'User-Agent': 'channel-discovery/1.0',
                 'Content-Type': 'multipart/form-data; boundary=' + boundary},
        method='POST')
    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        # Do not print request headers, credentials, or provider response bodies.
        raise RuntimeError(f'Groq returned HTTP {error.code} for {source.name} ({endpoint}). '
                           'Check credentials, model access, quota, and request limits.') from None
    if not isinstance(result, dict) or not str(result.get('text', '')).strip():
        raise RuntimeError(f'No usable text returned for {source.name} ({endpoint}).')
    return result


def timestamp(seconds):
    seconds = int(float(seconds))
    return f'{seconds // 60:02}:{seconds % 60:02}'


def write_markdown(source, result):
    lines = [f'# {source.stem}', '',
             f'Source: [{source.name}](../../{result["source"]})', '',
             f'Provider: Groq hosted API. Model: `{MODEL}`.', '',
             '**Status:** Machine-generated draft; not independently verified against the audio. '
             'Replay names, codes, dates, quantities, and ambiguous passages before using them as evidence. '
             'Transcription and translation are separate passes; segment boundaries may differ.', '']
    if result.get('review_notes'):
        lines += ['## File-specific cautions', ''] + ['- ' + note for note in result['review_notes']] + ['']
    for endpoint, heading in [('transcriptions', 'Original-language transcript'),
                              ('translations', 'English translation')]:
        data = result[endpoint]
        lines += [f'## {heading}', '']
        if endpoint == 'transcriptions' and data.get('language'):
            lines += [f'Detected language: {data["language"]}', '']
        segments = data.get('segments') or []
        if segments:
            for segment in segments:
                lines.append(f'- [{timestamp(segment["start"])}–{timestamp(segment["end"])}] '
                             + (segment['text'].strip() or '[No text recognized for this span; replay the audio.]'))
        else:
            lines.append(data['text'].strip())
        lines.append('')
    flags = []
    for endpoint in ['transcriptions', 'translations']:
        for segment in result[endpoint].get('segments', []):
            if (segment.get('avg_logprob', 0) < -0.7 or segment.get('no_speech_prob', 0) > 0.5
                    or segment.get('compression_ratio', 0) > 2.4):
                flags.append(f'- {endpoint}, {timestamp(segment["start"])}–{timestamp(segment["end"])}: '
                             'recognition metadata suggests reviewing this span.')
    lines += ['## Review notes', ''] + (flags or [
        'No segments crossed the automatic review thresholds. This does not establish correctness.'])
    (OUTPUT / (source.stem + '.md')).write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    key = api_key()
    sources = sorted(p for p in (ROOT / 'data-pack' / 'voice-notes').iterdir()
                     if p.suffix.lower() in {'.ogg', '.m4a'})
    if len(sources) != 6:
        raise ValueError(f'Expected six recordings; found {len(sources)}.')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for source in sources:
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        target = OUTPUT / (source.stem + '.json')
        result = json.loads(target.read_text(encoding='utf-8')) if target.exists() else {
            'source': source.relative_to(ROOT).as_posix(), 'source_sha256': digest,
            'provider': 'Groq', 'model': MODEL, 'status': 'Machine-generated, audio review required'}
        if result.get('source_sha256') != digest or result.get('model') != MODEL:
            raise ValueError(f'Source or model changed for {source.name}; review the existing result first.')
        for endpoint in ['transcriptions', 'translations']:
            if endpoint not in result:
                print(f'{source.name}: requesting {endpoint}', flush=True)
                result[endpoint] = request_audio(source, endpoint, key)
                target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        write_markdown(source, result)
        print(f'{source.name}: saved transcript and translation', flush=True)
    print('Completed all six recordings.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, urllib.error.URLError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
