import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import { PUBLIC_AUDIO_MANIFEST } from '$lib/server/audio-manifest';

import Page from './+page.svelte';

describe('manifest-driven question sequence', () => {
	it('renders the first manifest question with the accessible answer form', () => {
		const { body, head } = render(Page, {
			props: {
				data: { audioManifest: PUBLIC_AUDIO_MANIFEST, attemptEvents: [], audioReports: [] }
			}
		});

		expect(head).toContain('<title>Language Identification Quiz</title>');
		expect(body).toContain('Language Identification Quiz');
		expect(body).toContain('poc-12');
		expect(body).toContain('Question 1 of 15');
		expect(body).toContain('Preparing 15 clips · usually about 4.0 seconds');
		expect(body).toContain('aria-label="Preparing quiz audio"');
		expect(body).toContain('data-clip-count="15"');
		expect(body).not.toContain('fleurs-sv-se');
		expect(body).toContain('Loading…');
		expect(body).toContain('Which language is being spoken?</legend>');
		expect(body).toContain('type="radio"');
		expect(body).toContain('name="language-answer"');
		expect(body).toContain('<span>Swedish</span>');
		expect(body).toContain('<span>Danish</span>');
		expect(body).toContain('<span>German</span>');
		expect(body).toContain('<span>English</span>');
		expect(body).toContain('<span>Finnish</span>');
		expect(body).toContain('type="submit"');
		expect(body).toContain('Check answer');
		expect(body).toContain('Report audio problem');
		expect(body).toContain('aria-controls="audio-report-form"');
		expect(body).toContain('Developer tools');
		expect(body).toContain('Answer all correctly');
		expect(body).toContain('Answer all randomly');
		expect(body).toContain('Performance');
		expect(body).toContain('Answer a question to see your accuracy here.');
		expect(body).not.toContain('Accuracy by tested language');
		expect(body).toContain('Stored attempt events (0)');
		expect(body).toContain('No submitted answers have been stored.');
		expect(body).toContain('/api/data-export');
		expect(body).not.toContain('the clip is Swedish');
		expect(body).not.toContain('Next question');
		expect(body).not.toContain('Quiz complete');
	});

	it('renders overall and per-language accuracy from stored attempts', () => {
		const { body } = render(Page, {
			props: {
				data: {
					audioManifest: PUBLIC_AUDIO_MANIFEST,
					audioReports: [],
					attemptEvents: [
						{
							id: 'attempt-001',
							occurredAt: '2026-08-05T10:00:00.000Z',
							questionId: 'question-001',
							clipId: 'quiz-clip-006',
							correctLanguageId: 'swe',
							selectedLanguageId: 'swe',
							answerMode: 'multiple-choice',
							responseTimeMs: 1_000,
							replayCount: 0,
							wasCorrect: true
						},
						{
							id: 'attempt-002',
							occurredAt: '2026-08-05T10:01:00.000Z',
							questionId: 'question-002',
							clipId: 'quiz-clip-007',
							correctLanguageId: 'dan',
							selectedLanguageId: 'swe',
							answerMode: 'multiple-choice',
							responseTimeMs: 1_500,
							replayCount: 1,
							wasCorrect: false
						}
					]
				}
			}
		});

		expect(body).toContain('<strong>50% overall</strong>');
		expect(body).toContain('1 of 2 answers correct');
		expect(body).toContain('Accuracy by tested language');
		expect(body).toContain('<th scope="row"');
		expect(body).toContain('>Swedish</th>');
		expect(body).toContain('>Danish</th>');
		expect(body).toContain('No attempts');
	});
});
