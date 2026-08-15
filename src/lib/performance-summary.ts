import type { AttemptEvent } from './attempts';
import type { LanguageId, LanguageOption } from './quiz';

export type LanguagePerformance = {
	languageId: LanguageId;
	label: string;
	attemptCount: number;
	correctCount: number;
	accuracyPercent: number | null;
};

export type PerformanceSummary = {
	attemptCount: number;
	correctCount: number;
	accuracyPercent: number | null;
	languages: LanguagePerformance[];
};

function percentage(correctCount: number, attemptCount: number): number | null {
	if (attemptCount === 0) return null;
	return Math.round((correctCount / attemptCount) * 1_000) / 10;
}

export function summarizePerformance(
	attempts: readonly AttemptEvent[],
	languageOptions: readonly LanguageOption[]
): PerformanceSummary {
	const languageOrder = languageOptions.map((option) => option.id);
	const labels = new Map(languageOptions.map((option) => [option.id, option.label]));
	const counts = new Map<LanguageId, { attemptCount: number; correctCount: number }>();

	for (const languageId of languageOrder) {
		counts.set(languageId, { attemptCount: 0, correctCount: 0 });
	}

	for (const attempt of attempts) {
		const current = counts.get(attempt.correctLanguageId) ?? {
			attemptCount: 0,
			correctCount: 0
		};
		current.attemptCount += 1;
		current.correctCount += attempt.wasCorrect ? 1 : 0;
		counts.set(attempt.correctLanguageId, current);
	}

	const unknownLanguageIds = [...counts.keys()]
		.filter((languageId) => !labels.has(languageId))
		.sort();
	const languages = [...languageOrder, ...unknownLanguageIds].map((languageId) => {
		const count = counts.get(languageId) ?? { attemptCount: 0, correctCount: 0 };
		return {
			languageId,
			label: labels.get(languageId) ?? languageId,
			attemptCount: count.attemptCount,
			correctCount: count.correctCount,
			accuracyPercent: percentage(count.correctCount, count.attemptCount)
		};
	});
	const correctCount = attempts.filter((attempt) => attempt.wasCorrect).length;

	return {
		attemptCount: attempts.length,
		correctCount,
		accuracyPercent: percentage(correctCount, attempts.length),
		languages
	};
}
