import type { ClarificationAnswer, ClarificationQuestion } from '../types';

export function clarificationSummary(questions: ClarificationQuestion[], answers: ClarificationAnswer[]) {
  const values = new Map(answers.map(answer => [answer.question_id, answer.answer.trim()]));
  if (!questions.length || questions.length > 4 || values.size !== questions.length || answers.length !== questions.length) {
    throw new Error('Answer the displayed questions before continuing.');
  }
  return 'Product details supplied:\n' + questions.map((question, index) => {
    const value = values.get(question.id);
    if (!value || value.length > 250) throw new Error('Choose an answer or type up to 250 characters.');
    return `${index + 1}. ${question.question}\nAnswer: ${value}`;
  }).join('\n');
}
