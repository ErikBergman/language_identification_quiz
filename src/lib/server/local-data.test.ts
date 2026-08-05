import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { afterEach, describe, expect, it } from 'vitest';

import type { AttemptEvent } from '$lib/attempts';
import type { AudioReport } from '$lib/audio-reports';

import { createLocalDataStore, DATA_SCHEMA_VERSION } from './local-data';

const temporaryDirectories: string[] = [];

function temporaryDatabasePath(): string {
	const directory = mkdtempSync(join(tmpdir(), 'language-quiz-data-'));
	temporaryDirectories.push(directory);
	return join(directory, 'quiz.sqlite3');
}

const attempt: AttemptEvent = {
	id: 'attempt-test-001',
	occurredAt: '2026-08-04T10:00:00.000Z',
	questionId: 'question-001',
	clipId: 'quiz-clip-006',
	correctLanguageId: 'swe',
	selectedLanguageId: 'swe',
	answerMode: 'multiple-choice',
	responseTimeMs: 3210,
	replayCount: 1,
	wasCorrect: true
};

const report: AudioReport = {
	id: 'audio-report-test-001',
	occurredAt: '2026-08-04T10:01:00.000Z',
	clipId: 'quiz-clip-007',
	category: 'too-quiet',
	note: 'Hard to hear.'
};

afterEach(() => {
	for (const directory of temporaryDirectories.splice(0)) {
		rmSync(directory, { recursive: true, force: true });
	}
});

describe('local SQLite data store', () => {
	it('creates the schema repeatedly and reloads attempts and reports after reopening', () => {
		const databasePath = temporaryDatabasePath();
		const firstStore = createLocalDataStore(databasePath);
		expect(firstStore.schemaVersion).toBe(DATA_SCHEMA_VERSION);
		expect(firstStore.saveAttempt(attempt)).toBe(true);
		expect(firstStore.saveAudioReport(report)).toBe(true);
		firstStore.close();

		const reopenedStore = createLocalDataStore(databasePath);
		expect(reopenedStore.listAttempts()).toEqual([attempt]);
		expect(reopenedStore.listAudioReports()).toEqual([report]);
		reopenedStore.close();
	});

	it('treats retried records as idempotent instead of duplicating them', () => {
		const store = createLocalDataStore(temporaryDatabasePath());
		expect(store.saveAttempt(attempt)).toBe(true);
		expect(store.saveAttempt(attempt)).toBe(false);
		expect(store.saveAudioReport(report)).toBe(true);
		expect(store.saveAudioReport(report)).toBe(false);
		expect(store.listAttempts()).toHaveLength(1);
		expect(store.listAudioReports()).toHaveLength(1);
		store.close();
	});
});
