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
		expect(body).toContain('poc-10');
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
		expect(body).toContain('Stored attempt events (0)');
		expect(body).toContain('No submitted answers have been stored.');
		expect(body).toContain('/api/data-export');
		expect(body).not.toContain('the clip is Swedish');
		expect(body).not.toContain('Next question');
		expect(body).not.toContain('Quiz complete');
	});
});
