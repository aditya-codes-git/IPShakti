import type { VoicePreferences } from '@/lib/use-voice';
import { languageOptions } from '@/lib/languages';

export function VoiceSettings({ value, onChange, disabled }: { value: VoicePreferences; onChange: (next: VoicePreferences) => void; disabled: boolean }) {
  return <div className="voice-preferences"><h3>Voice</h3>
    <label className="settings-checkbox"><input type="checkbox" checked={value.auto_speak} disabled={disabled} onChange={event => onChange({ ...value, auto_speak:event.target.checked })}/>Speak English replies after voice questions</label>
    <p className="settings-help">Review the transcript before sending. English playback uses Groq Orpheus. Hindi and Marathi spoken replies are disabled. Mobile playback may need a Play tap.</p>
    <label className="settings-select-label">Recording language<select className="auth-input" value={value.input_language} disabled={disabled} onChange={event => onChange({ ...value,input_language:event.target.value as VoicePreferences['input_language'] })}>{languageOptions.map(option => <option value={option.value} key={option.value}>{option.label}</option>)}</select></label>
    <label className="settings-select-label">Playback speed<select className="auth-input" value={value.rate} disabled={disabled} onChange={event => onChange({ ...value,rate:Number(event.target.value) })}>{[.75,1,1.25,1.5].map(rate => <option value={rate} key={rate}>{rate}×</option>)}</select></label>
    <p className="settings-help">English voice: Troy. Answer text is sent to Groq for speech generation; provider quotas apply. No model downloads or device TTS. Voice input still supports English, Hindi and Marathi.</p>
  </div>;
}
