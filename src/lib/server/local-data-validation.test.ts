import { describe, expect, it } from 'vitest';

import { parseAttemptEvent, parseAudioReport } from './local-data-validation';

const validAttempt = {
	id: 'attempt-test-001',
	occurredAt: '2026-08-04T10:00:00.000Z',
	questionId: 'question-001',
	clipId: 'quiz-clip-006',
	correctLanguageId: 'swe',
	selectedLanguageId: 'dan',
	answerMode: 'multiple-choice',
	responseTimeMs: 100,
	replayCount: 0,
	wasCorrect: false
};

describe('local data API validation', () => {
	it('accepts a consistent attempt and rejects forged correctness', () => {
		expect(parseAttemptEvent(validAttempt)).toEqual(validAttempt);
		expect(() => parseAttemptEvent({ ...validAttempt, wasCorrect: true })).toThrow(
			'wasCorrect must match'
		);
	});

	it('accepts known report categories and rejects oversized notes', () => {
		expect(
			parseAudioReport({
				id: 'report-1',
				occurredAt: '2026-08-04T10:00:00.000Z',
				clipId: 'quiz-clip-006',
				category: 'broken'
			})
		).toMatchObject({ category: 'broken' });
		expect(() =>
			parseAudioReport({
				id: 'report-2',
				occurredAt: '2026-08-04T10:00:00.000Z',
				clipId: 'quiz-clip-006',
				category: 'other',
				note: 'x'.repeat(501)
			})
		).toThrow('at most 500');
	});
});
