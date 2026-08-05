import type { AudioClipId } from './audio-clips';
import type { LanguageId, QuizQuestion } from './quiz';

export type AttemptEvent = {
	id: string;
	occurredAt: string;
	questionId: string;
	clipId: AudioClipId;
	correctLanguageId: LanguageId;
	selectedLanguageId: LanguageId;
	answerMode: 'multiple-choice';
	responseTimeMs: number;
	replayCount: number;
	wasCorrect: boolean;
};

type AttemptEventInput = {
	id: string;
	occurredAt: Date;
	question: QuizQuestion;
	selectedLanguageId: LanguageId;
	responseTimeMs: number;
	replayCount: number;
};

function requireNonNegativeInteger(value: number, field: string): number {
	if (!Number.isInteger(value) || value < 0) {
		throw new Error(`${field} must be a non-negative integer.`);
	}
	return value;
}

export function createAttemptEvent(input: AttemptEventInput): AttemptEvent {
	return {
		id: input.id,
		occurredAt: input.occurredAt.toISOString(),
		questionId: input.question.id,
		clipId: input.question.clipId,
		correctLanguageId: input.question.correctLanguageId,
		selectedLanguageId: input.selectedLanguageId,
		answerMode: 'multiple-choice',
		responseTimeMs: requireNonNegativeInteger(input.responseTimeMs, 'responseTimeMs'),
		replayCount: requireNonNegativeInteger(input.replayCount, 'replayCount'),
		wasCorrect: input.selectedLanguageId === input.question.correctLanguageId
	};
}
