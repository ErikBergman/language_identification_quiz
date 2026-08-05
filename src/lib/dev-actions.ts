import type { LanguageId, QuizQuestion } from './quiz';

export type DevAnswerMode = 'correct' | 'random';

export type DevAnswer = {
	question: QuizQuestion;
	selectedLanguageId: LanguageId;
};

export function buildDevAnswerPlan(
	questions: readonly QuizQuestion[],
	languageIds: readonly LanguageId[],
	mode: DevAnswerMode,
	random: () => number = Math.random
): DevAnswer[] {
	if (languageIds.length === 0) throw new Error('Developer answers require a language option.');

	return questions.map((question) => {
		if (mode === 'correct') {
			return { question, selectedLanguageId: question.correctLanguageId };
		}

		const randomIndex = Math.min(
			languageIds.length - 1,
			Math.floor(Math.max(0, random()) * languageIds.length)
		);
		return { question, selectedLanguageId: languageIds[randomIndex] };
	});
}
