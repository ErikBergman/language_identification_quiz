import { describe, expect, it } from 'vitest';

import { PUBLIC_AUDIO_MANIFEST } from './server/audio-manifest';
import { advanceQuestion, createQuestions, getAnswerResult } from './quiz';

const languageOptions = PUBLIC_AUDIO_MANIFEST.languages.map((language) => ({
	id: language.id,
	label: language.name
}));
const questions = createQuestions(PUBLIC_AUDIO_MANIFEST.clips);

describe('manifest-driven question sequence', () => {
	it('offers exactly the two manifest languages', () => {
		expect(languageOptions).toEqual([
			{ id: 'swe', label: 'Swedish' },
			{ id: 'dan', label: 'Danish' }
		]);
	});

	it('uses each manifest clip once without hard-coded clip metadata', () => {
		expect(questions.map((question) => question.clipId)).toEqual([
			'quiz-clip-001',
			'quiz-clip-002',
			'quiz-clip-003',
			'quiz-clip-004',
			'quiz-clip-005'
		]);
		expect(questions.map((question) => question.correctLanguageId)).toEqual([
			'swe',
			'swe',
			'swe',
			'dan',
			'dan'
		]);
	});

	it('returns deterministic correct feedback', () => {
		expect(getAnswerResult(questions[0], 'swe', languageOptions)).toEqual({
			questionId: 'question-001',
			selectedLanguageId: 'swe',
			correctLanguageId: 'swe',
			wasCorrect: true,
			message: 'Correct — the clip is Swedish.'
		});
	});

	it('returns deterministic incorrect feedback', () => {
		expect(getAnswerResult(questions[0], 'dan', languageOptions)).toEqual({
			questionId: 'question-001',
			selectedLanguageId: 'dan',
			correctLanguageId: 'swe',
			wasCorrect: false,
			message: 'Not quite — the clip is Swedish.'
		});
	});

	it('advances one question and resets answer state', () => {
		const answerResult = getAnswerResult(questions[0], 'swe', languageOptions);

		expect(
			advanceQuestion(
				{ questionIndex: 0, selectedLanguageId: 'swe', answerResult },
				questions.length
			)
		).toEqual({
			questionIndex: 1,
			selectedLanguageId: null,
			answerResult: null
		});
	});

	it('cannot skip on a repeated advance after state resets', () => {
		const afterFirstAdvance = advanceQuestion(
			{
				questionIndex: 0,
				selectedLanguageId: 'swe',
				answerResult: getAnswerResult(questions[0], 'swe', languageOptions)
			},
			questions.length
		);

		expect(advanceQuestion(afterFirstAdvance, questions.length)).toBe(afterFirstAdvance);
		expect(afterFirstAdvance.questionIndex).toBe(1);
	});

	it('stays on the final answered question', () => {
		const finalQuestion = questions[questions.length - 1];
		const finalState = {
			questionIndex: questions.length - 1,
			selectedLanguageId: finalQuestion.correctLanguageId,
			answerResult: getAnswerResult(
				finalQuestion,
				finalQuestion.correctLanguageId,
				languageOptions
			)
		};

		expect(advanceQuestion(finalState, questions.length)).toBe(finalState);
	});
});
