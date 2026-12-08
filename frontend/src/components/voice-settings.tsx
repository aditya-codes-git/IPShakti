import type { VoicePreferences } from '@/lib/use-voice';
import { languageOptions } from '@/lib/languages';

export function VoiceSettings({ value, onChange, voices, disabled }: { value: VoicePreferences; onChange: (next: VoicePreferences) => void; voices: SpeechSynthesisVoice[]; disabled: boolean }) {
  return <div className="voice-preferences"><h3>Voice</h3>
    <label className="settings-checkbox"><input type="checkbox" checked={value.auto_speak} disabled={disabled} onChange={event => onChange({ ...value, auto_speak:event.target.checked })}/>Speak replies after voice questions</label>
    <p className="settings-help">Review the transcript before sending. English playback uses Kokoro on this device. First use downloads model files. Hindi/Marathi use available device voices. Mobile playback may need a Play tap.</p>
    <label className="settings-select-label">Recording language<select className="auth-input" value={value.input_language} disabled={disabled} onChange={event => onChange({ ...value,input_language:event.target.value as VoicePreferences['input_language'] })}>{languageOptions.map(option => <option value={option.value} key={option.value}>{option.label}</option>)}</select></label>
    <label className="settings-select-label">Playback speed<select className="auth-input" value={value.rate} disabled={disabled} onChange={event => onChange({ ...value,rate:Number(event.target.value) })}>{[.75,1,1.25,1.5].map(rate => <option value={rate} key={rate}>{rate}×</option>)}</select></label>
    {languageOptions.filter(option => option.value !== 'auto' && option.value !== 'en').map(option => {
      const matching = voices.filter(voice => voice.lang.toLowerCase().replace('_','-').split('-')[0] === option.value);
      return <label className="settings-select-label" key={option.value}>{option.label} voice<select className="auth-input" value={matching.some(voice => voice.voiceURI === value.voices[option.value]) ? value.voices[option.value] : ''} disabled={disabled || !matching.length} onChange={event => onChange({ ...value,voices:{...value.voices,[option.value]:event.target.value} })}><option value="">{matching.length ? 'Device default for this language' : 'No matching voice on this device'}</option>{matching.map(voice => <option value={voice.voiceURI} key={voice.voiceURI}>{voice.name}</option>)}</select></label>;
    })}
    <p className="settings-help">Kokoro English voice: Heart. No TTS server receives answer text for English playback. Model files download from Hugging Face and may be cached by your browser. Hindi/Marathi device voices may use platform network services. No paid speech-output API is called.</p>
  </div>;
}
