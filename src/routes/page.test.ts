import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import { PUBLIC_AUDIO_MANIFEST } from '$lib/server/audio-manifest';

import Page from './+page.svelte';

describe('manifest-driven question sequence', () => {
	it('renders the first manifest question with the accessible answer form', () => {
		const { body, head } = render(Page, {
			props: { data: { audioManifest: PUBLIC_AUDIO_MANIFEST } }
		});

		expect(head).toContain('<title>Language Identification Quiz</title>');
		expect(body).toContain('Language Identification Quiz');
		expect(body).toContain('poc-5-fix1');
		expect(body).toContain('Question 1 of 5');
		expect(body).toContain('Preparing 5 clips · usually about 2.2 seconds');
		expect(body).toContain('aria-label="Preparing quiz audio"');
		expect(body).toContain('data-clip-count="5"');
		expect(body).not.toContain('fleurs-sv-se');
		expect(body).toContain('Loading…');
		expect(body).toContain('Which language is being spoken?</legend>');
		expect(body).toContain('type="radio"');
		expect(body).toContain('name="language-answer"');
		expect(body).toContain('<span>Swedish</span>');
		expect(body).toContain('<span>Danish</span>');
		expect(body).toContain('type="submit"');
		expect(body).toContain('Check answer');
		expect(body).not.toContain('the clip is Swedish');
		expect(body).not.toContain('Next question');
		expect(body).not.toContain('Quiz complete');
	});
});
