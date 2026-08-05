import { mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';

import Database from 'better-sqlite3';

import type { AttemptEvent } from '$lib/attempts';
import type { AudioReport } from '$lib/audio-reports';

export const DATA_SCHEMA_VERSION = 1;
export const DEFAULT_DATABASE_PATH = resolve('.data/language-identification-quiz.sqlite3');

type AttemptRow = {
	id: string;
	occurredAt: string;
	questionId: string;
	clipId: string;
	correctLanguageId: string;
	selectedLanguageId: string;
	answerMode: 'multiple-choice';
	responseTimeMs: number;
	replayCount: number;
	wasCorrect: 0 | 1;
};

type AudioReportRow = {
	id: string;
	occurredAt: string;
	clipId: string;
	category: AudioReport['category'];
	note: string | null;
};

export type LocalDataStore = ReturnType<typeof createLocalDataStore>;

export function createLocalDataStore(databasePath = DEFAULT_DATABASE_PATH) {
	mkdirSync(dirname(databasePath), { recursive: true });
	const database = new Database(databasePath);
	database.pragma('journal_mode = WAL');
	database.pragma('foreign_keys = ON');

	const currentVersion = database.pragma('user_version', { simple: true }) as number;
	if (currentVersion > DATA_SCHEMA_VERSION) {
		database.close();
		throw new Error(
			`Database schema ${currentVersion} is newer than supported schema ${DATA_SCHEMA_VERSION}.`
		);
	}

	if (currentVersion < 1) {
		database.transaction(() => {
			database.exec(`
				CREATE TABLE IF NOT EXISTS attempt_events (
					id TEXT PRIMARY KEY,
					occurred_at TEXT NOT NULL,
					question_id TEXT NOT NULL,
					clip_id TEXT NOT NULL,
					correct_language_id TEXT NOT NULL,
					selected_language_id TEXT NOT NULL,
					answer_mode TEXT NOT NULL CHECK (answer_mode = 'multiple-choice'),
					response_time_ms INTEGER NOT NULL CHECK (response_time_ms >= 0),
					replay_count INTEGER NOT NULL CHECK (replay_count >= 0),
					was_correct INTEGER NOT NULL CHECK (was_correct IN (0, 1))
				);

				CREATE TABLE IF NOT EXISTS audio_reports (
					id TEXT PRIMARY KEY,
					occurred_at TEXT NOT NULL,
					clip_id TEXT NOT NULL,
					category TEXT NOT NULL CHECK (
						category IN ('broken', 'silent', 'too-quiet', 'too-loud', 'wrong-audio', 'other')
					),
					note TEXT
				);

				CREATE INDEX IF NOT EXISTS attempt_events_occurred_at
					ON attempt_events (occurred_at, id);
				CREATE INDEX IF NOT EXISTS audio_reports_occurred_at
					ON audio_reports (occurred_at, id);
			`);
			database.pragma('user_version = 1');
		})();
	}

	const insertAttempt = database.prepare(`
		INSERT INTO attempt_events (
			id, occurred_at, question_id, clip_id, correct_language_id,
			selected_language_id, answer_mode, response_time_ms, replay_count, was_correct
		) VALUES (
			@id, @occurredAt, @questionId, @clipId, @correctLanguageId,
			@selectedLanguageId, @answerMode, @responseTimeMs, @replayCount, @wasCorrect
		) ON CONFLICT(id) DO NOTHING
	`);
	const insertAudioReport = database.prepare(`
		INSERT INTO audio_reports (id, occurred_at, clip_id, category, note)
		VALUES (@id, @occurredAt, @clipId, @category, @note)
		ON CONFLICT(id) DO NOTHING
	`);

	return {
		databasePath,
		schemaVersion: DATA_SCHEMA_VERSION,
		saveAttempt(attempt: AttemptEvent): boolean {
			return (
				insertAttempt.run({ ...attempt, wasCorrect: attempt.wasCorrect ? 1 : 0 }).changes === 1
			);
		},
		listAttempts(): AttemptEvent[] {
			const rows = database
				.prepare(`
					SELECT
						id,
						occurred_at AS occurredAt,
						question_id AS questionId,
						clip_id AS clipId,
						correct_language_id AS correctLanguageId,
						selected_language_id AS selectedLanguageId,
						answer_mode AS answerMode,
						response_time_ms AS responseTimeMs,
						replay_count AS replayCount,
						was_correct AS wasCorrect
					FROM attempt_events
					ORDER BY occurred_at, id
				`)
				.all() as AttemptRow[];
			return rows.map((row) => ({ ...row, wasCorrect: row.wasCorrect === 1 }));
		},
		saveAudioReport(report: AudioReport): boolean {
			return insertAudioReport.run({ ...report, note: report.note ?? null }).changes === 1;
		},
		listAudioReports(): AudioReport[] {
			const rows = database
				.prepare(`
					SELECT
						id,
						occurred_at AS occurredAt,
						clip_id AS clipId,
						category,
						note
					FROM audio_reports
					ORDER BY occurred_at, id
				`)
				.all() as AudioReportRow[];
			return rows.map(({ note, ...row }) => ({ ...row, ...(note ? { note } : {}) }));
		},
		close() {
			database.close();
		}
	};
}

let sharedStore: LocalDataStore | undefined;

export function getLocalDataStore(): LocalDataStore {
	sharedStore ??= createLocalDataStore(
		process.env.LANGUAGE_QUIZ_DB_PATH
			? resolve(process.env.LANGUAGE_QUIZ_DB_PATH)
			: DEFAULT_DATABASE_PATH
	);
	return sharedStore;
}
