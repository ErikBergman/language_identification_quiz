import { describe, expect, it } from 'vitest';

import type { AttemptEvent } from './attempts';
import { summarizePerformance } from './performance-summary';

const languageOptions = [
	{ id: 'swe', label: 'Swedish' },
	{ id: 'dan', label: 'Danish' },
	{ id: 'fin', label: 'Finnish' }
];

function attempt(
	id: string,
	questionId: string,
	correctLanguageId: string,
	selectedLanguageId: string
): AttemptEvent {
	return {
		id,
		occurredAt: '2026-08-05T10:00:00.000Z',
		questionId,
		clipId: `clip-${id}`,
		correctLanguageId,
		selectedLanguageId,
		answerMode: 'multiple-choice',
		responseTimeMs: 1_000,
		replayCount: 0,
		wasCorrect: correctLanguageId === selectedLanguageId
	};
}

describe('performance summary', () => {
	it('returns a clear zero-attempt result while retaining supported languages', () => {
		expect(summarizePerformance([], languageOptions)).toEqual({
			attemptCount: 0,
			correctCount: 0,
			accuracyPercent: null,
			languages: languageOptions.map((option) => ({
				languageId: option.id,
				label: option.label,
				attemptCount: 0,
				correctCount: 0,
				accuracyPercent: null
			}))
		});
	});

	it('counts repeated attempts and attributes mistakes to the tested language', () => {
		const attempts = [
			attempt('1', 'question-001', 'swe', 'swe'),
			attempt('2', 'question-001', 'swe', 'dan'),
			attempt('3', 'question-001', 'swe', 'swe'),
			attempt('4', 'question-002', 'dan', 'swe'),
			attempt('5', 'question-003', 'fin', 'fin')
		];

		expect(summarizePerformance(attempts, languageOptions)).toEqual({
			attemptCount: 5,
			correctCount: 3,
			accuracyPercent: 60,
			languages: [
				{
					languageId: 'swe',
					label: 'Swedish',
					attemptCount: 3,
					correctCount: 2,
					accuracyPercent: 66.7
				},
				{
					languageId: 'dan',
					label: 'Danish',
					attemptCount: 1,
					correctCount: 0,
					accuracyPercent: 0
				},
				{
					languageId: 'fin',
					label: 'Finnish',
					attemptCount: 1,
					correctCount: 1,
					accuracyPercent: 100
				}
			]
		});
	});

	it('retains historical attempts for a language absent from the current manifest', () => {
		const summary = summarizePerformance(
			[attempt('1', 'question-old', 'nob', 'nob')],
			languageOptions
		);

		expect(summary.languages.at(-1)).toEqual({
			languageId: 'nob',
			label: 'nob',
			attemptCount: 1,
			correctCount: 1,
			accuracyPercent: 100
		});
	});
});
