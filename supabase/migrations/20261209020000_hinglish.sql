-- Additive language expansion; existing saved turns remain unchanged.
ALTER TABLE ipshakti.chat_turns DROP CONSTRAINT IF EXISTS chat_turns_language_check;
ALTER TABLE ipshakti.chat_turns ADD CONSTRAINT chat_turns_language_check
CHECK (language IN ('auto','en','hi','hi-Latn','mr'));
