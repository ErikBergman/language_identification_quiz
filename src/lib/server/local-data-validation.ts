import type { AttemptEvent } from '$lib/attempts';
import { AUDIO_REPORT_CATEGORIES, type AudioReport } from '$lib/audio-reports';

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function requireString(record: Record<string, unknown>, key: string): string {
	const value = record[key];
	if (typeof value !== 'string' || value.length === 0) throw new Error(`${key} must be a string.`);
	return value;
}

function requireTimestamp(record: Record<string, unknown>): string {
	const occurredAt = requireString(record, 'occurredAt');
	if (!Number.isFinite(Date.parse(occurredAt))) throw new Error('occurredAt must be an ISO timestamp.');
	return occurredAt;
}

function requireNonNegativeInteger(record: Record<string, unknown>, key: string): number {
	const value = record[key];
	if (!Number.isInteger(value) || (value as number) < 0) {
		throw new Error(`${key} must be a non-negative integer.`);
	}
	return value as number;
}

export function parseAttemptEvent(value: unknown): AttemptEvent {
	if (!isRecord(value)) throw new Error('Attempt must be an object.');
	const correctLanguageId = requireString(value, 'correctLanguageId');
	const selectedLanguageId = requireString(value, 'selectedLanguageId');
	const wasCorrect = value.wasCorrect;
	if (typeof wasCorrect !== 'boolean' || wasCorrect !== (correctLanguageId === selectedLanguageId)) {
		throw new Error('wasCorrect must match the selected and correct languages.');
	}
	if (value.answerMode !== 'multiple-choice') {
		throw new Error('answerMode must be multiple-choice.');
	}

	return {
		id: requireString(value, 'id'),
		occurredAt: requireTimestamp(value),
		questionId: requireString(value, 'questionId'),
		clipId: requireString(value, 'clipId'),
		correctLanguageId,
		selectedLanguageId,
		answerMode: 'multiple-choice',
		responseTimeMs: requireNonNegativeInteger(value, 'responseTimeMs'),
		replayCount: requireNonNegativeInteger(value, 'replayCount'),
		wasCorrect
	};
}

export function parseAudioReport(value: unknown): AudioReport {
	if (!isRecord(value)) throw new Error('Audio report must be an object.');
	const category = requireString(value, 'category');
	if (!AUDIO_REPORT_CATEGORIES.some((candidate) => candidate.id === category)) {
		throw new Error('category is not recognized.');
	}
	const note = value.note;
	if (note !== undefined && (typeof note !== 'string' || note.length > 500)) {
		throw new Error('note must be a string of at most 500 characters.');
	}

	return {
		id: requireString(value, 'id'),
		occurredAt: requireTimestamp(value),
		clipId: requireString(value, 'clipId'),
		category: category as AudioReport['category'],
		...(note ? { note } : {})
	};
}
