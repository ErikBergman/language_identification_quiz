import { describe, expect, it } from 'vitest';

import { createAudioReport, getNextUnquarantinedQuestionIndex } from './audio-reports';
import type { QuizQuestion } from './quiz';

const questions: QuizQuestion[] = [
	{ id: 'question-001', clipId: 'clip-a', correctLanguageId: 'swe' },
	{ id: 'question-002', clipId: 'clip-b', correctLanguageId: 'dan' },
	{ id: 'question-003', clipId: 'clip-a', correctLanguageId: 'swe' },
	{ id: 'question-004', clipId: 'clip-c', correctLanguageId: 'dan' }
];

describe('local audio reports', () => {
	it('records the stable clip ID, category, timestamp, and trimmed optional note', () => {
		expect(
			createAudioReport(
				'quiz-clip-004',
				'too-quiet',
				'  Difficult to hear on headphones.  ',
				new Date('2026-08-04T08:30:00.000Z')
			)
		).toEqual({
			id: 'audio-report-2026-08-04T08:30:00.000Z-quiz-clip-004',
			occurredAt: '2026-08-04T08:30:00.000Z',
			clipId: 'quiz-clip-004',
			category: 'too-quiet',
			note: 'Difficult to hear on headphones.'
		});
	});

	it('omits an empty note', () => {
		expect(
			createAudioReport('quiz-clip-001', 'broken', '   ', new Date('2026-08-04T08:30:00Z'))
		).not.toHaveProperty('note');
	});

	it('skips every later question using a quarantined clip', () => {
		const report = createAudioReport(
			'clip-a',
			'wrong-audio',
			'',
			new Date('2026-08-04T08:30:00Z')
		);

		expect(getNextUnquarantinedQuestionIndex(questions, 0, [report])).toBe(1);
		expect(getNextUnquarantinedQuestionIndex(questions, 1, [report])).toBe(3);
		expect(getNextUnquarantinedQuestionIndex(questions, 3, [report])).toBeNull();
	});
});
