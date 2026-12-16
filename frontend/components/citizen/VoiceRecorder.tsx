'use client';
import {useEffect, useRef, useState} from 'react';
import {Mic, Square, Upload, Check, AlertCircle} from 'lucide-react';
import {type Locale, copy} from '@/lib/i18n';
import {ApiError, postVoiceTranscribe, type VoiceTranscribeResponse} from '@/lib/api';

type Props = {
  locale: Locale;
  onTranscript: (text: string) => void;
  disabled?: boolean;
};

/** Records audio in-browser, uploads for backend transcription with explicit consent.
 *  No audio is stored in IndexedDB/localStorage. No auto-submission. */
export default function VoiceRecorder({locale, onTranscript, disabled = false}: Props) {
  const t = copy(locale);
  const [requesting,setRequesting]=useState(false);
  const [recording, setRecording] = useState(false);
  const [duration,setDuration] = useState(0);
  const [detected,setDetected] = useState('');
  const began = useRef(0);
  const [preview, setPreview] = useState('');
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [transcript, setTranscript] = useState('');
  const [needsReview, setNeedsReview] = useState(false);
  const rec = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const active = useRef(false);
  const chunks = useRef<BlobPart[]>([]);

  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
      if (rec.current?.state === 'recording') {
        rec.current.ondataavailable = null;
        rec.current.onstop = null;
        rec.current.stop();
      }
      stream.current?.getTracks().forEach(track => track.stop());
      chunks.current = [];
    };
  }, []);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  useEffect(() => {
    if (!recording) return;
    const timer = window.setInterval(() => {
      const seconds = Math.floor((performance.now()-began.current)/1000);
      setDuration(seconds);
      if (seconds>=180 && rec.current?.state==='recording') rec.current.stop();
    },500);
    return () => window.clearInterval(timer);
  },[recording]);

  function clearAudio() {
    setDuration(0);setDetected('');
    if (preview) URL.revokeObjectURL(preview);
    setPreview('');
    setAudioBlob(null);
    setTranscript('');
    setNeedsReview(false);
    setError('');
    setMessage('');
    setConsent(false);
  }

  function cancelRecording() {
    const recorder=rec.current;
    if(recorder){
      recorder.ondataavailable=null;
      recorder.onstop=null;
      if(recorder.state!=='inactive') recorder.stop();
    }
    rec.current=null;
    stream.current?.getTracks().forEach(track=>track.stop());
    stream.current=null;
    chunks.current=[];
    setRecording(false);
    clearAudio();
  }

  async function start() {
    if(requesting||recording)return;
    setRequesting(true);
    setError('');
    setMessage('');
    setTranscript('');
    setNeedsReview(false);
    try {
      if (!navigator.mediaDevices?.getUserMedia || !('MediaRecorder' in window)) {
        setError(t.voice_not_supported);
        return;
      }
      if (preview) URL.revokeObjectURL(preview);
      setPreview('');
      setAudioBlob(null);
      const s = await navigator.mediaDevices.getUserMedia({audio: true});
      if (!active.current) {s.getTracks().forEach(track => track.stop());return;}
      setConsent(false);
      stream.current = s;
      chunks.current = [];
      const r = new MediaRecorder(s);
      rec.current = r;
      r.ondataavailable = e => { if (e.data.size) chunks.current.push(e.data); };
      r.onstop = () => {
        const blob = new Blob(chunks.current, {type: r.mimeType || 'audio/webm'});
        setAudioBlob(blob.size > 0 ? blob : null);
        setPreview(blob.size > 0 ? URL.createObjectURL(blob) : '');
        s.getTracks().forEach(track => track.stop());
        stream.current = null;
        setRecording(false);
        if (blob.size === 0) setError(t.voice_no_speech);
      };
      setDuration(0);setDetected('');began.current=performance.now();
      r.start();
      setRecording(true);
    } catch {
      stream.current?.getTracks().forEach(track=>track.stop());
      stream.current=null;
      setError(t.voice_unavailable);
      setRecording(false);
    } finally {
      if(active.current)setRequesting(false);
    }
  }

  function stop() {
    if (rec.current?.state === 'recording') rec.current.stop();
  }

  function mapVoiceError(e: unknown, data?: VoiceTranscribeResponse | null): string {
    if (e instanceof ApiError) {
      if (e.status === 413) return t.voice_too_large;
      if (e.status === 422) {
        const detail = e.message.toLowerCase();
        if (detail.includes('consent')) return t.voice_consent;
        if (detail.includes('format') || detail.includes('mime') || detail.includes('codec')) return t.voice_bad_format;
        if (detail.includes('duration') || detail.includes('long') || detail.includes('large')) return t.voice_too_large;
        if (detail.includes('empty') || detail.includes('speech') || detail.includes('silent')) return t.voice_no_speech;
        return e.message || t.voice_bad_format;
      }
      return e.message || t.voice_error_generic;
    }
    if (data?.status === 'MODEL_UNAVAILABLE' || data?.status === 'EMPTY_AUDIO') return t.voice_no_speech;
    return t.voice_error_generic;
  }

  async function transcribe() {
    if (!audioBlob || !consent || busy || disabled) return;
    setBusy(true);
    setError('');
    setMessage(t.voice_uploading);
    setTranscript('');
    setNeedsReview(false);
    try {
      setMessage(t.voice_transcribing);
      const data = await postVoiceTranscribe(audioBlob, true, locale);
      setDetected(data.detected_language ?? '');
      const text = (data.editable_transcript || data.transcript || '').trim();
      if (data.status === 'MODEL_UNAVAILABLE') {
        setError(t.voice_error_generic);
        setMessage('');
        return;
      }
      const noSpeech = data.status === 'EMPTY_AUDIO' || (!text && !data.real_call);
      if (noSpeech) {
        setError(data.message || t.voice_no_speech);
        setMessage('');
        return;
      }
      if (data.status === 'MODEL_UNAVAILABLE' || data.status === 'ERROR') {
        setError(data.message || mapVoiceError(new Error(data.error || 'error'), data));
        if (text) {
          setTranscript(text);
          setNeedsReview(true);
        }
        setMessage('');
        return;
      }
      if (!text) {
        setError(data.message || t.voice_no_speech);
        setMessage('');
        return;
      }
      setTranscript(text);
      setNeedsReview(Boolean(data.needs_review ?? true));
      setMessage(data.message || (data.needs_review ? t.voice_needs_review : ''));
    } catch (e) {
      setError(mapVoiceError(e));
      setMessage('');
    } finally {
      setBusy(false);
    }
  }

  function useTranscript() {
    const text = transcript.trim();
    if (!text) return;
    onTranscript(text);
    setMessage(t.voice_use);
  }

  const canTranscribe = Boolean(audioBlob) && consent && !busy && !recording && !disabled;

  return (
    <section className="voice-box" aria-label={t.voice_area_label}>
      <div className="space-between">
        <div>
          <strong>{t.voice_title}</strong>
          <p className="micro">{t.voice_preview}</p>
        </div>
        <div style={{display: 'flex', gap: 8, flexWrap: 'wrap'}}>
          <button type="button" className="button small secondary" onClick={recording ? stop : start} disabled={requesting || busy || disabled}>
            {recording ? <><Square size={15} aria-hidden="true"/> {t.voice_stop}</> : <><Mic size={15} aria-hidden="true"/> {t.voice_record}</>}
          </button>
          {recording && <button type="button" className="button small secondary" onClick={cancelRecording}>
            {{en:'Cancel recording',hi:'रिकॉर्डिंग रद्द करें',mr:'रेकॉर्डिंग रद्द करा'}[locale]}
          </button>}
          {audioBlob && !recording && (
            <button type="button" className="button small secondary" onClick={clearAudio} disabled={busy || disabled}>
              {t.voice_clear}
            </button>
          )}
        </div>
      </div>

      {(recording||preview) && <p className="micro">{['Recording duration','रिकॉर्डिंग अवधि','रेकॉर्डिंग कालावधी'][{en:0,hi:1,mr:2}[locale]]} · {duration} s</p>}
      {preview && <audio controls src={preview} aria-label={t.voice_play_label} style={{width: '100%', marginTop: 8}}/>}

      {audioBlob && !recording && (
        <div style={{marginTop: 10, display: 'grid', gap: 8}}>
          <label className="check" style={{alignItems: 'flex-start', gap: 8}}>
            <input
              type="checkbox"
              checked={consent}
              disabled={busy || disabled}
              onChange={e => setConsent(e.target.checked)}
            />
            <span>{t.voice_consent}</span>
          </label>
          <div style={{display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center'}}>
            <button type="button" className="button small" onClick={transcribe} disabled={!canTranscribe}>
              <Upload size={15} aria-hidden="true"/> {busy ? t.voice_transcribing : t.voice_transcribe}
            </button>
            <span className="micro">{t.voice_no_auto}</span>
          </div>
        </div>
      )}

      {(busy || message) && (
        <p className="micro" role="status" aria-live="polite" aria-busy={busy} style={{marginTop: 8}}>
          {message || t.voice_transcribing}
        </p>
      )}

      {error && (
        <p className="micro" role="alert" style={{marginTop: 8, color: '#b91c1c', display: 'flex', gap: 6, alignItems: 'flex-start'}}>
          <AlertCircle size={15} aria-hidden="true" style={{flexShrink: 0, marginTop: 2}}/> <span>{error}</span>
        </p>
      )}

      {transcript && (
        <div style={{marginTop: 10, display: 'grid', gap: 8}}>
          {detected && <p className="micro">{['Detected language','पहचानी गई भाषा','ओळखलेली भाषा'][{en:0,hi:1,mr:2}[locale]]} · {detected}</p>}
          <label className="field" style={{display: 'grid', gap: 4}}>
            <span className="micro"><strong>{t.voice_transcript_label}</strong>{needsReview ? ` — ${t.voice_needs_review}` : ''}</span>
            <textarea
              value={transcript}
              onChange={e => setTranscript(e.target.value)}
              rows={4}
              maxLength={4000}
              disabled={busy || disabled}
              aria-label={t.voice_transcript_label}
            />
          </label>
          <div>
            <button type="button" className="button small" onClick={useTranscript} disabled={busy || disabled || !transcript.trim()}>
              <Check size={15} aria-hidden="true"/> {t.voice_use}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
