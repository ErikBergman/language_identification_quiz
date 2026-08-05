import type { AudioClipId } from './audio-clips';
import type { QuizQuestion } from './quiz';

export const AUDIO_REPORT_CATEGORIES = [
	{ id: 'broken', label: 'Broken or will not play' },
	{ id: 'silent', label: 'Silent' },
	{ id: 'too-quiet', label: 'Too quiet' },
	{ id: 'too-loud', label: 'Too loud' },
	{ id: 'wrong-audio', label: 'Wrong audio' },
	{ id: 'other', label: 'Other' }
] as const;

export type AudioReportCategory = (typeof AUDIO_REPORT_CATEGORIES)[number]['id'];

export type AudioReport = {
	id: string;
	occurredAt: string;
	clipId: AudioClipId;
	category: AudioReportCategory;
	note?: string;
};

export function createAudioReport(
	clipId: AudioClipId,
	category: AudioReportCategory,
	note: string,
	occurredAt = new Date()
): AudioReport {
	const timestamp = occurredAt.toISOString();
	const trimmedNote = note.trim();

	return {
		id: `audio-report-${timestamp}-${clipId}`,
		occurredAt: timestamp,
		clipId,
		category,
		...(trimmedNote ? { note: trimmedNote } : {})
	};
}

export function getNextUnquarantinedQuestionIndex(
	questions: readonly QuizQuestion[],
	currentIndex: number,
	reports: readonly AudioReport[]
): number | null {
	const quarantinedClipIds = new Set(reports.map((report) => report.clipId));

	for (let index = currentIndex + 1; index < questions.length; index += 1) {
		if (!quarantinedClipIds.has(questions[index].clipId)) return index;
	}

	return null;
}
