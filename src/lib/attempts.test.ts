import { describe, expect, it } from 'vitest';

import { createAttemptEvent } from './attempts';
import type { QuizQuestion } from './quiz';

const question: QuizQuestion = {
	id: 'question-004',
	clipId: 'quiz-clip-009',
	correctLanguageId: 'eng'
};

describe('attempt events', () => {
	it('captures the complete submitted-answer event', () => {
		expect(
			createAttemptEvent({
				id: 'attempt-001',
				occurredAt: new Date('2026-08-04T09:30:00.000Z'),
				question,
				selectedLanguageId: 'deu',
				responseTimeMs: 5_120,
				replayCount: 2
			})
		).toEqual({
			id: 'attempt-001',
			occurredAt: '2026-08-04T09:30:00.000Z',
			questionId: 'question-004',
			clipId: 'quiz-clip-009',
			correctLanguageId: 'eng',
			selectedLanguageId: 'deu',
			answerMode: 'multiple-choice',
			responseTimeMs: 5_120,
			replayCount: 2,
			wasCorrect: false
		});
	});

	it('derives correctness from immutable language IDs', () => {
		const event = createAttemptEvent({
			id: 'attempt-002',
			occurredAt: new Date('2026-08-04T09:31:00.000Z'),
			question,
			selectedLanguageId: 'eng',
			responseTimeMs: 800,
			replayCount: 0
		});

		expect(event.wasCorrect).toBe(true);
	});

	it('rejects invalid timing and replay counts', () => {
		expect(() =>
			createAttemptEvent({
				id: 'attempt-003',
				occurredAt: new Date(),
				question,
				selectedLanguageId: 'eng',
				responseTimeMs: -1,
				replayCount: 0
			})
		).toThrow(/responseTimeMs/);
	});
});
