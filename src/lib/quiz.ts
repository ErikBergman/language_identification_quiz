import type { AudioClip, AudioClipId } from './audio-clips';

export type LanguageOption = {
	id: string;
	label: string;
};

export type LanguageId = string;

export type QuizQuestion = {
	id: string;
	clipId: AudioClipId;
	correctLanguageId: LanguageId;
};

export type AnswerResult = {
	questionId: string;
	selectedLanguageId: LanguageId;
	correctLanguageId: LanguageId;
	wasCorrect: boolean;
	message: string;
};

export type QuestionState = {
	questionIndex: number;
	selectedLanguageId: LanguageId | null;
	answerResult: AnswerResult | null;
};

export function createQuestions(clips: readonly AudioClip[]): QuizQuestion[] {
	return clips.map((clip, index) => ({
		id: `question-${String(index + 1).padStart(3, '0')}`,
		clipId: clip.id,
		correctLanguageId: clip.languageId
	}));
}

function getLanguageLabel(languageId: LanguageId, options: readonly LanguageOption[]): string {
	return options.find((option) => option.id === languageId)?.label ?? languageId;
}

export function getAnswerResult(
	question: QuizQuestion,
	selectedLanguageId: LanguageId,
	options: readonly LanguageOption[]
): AnswerResult {
	const wasCorrect = selectedLanguageId === question.correctLanguageId;
	const correctLanguageLabel = getLanguageLabel(question.correctLanguageId, options);

	return {
		questionId: question.id,
		selectedLanguageId,
		correctLanguageId: question.correctLanguageId,
		wasCorrect,
		message: wasCorrect
			? `Correct — the clip is ${correctLanguageLabel}.`
			: `Not quite — the clip is ${correctLanguageLabel}.`
	};
}

export function advanceQuestion(state: QuestionState, questionCount: number): QuestionState {
	if (!state.answerResult || state.questionIndex >= questionCount - 1) return state;

	return {
		questionIndex: state.questionIndex + 1,
		selectedLanguageId: null,
		answerResult: null
	};
}
