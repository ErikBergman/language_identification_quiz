import { describe, expect, it } from 'vitest';

import { buildDevAnswerPlan } from './dev-actions';
import type { QuizQuestion } from './quiz';

const questions: QuizQuestion[] = [
	{ id: 'question-001', clipId: 'clip-001', correctLanguageId: 'swe' },
	{ id: 'question-002', clipId: 'clip-002', correctLanguageId: 'dan' },
	{ id: 'question-003', clipId: 'clip-003', correctLanguageId: 'fin' }
];
const languageIds = ['swe', 'dan', 'fin'];

describe('developer answer plans', () => {
	it('answers every question correctly', () => {
		expect(buildDevAnswerPlan(questions, languageIds, 'correct')).toEqual([
			{ question: questions[0], selectedLanguageId: 'swe' },
			{ question: questions[1], selectedLanguageId: 'dan' },
			{ question: questions[2], selectedLanguageId: 'fin' }
		]);
	});

	it('uses the supplied random source for every question', () => {
		const values = [0, 0.34, 0.99];

		expect(buildDevAnswerPlan(questions, languageIds, 'random', () => values.shift() ?? 0)).toEqual([
			{ question: questions[0], selectedLanguageId: 'swe' },
			{ question: questions[1], selectedLanguageId: 'dan' },
			{ question: questions[2], selectedLanguageId: 'fin' }
		]);
	});

	it('requires at least one answer option', () => {
		expect(() => buildDevAnswerPlan(questions, [], 'random')).toThrow(/language option/);
	});
});
